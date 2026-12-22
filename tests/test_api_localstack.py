"""HTTP + durable dispatch + real LocalStack worker integration; no Gemini calls."""

import json
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from botocore.exceptions import EndpointConnectionError
from fastapi.testclient import TestClient

from app.local_aws import sqs
from app.main import create_app
from app.services.investigation_service import InvestigationService
from app.services.job_store import JobStore, attributes
from tests.test_worker_localstack import LocalStackResources


@unittest.skipUnless(os.getenv("RUN_LOCALSTACK_TESTS") == "1", "Requires LocalStack")
class ApiIntegrationTests(LocalStackResources):
    def setUp(self):
        super().setUp()
        # Stable idempotency keys intentionally persist. Give each test its own
        # outbox table so retries/scans cannot consume a previous test's intent.
        self.test_jobs_table = f"api-test-jobs-{uuid4().hex[:12]}"
        self.store.client.create_table(
            TableName=self.test_jobs_table, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "job_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "job_id", "AttributeType": "S"}],
        )
        self.store.client.get_waiter("table_exists").wait(TableName=self.test_jobs_table)
        self.store = JobStore(self.test_jobs_table, self.cases_table)
        self.service = InvestigationService(store=self.store, queue_url=self.queue,
                                            report_bucket=self.bucket)
        self.app = create_app(service=self.service, start_dispatcher=False)
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.store.client.delete_table(TableName=self.test_jobs_table)
        super().tearDown()

    def submit(self, key="api-test-001", case_id="CB-1001", client=None):
        return (client or self.client).post("/investigations", json={"case_id": case_id},
                                           headers={"Idempotency-Key": key})

    def test_health_and_openapi(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        schema = self.client.get("/openapi.json").json()
        self.assertIn("/investigations/{job_id}/report", schema["paths"])

    def test_accepted_job_status_and_pending_report(self):
        response = self.submit()
        self.assertEqual(response.status_code, 202, response.text)
        body = response.json()
        self.assertEqual(body["job_status"], "QUEUED")
        self.assertFalse(body["dispatch_pending"])
        self.assertEqual(response.headers["Location"], body["status_url"])
        status = self.client.get(body["status_url"])
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()["attempt_count"], 0)
        self.assertFalse(status.json()["report_available"])
        self.assertEqual(self.client.get(body["report_url"]).status_code, 409)

    def test_repeated_key_reuses_job_and_does_not_resend(self):
        first, second = self.submit(), self.submit()
        self.assertEqual(first.status_code, 202)
        self.assertEqual(first.json()["job_id"], second.json()["job_id"])
        self.assertFalse(first.json()["reused"])
        self.assertTrue(second.json()["reused"])
        messages = sqs.receive_message(QueueUrl=self.queue, MaxNumberOfMessages=10,
                                      WaitTimeSeconds=1).get("Messages", [])
        self.assertEqual(len(messages), 1)

    def test_concurrent_submissions_share_one_logical_job(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.service.submit("CB-1001", "parallel-001"), range(6)))
        self.assertEqual(len({r["job"]["job_id"] for r in results}), 1)
        self.assertEqual(sum(not r["reused"] for r in results), 1)

    def test_different_keys_create_distinct_jobs(self):
        first = self.submit("different-key-a").json()
        second = self.submit("different-key-b").json()
        self.assertNotEqual(first["job_id"], second["job_id"])

    def test_validation_unknown_ids_and_unknown_case(self):
        self.assertEqual(self.client.post("/investigations", json={"case_id": "CB-1001"}).status_code, 422)
        self.assertEqual(self.submit("bad key!").status_code, 422)
        extra = self.client.post("/investigations", json={"case_id": "CB-1001", "merchant_id": "other"},
                                 headers={"Idempotency-Key": "valid-key-001"})
        self.assertEqual(extra.status_code, 422)
        self.assertEqual(self.submit(case_id="CB-OTHER").status_code, 404)
        self.assertEqual(self.client.get("/investigations/not-a-uuid/status").status_code, 422)
        unknown = str(uuid4())
        self.assertEqual(self.client.get(f"/investigations/{unknown}/status").status_code, 404)
        self.assertEqual(self.client.get(f"/investigations/{unknown}/report").status_code, 404)

    def test_database_failure_does_not_send_or_accept(self):
        with patch.object(self.store.client, "put_item", side_effect=EndpointConnectionError(endpoint_url="local")), \
             patch.object(self.service.queue_client, "send_message") as send:
            response = self.submit()
            self.assertEqual(response.status_code, 503)
            send.assert_not_called()
            self.assertNotIn("local", response.text)

    def test_queue_outage_is_recovered_after_api_restart(self):
        with patch.object(self.service.queue_client, "send_message",
                          side_effect=EndpointConnectionError(endpoint_url="local")):
            response = self.submit()
        self.assertEqual(response.status_code, 202)
        body = response.json()
        self.assertTrue(body["dispatch_pending"])
        self.assertEqual(self.store.get(body["job_id"])["job_status"], "QUEUED")

        replacement = InvestigationService(store=self.store, queue_url=self.queue, report_bucket=self.bucket)
        restarted_app = create_app(service=replacement, dispatch_interval=0.05)
        with TestClient(restarted_app):
            deadline = time.monotonic() + 5
            while self.store.get(body["job_id"])["dispatch_pending"] and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertFalse(self.store.get(body["job_id"])["dispatch_pending"])
        message = sqs.receive_message(QueueUrl=self.queue, WaitTimeSeconds=1)["Messages"][0]
        self.assertEqual(json.loads(message["Body"])["job_id"], body["job_id"])
        self.assertEqual(self.calls, [])

    def test_send_acknowledgement_gap_recovers_without_second_generation(self):
        with patch.object(self.store, "mark_dispatched", side_effect=OSError("Lost send acknowledgement")):
            response = self.submit()
        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.json()["dispatch_pending"])
        self.assertEqual(self.service.dispatch_pending(), 1)
        worker = self.worker()
        self.run_until(worker, "succeeded")
        self.run_until(worker, "duplicate")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.client.get(response.json()["report_url"]).status_code, 200)

    def test_fast_worker_cannot_be_reset_to_queued_by_dispatch(self):
        real_send = sqs.send_message
        worker = self.worker()
        def send_and_process(**kwargs):
            result = real_send(**kwargs)
            self.run_until(worker, "succeeded")
            return result
        with patch.object(self.service.queue_client, "send_message", side_effect=send_and_process):
            response = self.submit()
        self.assertEqual(response.status_code, 202, response.text)
        self.assertEqual(response.json()["job_status"], "SUCCEEDED")
        self.assertFalse(response.json()["dispatch_pending"])

    def test_reports_are_job_specific_and_status_is_redacted(self):
        first = self.submit("report-key-first").json()
        self.run_until(self.worker(generate=lambda _: "First synthetic report"), "succeeded")
        second = self.submit("report-key-second").json()
        self.run_until(self.worker(generate=lambda _: "Second synthetic report"), "succeeded")
        first_report = self.client.get(first["report_url"])
        self.assertEqual(first_report.status_code, 200)
        self.assertIn("First synthetic report", first_report.text)
        self.assertNotIn("Second synthetic report", first_report.text)
        self.assertIn("Second synthetic report", self.client.get(second["report_url"]).text)
        self.assertEqual(first_report.headers["X-Report-Status"], "PENDING_HUMAN_REVIEW")
        status = self.client.get(first["status_url"]).json()
        self.assertTrue(status["report_available"])
        for field in ["owner_token", "lease_until", "draft_text", "request_fingerprint"]:
            self.assertNotIn(field, status)

    def test_report_storage_failure_returns_503(self):
        body = self.submit().json()
        self.run_until(self.worker(), "succeeded")
        with patch.object(self.service.object_client, "get_object",
                          side_effect=EndpointConnectionError(endpoint_url="local")):
            response = self.client.get(body["report_url"])
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.headers["Retry-After"], "5")

    def test_conflicting_fingerprint_returns_409(self):
        body = self.submit().json()
        self.store.client.update_item(TableName=self.store.table,
            Key=attributes({"job_id": body["job_id"]}),
            UpdateExpression="SET request_fingerprint = :different",
            ExpressionAttributeValues=attributes({":different": "different-request"}))
        self.assertEqual(self.submit().status_code, 409)

    def test_pending_scan_handles_more_than_one_page(self):
        for i in range(105):
            job = {**self.job, "job_id": str(uuid4()), "submitted_at": "synthetic-test"}
            self.store.create_submission(job, f"fingerprint-{i}")
        pending = list(self.store.pending_dispatches(limit=200))
        self.assertEqual(len(pending), 105)


if __name__ == "__main__":
    unittest.main()
