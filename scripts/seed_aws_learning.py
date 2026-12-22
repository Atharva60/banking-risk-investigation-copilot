"""Seed existing AWS learning resources without overwriting existing data."""

import argparse
import json
import re

from botocore.exceptions import ClientError

from app.config import ROOT, setting


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--write",
        action="store_true",
        help="Explicitly allow synthetic data writes.",
    )
    args = parser.parse_args()

    if not args.write:
        raise SystemExit("No writes performed. Supply --write to seed data.")

    if setting("ENVIRONMENT") != "aws":
        raise SystemExit("This script requires ENVIRONMENT=aws.")

    if setting("AWS_REGION") != "us-east-1":
        raise SystemExit("This learning deployment requires us-east-1.")

    table_name = setting("CASE_TABLE")
    bucket_name = setting("REPORT_BUCKET")

    if table_name != "banking-risk-learning-cases":
        raise SystemExit("Unexpected CASE_TABLE; refusing to write.")

    account_id = setting("AWS_ACCOUNT_ID", "")
    if not re.fullmatch(r"\d{12}", account_id):
        raise SystemExit("A valid AWS_ACCOUNT_ID is required; refusing to write.")
    expected_bucket = f"banking-risk-learning-{account_id}-us-east-1-evidence"
    if bucket_name != expected_bucket:
        raise SystemExit("Unexpected REPORT_BUCKET; refusing to write.")

    from app.local_aws import dynamodb, s3

    table = dynamodb.Table(table_name)

    # Confirm resources exist before inserting data.
    table.load()
    s3.head_bucket(Bucket=bucket_name)

    cases = json.loads((ROOT / "data/scenarios.json").read_text())

    for case in cases:
        record = {
            key: case[key]
            for key in (
                "case_id",
                "merchant_id",
                "amount_minor",
                "currency",
                "reason",
                "status",
            )
        }

        try:
            table.put_item(
                Item=record,
                ConditionExpression="attribute_not_exists(case_id)",
            )
        except ClientError as error:
            code = error.response["Error"]["Code"]
            if code != "ConditionalCheckFailedException":
                raise

        delivery = {
            **case["delivery"],
            "case_id": case["case_id"],
            "merchant_id": case["merchant_id"],
            "synthetic": True,
        }
        key = (
            f"{case['merchant_id']}/{case['case_id']}/"
            "delivery-proof.json"
        )

        try:
            s3.put_object(
                Bucket=bucket_name,
                Key=key,
                Body=json.dumps(delivery).encode("utf-8"),
                ContentType="application/json",
                IfNoneMatch="*",
            )
        except ClientError as error:
            if error.response["Error"]["Code"] != "PreconditionFailed":
                raise

        print(f"Seed checked: {case['case_id']}")

    print("Synthetic AWS seed complete; existing records preserved.")


if __name__ == "__main__":
    main()
