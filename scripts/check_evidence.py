"""Exercise our tools directly without calling an LLM."""

import json

from app.tools.evidence import (
    get_delivery_proof,
    get_dispute_case,
)


def main() -> None:
    case_id = "CB-1001"

    print("1. Reading the dispute from DynamoDB")
    case = get_dispute_case(case_id)
    print(json.dumps(case, indent=2))

    print("\n2. Reading the delivery evidence from S3")
    delivery = get_delivery_proof(case_id)
    print(json.dumps(delivery, indent=2))


if __name__ == "__main__":
    main()
