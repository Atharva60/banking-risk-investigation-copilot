"""MCP, structured reports, review concurrency and tenant isolation; no models."""
import json
import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from app.config import ROOT
from app.context import merchant_scope
from app.agents.platform_agent import collect_packet, generate
from app.local_aws import raw_dynamodb, s3
from app.main import create_app
from app.services.investigation_service import InvestigationService
from app.services.job_store import attributes
from tests.test_worker_localstack import LocalStackResources


@unittest.skipUnless(os.getenv("RUN_LOCALSTACK_TESTS") == "1", "Requires LocalStack")
class PlatformTests(LocalStackResources):
    def setUp(self):
        super().setUp()
        self.audit_table = "platform-test-audit-"+uuid4().hex[:10]
        raw_dynamodb.create_table(TableName=self.audit_table, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName":"job_id","KeyType":"HASH"},{"AttributeName":"event_id","KeyType":"RANGE"}],
            AttributeDefinitions=[{"AttributeName":"job_id","AttributeType":"S"},{"AttributeName":"event_id","AttributeType":"S"}])
        self.environment = patch.dict(os.environ, {"CASE_TABLE":self.cases_table, "REPORT_BUCKET":self.bucket,
            "AUDIT_TABLE":self.audit_table, "MODEL_PROVIDER":"stub", "EVIDENCE_BACKEND":"fixture",
            "EVIDENCE_TRANSPORT":"mcp", "ALLOW_ANONYMOUS_DEMO":"true"})
        self.environment.start()
        for row in json.loads((ROOT/"data/scenarios.json").read_text()):
            raw_dynamodb.put_item(TableName=self.cases_table, Item=attributes({k:row[k] for k in
                ("case_id","merchant_id","amount_minor","currency","reason","status")}))
            proof = {**row["delivery"], "case_id":row["case_id"], "merchant_id":row["merchant_id"]}
            s3.put_object(Bucket=self.bucket, Key=f"{row['merchant_id']}/{row['case_id']}/delivery-proof.json",
                          Body=json.dumps(proof).encode())
        self.service = InvestigationService(store=self.store, queue_url=self.queue, report_bucket=self.bucket)
        self.client = TestClient(create_app(service=self.service,start_dispatcher=False))

    def tearDown(self):
        self.client.close(); self.environment.stop()
        raw_dynamodb.delete_table(TableName=self.audit_table)
        super().tearDown()

    def test_mcp_retrieves_all_evidence_and_refund(self):
        packet = collect_packet("CB-1002")
        self.assertEqual(packet["transport"], "mcp")
        self.assertEqual(packet["evidence"]["refund"]["data"]["amount_minor"], 12000)
        self.assertEqual(len(packet["evidence"]), 6)
        self.assertEqual(len(packet["policies"]), 3)

    def test_mcp_cannot_read_another_merchant(self):
        with self.assertRaises(ValueError): collect_packet("CB-2001")

    def test_structured_worker_pdf_and_review_audit(self):
        response = self.client.post("/investigations",json={"case_id":"CB-1001"},
            headers={"Idempotency-Key":"structured-"+uuid4().hex})
        self.assertEqual(response.status_code,202,response.text)
        job_id=response.json()["job_id"]
        self.run_until(self.worker(generate=generate),"succeeded",timeout=40)
        draft=self.client.get(f"/investigations/{job_id}/draft")
        self.assertEqual(draft.status_code,200,draft.text)
        self.assertEqual(draft.json()["report"]["generation"]["provider"],"stub")
        self.assertTrue(self.client.get(f"/investigations/{job_id}/report.pdf").content.startswith(b"%PDF"))
        decision={"decision":"CHANGES_REQUESTED","expected_version":0,"comment":"Inspect the signature first."}
        review=self.client.post(f"/investigations/{job_id}/review",json=decision)
        self.assertEqual(review.status_code,200,review.text)
        self.assertEqual(self.client.post(f"/investigations/{job_id}/review",json=decision).status_code,409)
        feedback=self.client.post(f"/investigations/{job_id}/feedback",json={"rating":4,"comment":"Useful draft."})
        self.assertEqual(feedback.status_code,200,feedback.text)
        events=self.client.get(f"/investigations/{job_id}/audit").json()
        self.assertEqual(len(events),2)

    def test_bearer_tenant_and_role_boundaries(self):
        grants={"test-tenant-one":{"merchant_id":"MERCHANT-001","actor_id":"a","role":"analyst"},
                "test-tenant-two":{"merchant_id":"MERCHANT-002","actor_id":"b","role":"reviewer"}}
        with patch.dict(os.environ,{"ALLOW_ANONYMOUS_DEMO":"false","API_TOKENS_JSON":json.dumps(grants)}):
            self.assertEqual(self.client.post("/investigations",json={"case_id":"CB-1001"},
                headers={"Idempotency-Key":"missing-auth"}).status_code,401)
            headers={"Authorization":"Bearer test-tenant-one","Idempotency-Key":"tenant-"+uuid4().hex}
            self.assertEqual(self.client.post("/investigations",json={"case_id":"CB-2001"},headers=headers).status_code,404)
            accepted=self.client.post("/investigations",json={"case_id":"CB-1001"},headers=headers).json()
            job_id=accepted["job_id"]
            self.assertEqual(self.client.get(f"/investigations/{job_id}/status",
                headers={"Authorization":"Bearer test-tenant-two"}).status_code,404)
            self.assertEqual(self.client.post(f"/investigations/{job_id}/review",headers=headers,
                json={"decision":"APPROVED","expected_version":0,"comment":"Review"}).status_code,403)


@unittest.skipUnless(os.getenv("RUN_POSTGRES_TESTS") == "1", "Requires migrated PostgreSQL")
class PostgresTests(unittest.TestCase):
    def test_reader_and_scoped_parameterized_queries(self):
        from app.services.postgres import database_url
        import psycopg
        with psycopg.connect(database_url()) as connection:
            row=connection.execute("SELECT refund_data FROM case_evidence WHERE merchant_id=%s AND case_id=%s",
                                   ("MERCHANT-001","CB-1002")).fetchone()
            self.assertEqual(row[0]["amount_minor"],12000)
            with self.assertRaises(psycopg.Error): connection.execute("DELETE FROM case_evidence")
