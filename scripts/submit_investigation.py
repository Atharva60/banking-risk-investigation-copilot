"""Submit one synthetic investigation request."""

import json

from app.services.queue_service import submit_investigation


def main() -> None:
    result = submit_investigation("CB-1001")

    print("Investigation request durably accepted:")
    print(json.dumps(result, indent=2))
    print("\nThis does not mean the investigation has been processed.")
    if result["dispatch_pending"]:
        print("Queue dispatch is pending. Run the API or scripts.dispatch_jobs for recovery.")


if __name__ == "__main__":
    main()
