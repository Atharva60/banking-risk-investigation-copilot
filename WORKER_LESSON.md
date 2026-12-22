# Reliable local investigation worker

The worker now uses a durable ownership lease in DynamoDB as well as SQS's
visibility timeout. These protect different things: SQS hides a message;
DynamoDB determines which attempt may publish a result.

## Processing flow

1. Validate the demo case, merchant, schema version, and job UUID.
2. Skip and acknowledge jobs already recorded as `SUCCEEDED`.
3. Atomically claim a new/retryable job, or reclaim an expired `RUNNING` job.
4. Every 15 seconds, renew its 90-second lease and 60-second SQS visibility.
5. Generate a draft using Strands, or reuse the stored draft checkpoint.
6. Save the draft checkpoint before attempting S3 storage.
7. Upload the same checkpointed document to a deterministic S3 key based on job ID.
8. In one DynamoDB transaction, mark the job `SUCCEEDED` and publish the case's
   report pointer. An ownership token and unexpired lease fence this transaction.
9. Acknowledge the message using its current receipt handle.

The draft remains `PENDING_HUMAN_REVIEW`; the dispute is not resolved.

## Failures and recovery

Ordinary failures become `RETRYABLE`, with 5- then 10-second delays. The third
failed processing attempt becomes `FAILED`. SQS redrive separately limits message
deliveries to three and sends exhausted messages to `chargeback-investigations-dlq`.
Application attempts and SQS receive counts are different counters; duplicate or
busy deliveries can exhaust SQS's limit before three application attempts occur.

An abrupt process exit leaves `RUNNING`. After its lease and queue visibility
expire, a replacement attempt can claim it. If a draft was checkpointed, recovery
skips the model call. Old ownership tokens cannot checkpoint, retry, or publish.
If heartbeat renewal fails, the attempt stops publishing and waits for recovery.

S3 storage and DynamoDB cannot participate in one transaction. We upload first;
then publish the pointer and job completion atomically within DynamoDB. A failed
publication can leave an unreferenced S3 object. Recovery writes identical bytes
from the immutable checkpoint to the same key. There is no S3 cleanup policy yet.

This is not exactly-once inference: a crash after a model response but before its
checkpoint can require another model request. An expired worker might finish a
request already in flight, but its token prevents publishing stale results.

Legacy incomplete jobs without lease/attempt metadata are deliberately not reclaimed
automatically. Inspect them manually. Completed legacy jobs can still be replayed
and skipped. Messages in the DLQ need review; DLQ routing does not automatically
set a DynamoDB `DEAD_LETTERED` state. Do not redrive `FAILED` jobs without deciding
how their attempt budget should be reset.

Lease timestamps assume reasonably synchronized worker clocks. Heartbeats do not
extend SQS's absolute 12-hour visibility limit. Long-lived or stuck model calls
still need explicit end-to-end deadlines; these are not implemented in this lesson.
The standalone `python -m app.agents.dispute_agent` path remains available for
learning, but bypasses queued-job ownership and should not be used concurrently
with queued processing of the same case. The case points to the most recently
published report, not necessarily the most recently submitted job.

## Files to read

- `app/worker.py`: polling, heartbeat, checkpoint recovery, acknowledgement order.
- `app/services/job_store.py`: conditional claims and transactional completion.
- `app/services/report_store.py`: document upload separate from case publication.
- `app/agents/dispute_agent.py`: generation separated from standalone persistence.
- `tests/test_worker_localstack.py`: controlled failures with no model calls.

## Run

Restart an already-running worker to load the new code. From an activated virtual
environment in the project root:

```bash
python -m scripts.setup_worker
python -u -m scripts.investigation_worker
```

The normal worker invokes Gemini for a new job. Do not run `receive_demo_job`
alongside it: that earlier exercise consumes jobs without investigating them.

## Model-free verification

```bash
RUN_LOCALSTACK_TESTS=1 python -m unittest tests.test_worker_localstack -v
```

The suite creates uniquely named temporary job/case tables, SQS queues, and an S3
bucket, then removes them. It does not use the seeded case table or main queues,
load the Gemini key, or invoke a model. It checks real LocalStack redrive,
visibility renewal, competing claims, failure bounds, real child-process death,
checkpoint reuse, stale ownership, atomic completion, and failed acknowledgements.

Verification on December 20, 2026: all 12 LocalStack integration tests passed.
The project modules also passed Python compilation checks. No model requests were
made during these checks. The main LocalStack queue configuration was updated using
`scripts.setup_worker`; existing case/report data was not changed by the tests.
