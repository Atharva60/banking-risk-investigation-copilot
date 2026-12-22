"""Durable leases, generation checkpoints, and fenced report publication."""

import time
from itertools import islice
from datetime import datetime, timezone
from uuid import uuid4

from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.exceptions import ClientError

from app.local_aws import raw_dynamodb
from app.config import setting


class LeaseLost(RuntimeError):
    """This attempt no longer owns the job."""


class IdempotencyConflict(ValueError):
    """An existing submission key was used with different request data."""


def attributes(values):
    return {key: TypeSerializer().serialize(value) for key, value in values.items()}


class JobStore:
    def __init__(self, table=None, case_table=None):
        self.table = table or setting("JOB_TABLE", "investigation-jobs")
        self.case_table = case_table or setting("CASE_TABLE", "dispute-cases")
        self.client = raw_dynamodb

    def get(self, job_id):
        item = self.client.get_item(
            TableName=self.table, Key=attributes({"job_id": job_id}),
            ConsistentRead=True,
        ).get("Item")
        if item is None:
            return None
        return {key: TypeDeserializer().deserialize(value) for key, value in item.items()}

    def create_submission(self, job, fingerprint):
        """One atomic write is both the job record and durable dispatch intent."""
        item = {
            **job, "job_status": "QUEUED", "attempt_count": 0,
            "dispatch_pending": True, "request_fingerprint": fingerprint,
        }
        try:
            self.client.put_item(
                TableName=self.table, Item=attributes(item),
                ConditionExpression="attribute_not_exists(job_id)",
            )
            return item, False
        except ClientError as error:
            if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
        existing = self.get(job["job_id"])
        if existing is None or existing.get("request_fingerprint") != fingerprint:
            raise IdempotencyConflict("Idempotency key belongs to another request.")
        return existing, True

    def pending_dispatches(self, limit=100):
        """Small local-demo outbox scan; production should use an index/stream."""
        pages = self.client.get_paginator("scan").paginate(
            TableName=self.table, ConsistentRead=True,
            FilterExpression="dispatch_pending = :pending",
            ExpressionAttributeValues=attributes({":pending": True}),
            ProjectionExpression="job_id, case_id, merchant_id, submitted_at, schema_version",
            PaginationConfig={"PageSize": 100},
        )
        items = (item for page in pages for item in page.get("Items", []))
        for item in islice(items, limit):
            yield {key: TypeDeserializer().deserialize(value) for key, value in item.items()}

    def mark_dispatched(self, job_id, message_id):
        # Never overwrite job_status here: a worker may already have claimed or
        # completed the job between send_message and this update.
        self.client.update_item(
            TableName=self.table, Key=attributes({"job_id": job_id}),
            UpdateExpression=(
                "SET dispatch_pending = :no, sqs_message_id = :message, dispatched_at = :at"
            ),
            ConditionExpression="attribute_exists(job_id)",
            ExpressionAttributeValues=attributes({
                ":no": False, ":message": message_id,
                ":at": datetime.now(timezone.utc).isoformat(),
            }),
        )

    def claim(self, job, lease_seconds, max_attempts):
        token = str(uuid4())
        now = int(time.time())
        try:
            response = self.client.update_item(
                TableName=self.table, Key=attributes({"job_id": job["job_id"]}),
                UpdateExpression=(
                    "SET #s = :running, owner_token = :token, lease_until = :until, "
                    "case_id = :case, merchant_id = :merchant, "
                    "attempt_count = if_not_exists(attempt_count, :zero) + :one"
                ),
                ConditionExpression=(
                    "attribute_not_exists(job_id) OR "
                    "(case_id = :case AND merchant_id = :merchant AND "
                    "attempt_count < :max AND (#s = :queued OR #s = :retry OR "
                    "(#s = :running AND lease_until <= :now)))"
                ),
                ExpressionAttributeNames={"#s": "job_status"},
                ExpressionAttributeValues=attributes({
                    ":running": "RUNNING", ":retry": "RETRYABLE", ":queued": "QUEUED", ":token": token,
                    ":until": now + lease_seconds, ":now": now,
                    ":case": job["case_id"], ":merchant": job["merchant_id"],
                    ":zero": 0, ":one": 1, ":max": max_attempts,
                }), ReturnValues="ALL_NEW",
            )
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return None
            raise
        return token, int(response["Attributes"]["attempt_count"]["N"])

    def _owned_update(self, job_id, token, expression, values):
        try:
            return self.client.update_item(
                TableName=self.table, Key=attributes({"job_id": job_id}),
                UpdateExpression=expression,
                ConditionExpression=(
                    "#s = :running AND owner_token = :token AND lease_until > :now"
                ),
                ExpressionAttributeNames={"#s": "job_status"},
                ExpressionAttributeValues=attributes({
                    ":running": "RUNNING", ":token": token,
                    ":now": int(time.time()), **values,
                }), ReturnValues="ALL_NEW",
            )
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise LeaseLost(job_id) from error
            raise

    def renew(self, job_id, token, lease_seconds):
        self._owned_update(job_id, token, "SET lease_until = :until", {
            ":until": int(time.time()) + lease_seconds,
        })

    def checkpoint(self, job_id, token, text):
        if not text.strip() or len(text.encode("utf-8")) > 250_000:
            raise ValueError("Draft must be nonempty and at most 250 KB.")
        self._owned_update(job_id, token,
            "SET draft_text = if_not_exists(draft_text, :text), "
            "draft_generated_at = if_not_exists(draft_generated_at, :at)", {
                ":text": text, ":at": datetime.now(timezone.utc).isoformat(),
            })

    def fail(self, job_id, token, attempt, max_attempts, error_name):
        self._owned_update(job_id, token,
            "SET #s = :next, last_error_type = :error REMOVE owner_token, lease_until", {
                ":next": "FAILED" if attempt >= max_attempts else "RETRYABLE",
                ":error": error_name,
            })

    def exhaust(self, job_id, max_attempts):
        """Retire an expired final attempt without another model call."""
        try:
            self.client.update_item(
                TableName=self.table, Key=attributes({"job_id": job_id}),
                UpdateExpression="SET #s = :failed REMOVE owner_token, lease_until",
                ConditionExpression=(
                    "attempt_count >= :max AND (#s = :retry OR "
                    "(#s = :running AND lease_until <= :now))"
                ),
                ExpressionAttributeNames={"#s": "job_status"},
                ExpressionAttributeValues=attributes({
                    ":failed": "FAILED", ":retry": "RETRYABLE", ":running": "RUNNING",
                    ":max": max_attempts, ":now": int(time.time()),
                }),
            )
        except ClientError as error:
            if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise

    def complete(self, job, token, report):
        """Publish the case pointer and job success in one DynamoDB transaction."""
        self.client.transact_write_items(TransactItems=[
            {"Update": {
                "TableName": self.table, "Key": attributes({"job_id": job["job_id"]}),
                "UpdateExpression": (
                    "SET #s = :done, report = :report REMOVE owner_token, lease_until"
                ),
                "ConditionExpression": (
                    "#s = :running AND owner_token = :token AND lease_until > :now "
                    "AND case_id = :case AND merchant_id = :merchant"
                ),
                "ExpressionAttributeNames": {"#s": "job_status"},
                "ExpressionAttributeValues": attributes({
                    ":done": "SUCCEEDED", ":running": "RUNNING", ":report": report,
                    ":token": token, ":now": int(time.time()),
                    ":case": job["case_id"], ":merchant": job["merchant_id"],
                }),
            }},
            {"Update": {
                "TableName": self.case_table,
                "Key": attributes({"case_id": job["case_id"]}),
                "UpdateExpression": (
                    "SET report_status = :status, report_s3_bucket = :bucket, "
                    "report_s3_key = :key, report_id = :id, report_generated_at = :at"
                ),
                "ConditionExpression": "attribute_exists(case_id) AND merchant_id = :merchant",
                "ExpressionAttributeValues": attributes({
                    ":status": report["report_status"], ":bucket": report["bucket"],
                    ":key": report["key"], ":id": report["report_id"],
                    ":at": report["generated_at"], ":merchant": job["merchant_id"],
                }),
            }},
        ])


def get_job(job_id):
    """Compatibility reader used by scripts/replay_job.py."""
    return JobStore().get(job_id)
