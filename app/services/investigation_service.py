"""HTTP/CLI submission, recoverable queue dispatch, and report retrieval."""

import hashlib
import json
import logging
import threading
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from app.local_aws import s3, sqs
from app.services.job_store import JobStore, attributes
from app.services.queue_service import get_queue_url
from app.services.report_store import REPORT_BUCKET

log = logging.getLogger(__name__)
MERCHANT_ID = "MERCHANT-001"  # Single-merchant synthetic demo, not authentication.


class CaseNotFound(LookupError):
    pass


class JobNotFound(LookupError):
    pass


class ReportNotReady(RuntimeError):
    def __init__(self, job_status):
        self.job_status = job_status


class ReportUnavailable(RuntimeError):
    pass


def message_payload(job):
    return {
        "schema_version": int(job["schema_version"]),
        "job_id": job["job_id"], "case_id": job["case_id"],
        "merchant_id": job["merchant_id"], "submitted_at": job["submitted_at"],
    }


class InvestigationService:
    def __init__(self, *, store=None, queue_url=None, queue_client=sqs,
                 object_client=s3, report_bucket=REPORT_BUCKET, merchant_id=MERCHANT_ID,
                 actor_id="local-analyst", role="reviewer"):
        self.store = store or JobStore()
        self.queue_url = queue_url
        self.queue_client = queue_client
        self.object_client = object_client
        self.report_bucket = report_bucket
        self.merchant_id, self.actor_id, self.role = merchant_id, actor_id, role

    def submit(self, case_id, idempotency_key):
        record = self.store.client.get_item(
            TableName=self.store.case_table, Key=attributes({"case_id": case_id}),
            ConsistentRead=True,
        ).get("Item")
        if (not record or record.get("merchant_id", {}).get("S") != self.merchant_id):
            raise CaseNotFound(case_id)

        request_data = json.dumps({"case_id": case_id, "merchant_id": self.merchant_id}, sort_keys=True)
        fingerprint = hashlib.sha256(request_data.encode()).hexdigest()
        # A stable, merchant-scoped identifier; not an authorization token.
        key_digest = hashlib.sha256(idempotency_key.encode()).hexdigest()
        job_id = str(uuid5(NAMESPACE_URL, f"banking-risk/v1/{self.merchant_id}/{key_digest}"))
        job = {"job_id": job_id, "case_id": case_id, "merchant_id": self.merchant_id,
               "schema_version": 1, "submitted_at": datetime.now(timezone.utc).isoformat()}
        stored, reused = self.store.create_submission(job, fingerprint)
        if stored.get("dispatch_pending"):
            try:
                self.dispatch(stored)
            except Exception as error:
                # The durable request was accepted even if SQS is unavailable.
                # Lifespan dispatcher retries this intent, including after restart.
                log.warning("Dispatch deferred job=%s error=%s", job_id, type(error).__name__)
        stored = self.store.get(job_id)
        return {"job": message_payload(stored), "job_status": stored["job_status"],
                "dispatch_pending": stored.get("dispatch_pending", False),
                "sqs_message_id": stored.get("sqs_message_id"), "reused": reused}

    def dispatch(self, job):
        response = self.queue_client.send_message(
            QueueUrl=self.queue_url or get_queue_url(),
            MessageBody=json.dumps(message_payload(job)),
        )
        # A crash here may resend the SAME job; worker deduplication handles it.
        self.store.mark_dispatched(job["job_id"], response["MessageId"])

    def dispatch_pending(self):
        sent = 0
        for job in self.store.pending_dispatches():
            try:
                self.dispatch(job)
                sent += 1
            except Exception as error:
                log.warning("Pending dispatch failed job=%s error=%s",
                            job["job_id"], type(error).__name__)
        return sent

    def get_job(self, job_id):
        job = self.store.get(job_id)
        if not job or job.get("merchant_id") != self.merchant_id:
            raise JobNotFound(job_id)
        return job

    def read_report(self, job_id):
        job = self.get_job(job_id)
        if job["job_status"] != "SUCCEEDED":
            raise ReportNotReady(job["job_status"])
        report = job.get("report", {})
        # Older successful jobs stored only the s3_uri, so support that format.
        uri = urlsplit(report.get("s3_uri", ""))
        bucket = report.get("bucket", uri.netloc)
        key = report.get("key", uri.path.lstrip("/"))
        if bucket != self.report_bucket or not key.startswith(f"{self.merchant_id}/{job['case_id']}/reports/"):
            raise ReportUnavailable("Unexpected stored report location.")
        response = self.object_client.get_object(Bucket=bucket, Key=key)
        with response["Body"] as body:
            text = body.read().decode("utf-8")
        return text


class DispatchLoop:
    """Small background thread; durable intent lives in DynamoDB, not this thread."""

    def __init__(self, service, interval=5):
        self.service, self.interval = service, interval
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stopped.is_set():
            try:
                self.service.dispatch_pending()
            except Exception as error:
                log.warning("Dispatcher unavailable error=%s", type(error).__name__)
            self.stopped.wait(self.interval)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stopped.set()
        self.thread.join()
