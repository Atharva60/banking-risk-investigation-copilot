"""Replay a completed demo job to check duplicate protection."""

import argparse
import json
from datetime import datetime, timezone
from uuid import UUID

from app.local_aws import sqs
from app.services.job_store import get_job
from app.services.queue_service import get_queue_url


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("job_id")
    args = parser.parse_args()

    UUID(args.job_id)

    existing = get_job(args.job_id)

    if not existing:
        raise LookupError("Job was not found in DynamoDB.")

    if existing["job_status"] != "SUCCEEDED":
        raise ValueError("Only replay a completed job for this exercise.")

    if (
        existing["case_id"] != "CB-1001"
        or existing["merchant_id"] != "MERCHANT-001"
    ):
        raise ValueError("Job does not belong to our demo case.")

    job = {
        "schema_version": 1,
        "job_id": args.job_id,
        "case_id": existing["case_id"],
        "merchant_id": existing["merchant_id"],
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }

    response = sqs.send_message(
        QueueUrl=get_queue_url(),
        MessageBody=json.dumps(job),
    )

    print("Replayed job:", args.job_id)
    print("New SQS message ID:", response["MessageId"])
    print("Previously saved report:", existing["report"]["s3_uri"])


if __name__ == "__main__":
    main()