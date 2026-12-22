"""Publish synthetic investigation requests to LocalStack SQS."""

from uuid import uuid4

from app.local_aws import sqs
from app.config import setting


QUEUE_NAME = setting("QUEUE_NAME", "chargeback-investigations")


def get_queue_url() -> str:
    if setting("QUEUE_URL"):
        return setting("QUEUE_URL")
    response = sqs.get_queue_url(
        QueueName=QUEUE_NAME,
    )
    return response["QueueUrl"]


def submit_investigation(case_id: str, idempotency_key: str | None = None) -> dict:
    # Lazy import avoids a cycle: the service uses get_queue_url above.
    from app.services.investigation_service import InvestigationService
    return InvestigationService().submit(case_id, idempotency_key or str(uuid4()))
