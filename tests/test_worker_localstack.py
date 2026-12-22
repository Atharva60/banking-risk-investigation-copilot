"""Integration checks against isolated LocalStack resources; no model calls."""

import json
import os
import subprocess
import sys
import threading
import time
import unittest
from functools import partial
from uuid import uuid4

from botocore.exceptions import ClientError

from app.local_aws import raw_dynamodb, s3, sqs
from app.services.job_store import JobStore, LeaseLost, attributes
from app.services.report_store import upload_report
from app.worker import InvestigationWorker, WorkerSettings


class LocalStackResources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suffix = uuid4().hex[:12]
        cls.jobs_table = f"worker-test-jobs-{suffix}"
        cls.cases_table = f"worker-test-cases-{suffix}"
        cls.bucket = f"worker-test-reports-{suffix}"
        for table, key in [(cls.jobs_table, "job_id"), (cls.cases_table, "case_id")]:
            raw_dynamodb.create_table(
                TableName=table, BillingMode="PAY_PER_REQUEST",
                KeySchema=[{"AttributeName": key, "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": key, "AttributeType": "S"}],
            )
            raw_dynamodb.get_waiter("table_exists").wait(TableName=table)
        s3.create_bucket(Bucket=cls.bucket,
                        CreateBucketConfiguration={"LocationConstraint": "eu-west-2"})

    @classmethod
    def tearDownClass(cls):
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=cls.bucket):
            objects = [{"Key": item["Key"]} for item in page.get("Contents", [])]
            if objects:
                s3.delete_objects(Bucket=cls.bucket, Delete={"Objects": objects})
        s3.delete_bucket(Bucket=cls.bucket)
        for table in [cls.jobs_table, cls.cases_table]:
            raw_dynamodb.delete_table(TableName=table)

    def setUp(self):
        self.store = JobStore(self.jobs_table, self.cases_table)
        self.calls = []
        self.job = {"job_id": str(uuid4()), "schema_version": 1,
                    "case_id": "CB-1001", "merchant_id": "MERCHANT-001"}
        raw_dynamodb.put_item(TableName=self.cases_table, Item=attributes({
            "case_id": "CB-1001", "merchant_id": "MERCHANT-001", "status": "CREATED",
        }))
        suffix = uuid4().hex[:12]
        self.queue = sqs.create_queue(QueueName=f"worker-test-source-{suffix}")["QueueUrl"]
        self.dlq = sqs.create_queue(QueueName=f"worker-test-dlq-{suffix}")["QueueUrl"]
        arn = sqs.get_queue_attributes(QueueUrl=self.dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        sqs.set_queue_attributes(QueueUrl=self.queue, Attributes={"RedrivePolicy": json.dumps({
            "deadLetterTargetArn": arn, "maxReceiveCount": "3",
        })})
        self.settings = WorkerSettings(visibility_seconds=2, lease_seconds=4,
                                       heartbeat_seconds=0.3, retry_seconds=0)
        self.upload = partial(upload_report, bucket=self.bucket)

    def tearDown(self):
        sqs.delete_queue(QueueUrl=self.queue)
        sqs.delete_queue(QueueUrl=self.dlq)

    def generate(self, case_id):
        self.calls.append(case_id)
        return "Synthetic report from an injected test function, not an LLM."

    def worker(self, **kwargs):
        return InvestigationWorker(self.queue, store=self.store, settings=self.settings,
                                   generate=kwargs.get("generate", self.generate),
                                   upload=kwargs.get("upload", self.upload))

    def send(self, body=None):
        sqs.send_message(QueueUrl=self.queue, MessageBody=body or json.dumps(self.job))

    def run_until(self, worker, result, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            outcome = worker.poll_once(wait_seconds=1)
            if outcome == result:
                return
        self.fail(f"Worker did not return {result}")

    def case(self):
        return raw_dynamodb.get_item(TableName=self.cases_table,
            Key=attributes({"case_id": "CB-1001"}), ConsistentRead=True)["Item"]


@unittest.skipUnless(os.getenv("RUN_LOCALSTACK_TESTS") == "1", "Requires LocalStack")
class WorkerIntegrationTests(LocalStackResources):
    def test_success_and_duplicate_skip_model(self):
        worker = self.worker()
        self.send()
        self.run_until(worker, "succeeded")
        completed = self.store.get(self.job["job_id"])
        self.assertEqual(completed["job_status"], "SUCCEEDED")
        self.assertEqual(self.case()["report_id"]["S"], self.job["job_id"])
        self.assertEqual(self.case()["status"]["S"], "CREATED")
        self.send()
        self.run_until(worker, "duplicate")
        self.assertEqual(len(self.calls), 1)

    def test_active_job_cannot_be_claimed_twice(self):
        first = self.store.claim(self.job, 30, 3)
        self.assertIsNotNone(first)
        self.assertIsNone(self.store.claim(self.job, 30, 3))
        self.assertEqual(self.store.get(self.job["job_id"])["attempt_count"], 1)

    def test_delete_failure_does_not_repeat_generation(self):
        class DeleteFailure:
            def __getattr__(self, name):
                return getattr(sqs, name)

            def delete_message(self, **kwargs):
                raise OSError("Controlled acknowledgement failure")

        self.send()
        worker = InvestigationWorker(self.queue, store=self.store, settings=self.settings,
            generate=self.generate, upload=self.upload, client=DeleteFailure())
        self.run_until(worker, "error")
        self.assertEqual(self.store.get(self.job["job_id"])["job_status"], "SUCCEEDED")
        time.sleep(2.2)
        self.run_until(self.worker(), "duplicate")
        self.assertEqual(len(self.calls), 1)

    def test_heartbeat_failure_prevents_publication(self):
        class BrokenVisibility:
            def __getattr__(self, name):
                return getattr(sqs, name)

            def change_message_visibility(self, **kwargs):
                raise OSError("Controlled heartbeat failure")

        def slow(case_id):
            time.sleep(1)
            return self.generate(case_id)

        self.send()
        worker = InvestigationWorker(self.queue, store=self.store, settings=self.settings,
            generate=slow, upload=self.upload, client=BrokenVisibility())
        self.run_until(worker, "lease_lost")
        self.assertNotIn("report_id", self.case())
        self.assertNotIn("draft_text", self.store.get(self.job["job_id"]))

    def test_process_death_after_checkpoint_recovers_without_model(self):
        self.send()
        child_code = '''
import json, os, sys
from app.worker import InvestigationWorker, WorkerSettings
from app.services.job_store import JobStore
def crash(*args, **kwargs):
    os._exit(23)
worker = InvestigationWorker(sys.argv[1],
    store=JobStore(sys.argv[2], sys.argv[3]),
    settings=WorkerSettings(visibility_seconds=2, lease_seconds=4,
        heartbeat_seconds=0.3, retry_seconds=0),
    generate=lambda case_id: "Checkpoint saved before real process exit.",
    upload=crash)
worker.poll_once(1)
'''
        child = subprocess.run([sys.executable, "-c", child_code,
            self.queue, self.jobs_table, self.cases_table],
            capture_output=True, text=True, timeout=20)
        self.assertEqual(child.returncode, 23, child.stderr)
        abandoned = self.store.get(self.job["job_id"])
        self.assertEqual(abandoned["job_status"], "RUNNING")
        self.assertIn("draft_text", abandoned)
        time.sleep(max(0, float(abandoned["lease_until"]) - time.time()) + 0.2)
        self.run_until(self.worker(), "succeeded")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.store.get(self.job["job_id"])["attempt_count"], 2)

    def test_failures_are_bounded_and_reach_dlq(self):
        def fail(case_id):
            self.calls.append(case_id)
            raise RuntimeError("Controlled failure before any model request")
        worker = self.worker(generate=fail)
        self.send()
        for _ in range(3):
            self.run_until(worker, "failed")
        self.assertEqual(self.store.get(self.job["job_id"])["job_status"], "FAILED")
        deadline = time.monotonic() + 15
        dead = []
        while not dead and time.monotonic() < deadline:
            worker.poll_once(wait_seconds=1)  # Trigger source redrive.
            dead = sqs.receive_message(QueueUrl=self.dlq, WaitTimeSeconds=1).get("Messages", [])
        self.assertTrue(dead, "Failed message did not reach DLQ")
        self.assertEqual(json.loads(dead[0]["Body"])["job_id"], self.job["job_id"])
        self.assertEqual(len(self.calls), 3)
        self.assertNotIn("report_id", self.case())

    def test_storage_retry_reuses_generation_checkpoint(self):
        uploads = []
        def flaky(*args, **kwargs):
            uploads.append(True)
            if len(uploads) == 1:
                raise OSError("Controlled storage failure")
            return self.upload(*args, **kwargs)
        worker = self.worker(upload=flaky)
        self.send()
        self.run_until(worker, "failed")
        self.run_until(worker, "succeeded")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(uploads), 2)

    def test_heartbeat_hides_long_running_work(self):
        entered = threading.Event()
        def slow(case_id):
            entered.set()
            time.sleep(5)
            return self.generate(case_id)
        self.send()
        result = []
        thread = threading.Thread(target=lambda: result.append(self.worker(generate=slow).poll_once(1)))
        thread.start()
        try:
            self.assertTrue(entered.wait(5))
            time.sleep(3)  # Beyond the original two-second visibility timeout.
            duplicate = sqs.receive_message(QueueUrl=self.queue, WaitTimeSeconds=0).get("Messages", [])
            self.assertEqual(duplicate, [])
            self.assertGreater(self.store.get(self.job["job_id"])["lease_until"], int(time.time()))
        finally:
            thread.join(timeout=15)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, ["succeeded"])

    def test_crash_recovery_reuses_draft_and_fences_old_owner(self):
        self.send()
        sqs.receive_message(QueueUrl=self.queue, VisibilityTimeout=1, WaitTimeSeconds=1)
        token, _ = self.store.claim(self.job, lease_seconds=1, max_attempts=3)
        self.store.checkpoint(self.job["job_id"], token, "Draft saved before simulated crash.")
        time.sleep(1.2)  # No heartbeat: abandoned attempt expires.
        worker = self.worker()
        self.run_until(worker, "succeeded")
        self.assertEqual(self.calls, [])
        saved = self.store.get(self.job["job_id"])
        self.assertEqual(saved["attempt_count"], 2)
        with self.assertRaises(LeaseLost):
            self.store.checkpoint(self.job["job_id"], token, "Stale worker's draft")
        with self.assertRaises(ClientError):
            self.store.complete(self.job, token, saved["report"])
        self.assertEqual(self.store.get(self.job["job_id"])["report"], saved["report"])

    def test_case_and_job_completion_are_atomic(self):
        token, _ = self.store.claim(self.job, 30, 3)
        self.store.checkpoint(self.job["job_id"], token, "A synthetic draft")
        checkpoint = self.store.get(self.job["job_id"])
        report = self.upload("CB-1001", checkpoint["draft_text"], report_id=self.job["job_id"],
                             generated_at=checkpoint["draft_generated_at"])
        raw_dynamodb.delete_item(TableName=self.cases_table,
                                 Key=attributes({"case_id": "CB-1001"}))
        with self.assertRaises(ClientError):
            self.store.complete(self.job, token, report)
        self.assertEqual(self.store.get(self.job["job_id"])["job_status"], "RUNNING")

    def test_expired_final_attempt_cannot_call_model_again(self):
        token, _ = self.store.claim(self.job, 1, 1)
        time.sleep(1.2)
        self.assertIsNone(self.store.claim(self.job, 4, 1))
        self.store.exhaust(self.job["job_id"], 1)
        self.assertEqual(self.store.get(self.job["job_id"])["job_status"], "FAILED")

    def test_malformed_message_reaches_dlq_without_model(self):
        self.send(body="not-json")
        worker = self.worker()
        deadline = time.monotonic() + 15
        dead = []
        while not dead and time.monotonic() < deadline:
            worker.poll_once(1)
            dead = sqs.receive_message(QueueUrl=self.dlq, WaitTimeSeconds=1).get("Messages", [])
        self.assertTrue(dead)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
