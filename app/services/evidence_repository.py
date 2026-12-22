"""Scoped, parameterized evidence reads; no model-supplied SQL or object keys."""
import json
from decimal import Decimal

from app.config import ROOT, setting
from app.local_aws import dynamodb, s3


def native(value):
    return json.loads(json.dumps(value, default=lambda x: int(x) if isinstance(x, Decimal) else str(x)))


class EvidenceRepository:
    def __init__(self, merchant_id):
        self.merchant_id = merchant_id

    def case(self, case_id):
        row = dynamodb.Table(setting("CASE_TABLE", "dispute-cases")).get_item(
            Key={"case_id": case_id}, ConsistentRead=True).get("Item")
        if not row or row.get("merchant_id") != self.merchant_id:
            raise LookupError("Case not found in the authorized merchant scope.")
        allowed = ("case_id", "merchant_id", "amount_minor", "currency", "reason", "status", "deadline_at")
        return {"data": native({k: row[k] for k in allowed if k in row}),
                "source_id": f"case:{case_id}", "source": "DynamoDB case record"}

    def relational(self, case_id, kind):
        self.case(case_id)  # Tenant authorization before every read.
        columns = {"transaction": "transaction_data", "order": "order_data",
                   "refund": "refund_data", "communications": "communications"}
        if kind not in columns:
            raise ValueError("Unknown evidence type")
        if setting("EVIDENCE_BACKEND", "postgres") == "fixture":
            if setting("ENVIRONMENT", "local") != "local":
                raise ValueError("Fixture data is disabled in AWS.")
            rows = json.loads((ROOT / "data/scenarios.json").read_text())
            row = next((r for r in rows if r["case_id"] == case_id and r["merchant_id"] == self.merchant_id), None)
            if row is None:
                raise LookupError("Evidence not found")
            data = row[kind]
            backend = "synthetic fixture"
        else:
            import psycopg
            from psycopg import sql
            from app.services.postgres import database_url
            with psycopg.connect(database_url(), connect_timeout=5) as connection:
                connection.execute("SET TRANSACTION READ ONLY")
                result = connection.execute(sql.SQL(
                    "SELECT {} FROM case_evidence WHERE merchant_id = %s AND case_id = %s"
                ).format(sql.Identifier(columns[kind])), (self.merchant_id, case_id)).fetchone()
                if result is None:
                    raise LookupError("Evidence not found")
                data = result[0]
            backend = "PostgreSQL"
        return {"data": data, "source_id": f"{kind}:{case_id}", "source": backend}

    def delivery(self, case_id):
        self.case(case_id)
        key = f"{self.merchant_id}/{case_id}/delivery-proof.json"
        response = s3.get_object(Bucket=setting("REPORT_BUCKET", "risk-evidence-local"), Key=key)
        with response["Body"] as body:
            data = json.load(body)
        if data.get("case_id") != case_id or data.get("merchant_id") != self.merchant_id:
            raise ValueError("Evidence identity mismatch")
        return {"data": data, "source_id": f"delivery:{case_id}", "source": f"s3://{setting('REPORT_BUCKET', 'risk-evidence-local')}/{key}"}
