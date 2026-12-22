"""Read-only evidence tools for our single-case learning exercise."""

import json

from strands import tool

from app.local_aws import dynamodb, s3


CASE_TABLE = "dispute-cases"
EVIDENCE_BUCKET = "risk-evidence-local"

DEMO_CASE_ID = "CB-1001"
DEMO_MERCHANT_ID = "MERCHANT-001"


def _require_demo_case(case_id: str) -> None:
    """Restrict this exercise to the seeded synthetic case."""
    if case_id != DEMO_CASE_ID:
        raise ValueError("This demo supports only case CB-1001.")


@tool
def get_dispute_case(case_id: str) -> dict:
    """Retrieve a synthetic dispute's amount, currency, reason, and status.

    Args:
        case_id: The dispute identifier. This demo supports CB-1001.
    """
    _require_demo_case(case_id)

    response = dynamodb.Table(CASE_TABLE).get_item(
        Key={"case_id": case_id},
        ConsistentRead=True,
    )

    item = response.get("Item")

    if item is None:
        raise LookupError(f"Case {case_id} was not found.")

    if item["merchant_id"] != DEMO_MERCHANT_ID:
        raise ValueError("Case does not belong to the demo merchant.")

    # DynamoDB's resource interface returns numbers as Decimal objects.
    # Convert our integer monetary amount into a JSON-compatible integer.
    return {
        "case_id": item["case_id"],
        "merchant_id": item["merchant_id"],
        "amount_minor": int(item["amount_minor"]),
        "currency": item["currency"],
        "reason": item["reason"],
        "status": item["status"],
        "source": {
            "service": "dynamodb",
            "table": CASE_TABLE,
            "key": {"case_id": case_id},
        },
    }


@tool
def get_delivery_proof(case_id: str) -> dict:
    """Retrieve the synthetic delivery record for a dispute.

    A delivery status is evidence to review, not a final dispute decision.

    Args:
        case_id: The dispute identifier. This demo supports CB-1001.
    """
    _require_demo_case(case_id)

    object_key = (
        f"{DEMO_MERCHANT_ID}/{case_id}/delivery-proof.json"
    )

    response = s3.get_object(
        Bucket=EVIDENCE_BUCKET,
        Key=object_key,
    )

    with response["Body"] as body:
        evidence = json.loads(body.read())

    if (
        evidence["case_id"] != case_id
        or evidence["merchant_id"] != DEMO_MERCHANT_ID
    ):
        raise ValueError("Delivery evidence does not match the demo case.")

    return {
        "evidence": evidence,
        "source": {
            "service": "s3",
            "bucket": EVIDENCE_BUCKET,
            "key": object_key,
        },
    }
