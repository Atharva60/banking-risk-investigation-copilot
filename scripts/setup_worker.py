"""Configure local resources for the investigation worker."""

import json

from botocore.exceptions import ClientError

from app.local_aws import dynamodb, sqs
from app.services.queue_service import get_queue_url
from app.worker import WorkerSettings
from app.config import setting


def main() -> None:
    try:
        table = dynamodb.create_table(
            TableName=setting("JOB_TABLE", "investigation-jobs"),
            KeySchema=[
                {"AttributeName": "job_id", "KeyType": "HASH"}
            ],
            AttributeDefinitions=[
                {"AttributeName": "job_id", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceInUseException":
            raise
        table = dynamodb.Table(setting("JOB_TABLE", "investigation-jobs"))

    table.wait_until_exists()

    dlq_url = sqs.create_queue(
        QueueName=setting("DLQ_NAME", "chargeback-investigations-dlq"),
        Attributes={"MessageRetentionPeriod": "1209600"},
    )["QueueUrl"]

    dlq_arn = sqs.get_queue_attributes(
        QueueUrl=dlq_url,
        AttributeNames=["QueueArn"],
    )["Attributes"]["QueueArn"]

    sqs.set_queue_attributes(
        QueueUrl=get_queue_url(),
        Attributes={
            "VisibilityTimeout": str(WorkerSettings().visibility_seconds),
            "RedrivePolicy": json.dumps({
                "deadLetterTargetArn": dlq_arn,
                "maxReceiveCount": "3",
            }),
        },
    )

    print("Job table ready: investigation-jobs")
    print("Dead-letter queue ready:", dlq_url)
    print("Source queue configured for bounded redelivery.")


if __name__ == "__main__":
    main()
