"""SQS worker with leases, visibility renewal, and durable draft recovery."""

import json
import logging
import threading
import re
from dataclasses import dataclass
from uuid import UUID

from app.local_aws import sqs
from app.services.job_store import JobStore, LeaseLost
from app.services.report_store import upload_report
from app.context import merchant_scope
from app.services.job_store import attributes

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkerSettings:
    visibility_seconds: int = 60
    lease_seconds: int = 90
    heartbeat_seconds: float = 15
    retry_seconds: int = 5
    max_attempts: int = 3

    def __post_init__(self):
        if not (0 < self.heartbeat_seconds < self.visibility_seconds
                < self.lease_seconds):
            raise ValueError("Require 0 < heartbeat < visibility < lease.")
        if not 1 <= self.max_attempts <= 100 or not 0 <= self.retry_seconds <= 60:
            raise ValueError("Invalid retry settings.")
        if self.lease_seconds > 43200:
            raise ValueError("Lease exceeds SQS's maximum visibility duration.")


def parse_job(body):
    job = json.loads(body)
    if not isinstance(job, dict) or (
        job.get("schema_version") != 1
        or not re.fullmatch(r"CB-[A-Za-z0-9_-]{1,60}", str(job.get("case_id", "")))
        or not re.fullmatch(r"MERCHANT-[A-Za-z0-9_-]{1,60}", str(job.get("merchant_id", "")))
        or not isinstance(job.get("job_id"), str)
    ):
        raise ValueError("Unexpected demo job.")
    UUID(job["job_id"])
    return job


def generate_with_strands(case_id):
    # Lazy import: tests and failure exercises never initialize a model.
    from app.agents.platform_agent import generate
    return generate(case_id)


class Heartbeat:
    def __init__(self, worker, job_id, token, receipt):
        self.worker, self.job_id, self.token, self.receipt = worker, job_id, token, receipt
        self.stopped = threading.Event()
        self.lost = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stopped.wait(self.worker.settings.heartbeat_seconds):
            try:
                self.worker.store.renew(
                    self.job_id, self.token, self.worker.settings.lease_seconds
                )
                self.worker.client.change_message_visibility(
                    QueueUrl=self.worker.queue_url, ReceiptHandle=self.receipt,
                    VisibilityTimeout=self.worker.settings.visibility_seconds,
                )
                log.info("Heartbeat renewed job=%s", self.job_id)
            except Exception as error:
                # Fail closed on uncertain ownership or queue connectivity.
                log.warning("Heartbeat stopped job=%s error=%s",
                            self.job_id, type(error).__name__)
                self.lost.set()
                return

    def ensure_owned(self):
        if self.lost.is_set():
            raise LeaseLost(self.job_id)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stopped.set()
        self.thread.join()


class InvestigationWorker:
    def __init__(self, queue_url, *, store=None, settings=None,
                 generate=generate_with_strands, upload=upload_report, client=sqs):
        self.queue_url, self.client = queue_url, client
        self.store = store or JobStore()
        self.settings = settings or WorkerSettings()
        self.generate, self.upload = generate, upload

    def acknowledge(self, message):
        self.client.delete_message(
            QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"]
        )

    def process(self, message):
        job = parse_job(message["Body"])
        job_id = job["job_id"]
        case = self.store.client.get_item(TableName=self.store.case_table,
            Key=attributes({"case_id": job["case_id"]}), ConsistentRead=True).get("Item")
        if not case or case.get("merchant_id", {}).get("S") != job["merchant_id"]:
            raise ValueError("Queue job is outside the stored case's merchant scope.")
        existing = self.store.get(job_id)
        if existing and (existing["case_id"] != job["case_id"]
                         or existing["merchant_id"] != job["merchant_id"]):
            raise ValueError("Job ID reused for a different case or merchant.")
        if existing and existing["job_status"] == "SUCCEEDED":
            self.acknowledge(message)
            log.info("Already completed; skipping model call job=%s", job_id)
            return "duplicate"

        claim = self.store.claim(job, self.settings.lease_seconds, self.settings.max_attempts)
        if claim is None:
            self.store.exhaust(job_id, self.settings.max_attempts)
            # Keep failures for SQS redrive. Never steal an active attempt.
            log.info("Job unavailable; retained for recovery or DLQ job=%s", job_id)
            return "unavailable"

        token, attempt = claim
        log.info("Claimed job=%s attempt=%s", job_id, attempt)
        try:
            with Heartbeat(self, job_id, token, message["ReceiptHandle"]) as heartbeat:
                checkpoint = self.store.get(job_id)
                if "draft_text" not in checkpoint:
                    with merchant_scope(job["merchant_id"]):
                        text = self.generate(job["case_id"])
                    heartbeat.ensure_owned()
                    self.store.checkpoint(job_id, token, text)
                    checkpoint = self.store.get(job_id)
                else:
                    log.info("Resuming saved draft; skipping model call job=%s", job_id)

                heartbeat.ensure_owned()
                report = self.upload(
                    job["case_id"], checkpoint["draft_text"], report_id=job_id,
                    generated_at=checkpoint["draft_generated_at"],
                    merchant_id=job["merchant_id"],
                )
                heartbeat.ensure_owned()
                self.store.complete(job, token, report)
        except LeaseLost:
            log.warning("Ownership lost; result not published job=%s", job_id)
            return "lease_lost"
        except Exception as error:
            # A completion response can be lost after a successful transaction.
            current = self.store.get(job_id)
            if current and current["job_status"] == "SUCCEEDED":
                self.acknowledge(message)
                return "succeeded"
            try:
                self.store.fail(job_id, token, attempt, self.settings.max_attempts,
                                type(error).__name__)
            except LeaseLost:
                return "lease_lost"
            delay = min(60, self.settings.retry_seconds * 2 ** (attempt - 1))
            self.client.change_message_visibility(
                QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"],
                VisibilityTimeout=delay,
            )
            log.warning("Attempt failed; retained job=%s error=%s retry_seconds=%s",
                        job_id, type(error).__name__, delay)
            return "failed"

        # Delete failures must never change SUCCEEDED back to RETRYABLE.
        self.acknowledge(message)
        log.info("Job succeeded; message acknowledged job=%s report=%s", job_id, report["s3_uri"])
        return "succeeded"

    def poll_once(self, wait_seconds=10):
        response = self.client.receive_message(
            QueueUrl=self.queue_url, MaxNumberOfMessages=1,
            WaitTimeSeconds=wait_seconds,
            VisibilityTimeout=self.settings.visibility_seconds,
        )
        messages = response.get("Messages", [])
        if not messages:
            return None
        try:
            return self.process(messages[0])
        except Exception as error:
            log.warning("Message retained after handling error=%s", type(error).__name__)
            return "error"
