"""Store preliminary investigation drafts in LocalStack."""

from datetime import datetime, timezone
from uuid import uuid4
import json
import re

from app.local_aws import dynamodb, s3
from app.config import setting
from app.reporting import markdown_report


CASE_TABLE = setting("CASE_TABLE", "dispute-cases")
REPORT_BUCKET = setting("REPORT_BUCKET", "risk-evidence-local")


def upload_report(case_id: str, report_text: str, *, report_id=None,
                  generated_at=None, bucket=REPORT_BUCKET, merchant_id="MERCHANT-001") -> dict:
    """Store a document without publishing a case pointer.

    Workers reuse the job ID, checkpointed text and timestamp on recovery,
    so retries write identical bytes to the same object key.
    """
    if not re.fullmatch(r"CB-[A-Za-z0-9_-]{1,60}", case_id) or not re.fullmatch(r"MERCHANT-[A-Za-z0-9_-]{1,60}", merchant_id):
        raise ValueError("Invalid case or merchant identifier.")

    if not report_text.strip():
        raise ValueError("Cannot save an empty report.")

    report_id = report_id or str(uuid4())
    generated_at = generated_at or datetime.now(timezone.utc).isoformat()

    object_key = (
        f"{merchant_id}/{case_id}/reports/{report_id}.md"
    )

    structured = None
    if report_text.lstrip().startswith("{"):
        candidate = json.loads(report_text)
        if candidate.get("format") == "investigation-draft-v1":
            structured = candidate
            if (candidate["draft"]["case_id"] != case_id
                    or candidate["draft"]["merchant_id"] != merchant_id):
                raise ValueError("Report identity mismatch")
            report_text = markdown_report(candidate)
    document = (
        "# AI-generated preliminary draft\n\n"
        "Review status: PENDING_HUMAN_REVIEW\n\n"
        f"Generated at: {generated_at}\n\n"
        "---\n\n"
        f"{report_text}\n"
    )

    # First, store the document.
    s3.put_object(
        Bucket=bucket,
        Key=object_key,
        Body=document.encode("utf-8"),
        ContentType="text/markdown; charset=utf-8",
    )

    extra = {}
    if structured:
        json_key = object_key.removesuffix(".md") + ".json"
        s3.put_object(Bucket=bucket, Key=json_key, Body=json.dumps(structured).encode(),
                      ContentType="application/json")
        extra["structured_key"] = json_key

    return {
        "report_id": report_id,
        "report_status": "PENDING_HUMAN_REVIEW",
        "s3_uri": f"s3://{bucket}/{object_key}",
        "bucket": bucket,
        "key": object_key,
        "generated_at": generated_at,
        **extra,
    }


def save_report(case_id: str, report_text: str) -> dict:
    """Standalone CLI path; workers use fenced transactional publication."""
    report = upload_report(case_id, report_text)

    # Then, point the existing case to the saved document.
    dynamodb.Table(CASE_TABLE).update_item(
        Key={"case_id": case_id},
        UpdateExpression=(
            "SET report_status = :status, "
            "report_s3_bucket = :bucket, "
            "report_s3_key = :key, "
            "report_id = :report_id, "
            "report_generated_at = :generated_at"
        ),
        ConditionExpression=(
            "attribute_exists(case_id) AND merchant_id = :merchant"
        ),
        ExpressionAttributeValues={
            ":status": "PENDING_HUMAN_REVIEW",
            ":bucket": report["bucket"],
            ":key": report["key"],
            ":report_id": report["report_id"],
            ":generated_at": report["generated_at"],
            ":merchant": "MERCHANT-001",
        },
    )

    return report
