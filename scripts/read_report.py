"""Read the latest saved report without invoking a model."""

from app.local_aws import dynamodb, s3


def main() -> None:
    response = dynamodb.Table("dispute-cases").get_item(
        Key={"case_id": "CB-1001"},
        ConsistentRead=True,
    )

    case = response.get("Item")

    if not case or "report_s3_key" not in case:
        raise LookupError("No saved report was found for CB-1001.")

    if case["merchant_id"] != "MERCHANT-001":
        raise ValueError("Case does not match the demo merchant.")

    print("Report ID:", case["report_id"])
    print("Review status:", case["report_status"])

    response = s3.get_object(
        Bucket=case["report_s3_bucket"],
        Key=case["report_s3_key"],
    )

    with response["Body"] as body:
        report = body.read().decode("utf-8")

    print("\n" + report)


if __name__ == "__main__":
    main()