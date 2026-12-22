"""Versioned analyst decisions and append-only audit events committed together."""
from datetime import datetime, timezone
from uuid import uuid4
from app.config import setting
from app.services.job_store import attributes


class ReviewService:
    def __init__(self, investigations, audit_table=None):
        self.service = investigations
        self.audit_table = audit_table or setting("AUDIT_TABLE", "investigation-audit")

    def record(self, job_id, decision, expected_version, comment):
        job = self.service.get_job(job_id)
        if job["job_status"] != "SUCCEEDED":
            raise ValueError("Only completed drafts can be reviewed.")
        at = datetime.now(timezone.utc).isoformat()
        version = expected_version + 1
        event = {"job_id": job_id, "event_id": f"{at}#{uuid4()}", "event_type": "REVIEW",
                 "merchant_id": self.service.merchant_id, "actor_id": self.service.actor_id,
                 "decision": decision, "comment": comment, "version": version,
                 "report_id": job["report"]["report_id"], "created_at": at}
        self.service.store.client.transact_write_items(TransactItems=[
            {"Update": {"TableName": self.service.store.table, "Key": attributes({"job_id": job_id}),
                "UpdateExpression": "SET review_status = :decision, review_version = :version, reviewed_at = :at",
                "ConditionExpression": ("merchant_id = :merchant AND #s = :done AND "
                    "(review_version = :expected OR (attribute_not_exists(review_version) AND :expected = :zero))"),
                "ExpressionAttributeNames": {"#s": "job_status"},
                "ExpressionAttributeValues": attributes({":decision": decision, ":version": version,
                    ":at": at, ":merchant": self.service.merchant_id, ":done": "SUCCEEDED",
                    ":expected": expected_version, ":zero": 0})}},
            {"Put": {"TableName": self.audit_table, "Item": attributes(event),
                     "ConditionExpression": "attribute_not_exists(event_id)"}},
        ])
        return event

    def feedback(self, job_id, rating, comment):
        self.service.get_job(job_id)
        event = {"job_id": job_id, "event_id": f"{datetime.now(timezone.utc).isoformat()}#{uuid4()}",
                 "event_type": "FEEDBACK", "merchant_id": self.service.merchant_id,
                 "actor_id": self.service.actor_id, "rating": rating, "comment": comment}
        self.service.store.client.put_item(TableName=self.audit_table, Item=attributes(event),
            ConditionExpression="attribute_not_exists(event_id)")
        return event

    def history(self, job_id):
        self.service.get_job(job_id)
        events = []
        pages = self.service.store.client.get_paginator("query").paginate(
            TableName=self.audit_table, KeyConditionExpression="job_id = :job",
            ExpressionAttributeValues=attributes({":job": job_id}), ConsistentRead=True)
        from boto3.dynamodb.types import TypeDeserializer
        for page in pages:
            events.extend({k: TypeDeserializer().deserialize(v) for k,v in row.items()} for row in page.get("Items", []))
        return events
