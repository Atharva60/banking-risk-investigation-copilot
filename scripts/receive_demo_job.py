"""Receive and acknowledge a demo message without running an agent."""

import json

from app.local_aws import sqs
from app.services.queue_service import get_queue_url


def main() -> None:
    queue_url = get_queue_url()

    print("Waiting up to 10 seconds for a demo job...")

    response = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=1,
        WaitTimeSeconds=10,
        VisibilityTimeout=60,
        MessageSystemAttributeNames=[
            "ApproximateReceiveCount",
        ],
    )

    messages = response.get("Messages", [])

    if not messages:
        print("No message was returned. Nothing was processed.")
        return

    message = messages[0]

    try:
        job = json.loads(message["Body"])

        if (
            job.get("schema_version") != 1
            or job.get("case_id") != "CB-1001"
            or job.get("merchant_id") != "MERCHANT-001"
            or not isinstance(job.get("job_id"), str)
            or not job["job_id"]
        ):
            raise ValueError("Unexpected demo job format.")

        print("\nReceived job:")
        print(json.dumps(job, indent=2))

        receive_count = message.get("Attributes", {}).get(
            "ApproximateReceiveCount", "unknown"
        )
        print("\nApproximate receive count:", receive_count)

        # Our task in this exercise is only to read and display the job.
        # No investigation or report generation happens here.
        print("Demo inspection completed; no model was called.")

    except (ValueError, TypeError, AttributeError) as error:
        print(f"Message could not be inspected: {error}")
        print("Leaving it in SQS for later inspection.")
        return

    sqs.delete_message(
        QueueUrl=queue_url,
        ReceiptHandle=message["ReceiptHandle"],
    )

    print("Acknowledged the inspected message by deleting it from SQS.")


if __name__ == "__main__":
    main()