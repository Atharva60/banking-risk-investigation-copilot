"""Create local resources and additive synthetic cases without resetting existing jobs."""
import json
from botocore.exceptions import ClientError
from app.config import ROOT, setting
from app.local_aws import dynamodb, s3, sqs
from app.services.job_store import attributes, JobStore
from scripts.setup_worker import main as setup_worker


def ensure_table(name, keys):
    try:
        table = dynamodb.create_table(TableName=name, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": k, "KeyType": "HASH" if i == 0 else "RANGE"} for i,k in enumerate(keys)],
            AttributeDefinitions=[{"AttributeName": k, "AttributeType": "S"} for k in keys])
        table.wait_until_exists()
    except ClientError as error:
        if error.response["Error"]["Code"] != "ResourceInUseException":
            raise


def main():
    case_table = setting("CASE_TABLE", "dispute-cases")
    bucket = setting("REPORT_BUCKET", "risk-evidence-local")
    ensure_table(case_table, ["case_id"])
    ensure_table(setting("AUDIT_TABLE", "investigation-audit"), ["job_id", "event_id"])
    sqs.create_queue(QueueName=setting("QUEUE_NAME", "chargeback-investigations"))
    try:
        s3.head_bucket(Bucket=bucket)
    except ClientError:
        args = {"Bucket": bucket}
        region = setting("AWS_REGION", "eu-west-2")
        if region != "us-east-1":
            args["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3.create_bucket(**args)
    setup_worker()
    for case in json.loads((ROOT / "data/scenarios.json").read_text()):
        record = {k: case[k] for k in ("case_id", "merchant_id", "amount_minor", "currency", "reason", "status")}
        try:
            dynamodb.Table(case_table).put_item(Item=record, ConditionExpression="attribute_not_exists(case_id)")
        except ClientError as error:
            if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
        delivery = {**case["delivery"], "case_id": case["case_id"], "merchant_id": case["merchant_id"], "synthetic": True}
        key = f"{case['merchant_id']}/{case['case_id']}/delivery-proof.json"
        # Preserve the evidence used by previous lessons/reports.
        try:
            s3.put_object(Bucket=bucket, Key=key, Body=json.dumps(delivery).encode(),
                          ContentType="application/json", IfNoneMatch="*")
        except ClientError as error:
            if error.response["Error"]["Code"] != "PreconditionFailed":
                raise
    print("Four synthetic cases and evidence available. Existing case/job/report state preserved.")


if __name__ == "__main__":
    main()
