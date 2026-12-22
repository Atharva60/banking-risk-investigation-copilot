# FastAPI: submit a case and retrieve a report

The API is a local, single-merchant synthetic-data application. It has no
production authentication and should remain bound to `127.0.0.1`.

## What changed

`app/main.py` exposes HTTP routes. `app/api/schemas.py` defines the public request
and response models. `app/services/investigation_service.py` owns submission,
dispatch recovery, and job-specific report retrieval. No endpoint runs Strands
directly. The existing worker remains responsible for model calls.

| Route | Behaviour |
| --- | --- |
| `GET /health` | Process liveness only; not a dependency readiness check |
| `POST /investigations` | Persist a job and attempt queue dispatch; return 202 |
| `GET /investigations/{job_id}/status` | Read a redacted processing summary |
| `GET /investigations/{job_id}/report` | Return the job's Markdown draft after success |
| `GET /docs` | Interactive OpenAPI documentation |

## Start the application

From the project root, activate the virtual environment and start LocalStack:

```bash
source .venv/bin/activate
docker compose up -d --wait
python -m scripts.setup_worker
```

Start the API in one terminal:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a separate terminal, activate the same environment and start the worker:

```bash
source .venv/bin/activate
python -u -m scripts.investigation_worker
```

Restart an older running worker so it understands the new `QUEUED` job records.
Do not run the earlier `receive_demo_job` script alongside it.

## Submit through the docs

Open `http://127.0.0.1:8000/docs`. Expand `POST /investigations`, select
**Try it out**, enter an `Idempotency-Key` such as `lesson-api-001`, and use:

```json
{"case_id": "CB-1001"}
```

Execute it. The 202 response contains the `job_id`, `status_url`, and `report_url`.
Use that ID in the GET status operation. After `SUCCEEDED`, the report operation
returns the stored Markdown with `X-Report-Status: PENDING_HUMAN_REVIEW`.

The API's report operation reads the report associated with this exact job. It
does not follow the case's latest-report pointer, which could reference a later job.

A queued new investigation invokes Gemini only when a model-enabled worker
consumes it. Submission, polling status, and reading a report do not call Gemini.

## Idempotency

An idempotency key is required (8–128 letters, digits, dots, underscores, colons,
or hyphens). Reuse it when retrying one logical submission. The same merchant and
key map to the same deterministic job UUID. A conditional DynamoDB put admits one
record; repeated requests return that job with `reused: true`. A different key
creates a new investigation. A fingerprint guards conflicting request reuse.

Keys currently have no expiration. They are not credentials, access tokens, or
authorization. The single merchant is a fixed demo scope, not an authenticated user.

## Why durable dispatch exists

The first DynamoDB write stores the job, `job_status=QUEUED`, `attempt_count=0`,
and `dispatch_pending=true` together. This pending flag is a small outbox: durable
intent to send a queue message.

1. If the database write fails, submission returns 503 and sends no message.
2. If SQS is unavailable, submission can still return 202 because the request is
   durable. Its response has `dispatch_pending=true`.
3. The API's lifespan starts a dispatcher thread that scans pending records every
   five seconds. Restarting the API resumes discovery of pending requests.
4. After SQS accepts a message, only dispatch metadata is updated. It never resets
   job processing status, even if a fast worker already completed it.
5. A crash after sending but before clearing the pending flag can resend the same
   job ID. Worker ownership/deduplication handles these duplicate messages.

`QUEUED` means accepted for asynchronous processing. Check `dispatch_pending` to
distinguish waiting for publication from confirmed SQS dispatch.

Pending dispatch also works without the API using:

```bash
python -m scripts.dispatch_jobs --once
```

Without `--once`, the script continuously runs dispatch recovery. Recovery needs
the API or dispatcher process to be running; the worker does not scan the outbox.
The older submission CLI now uses this same durable submission service.

## HTTP failures

- 422: malformed case ID, UUID, body, or missing/invalid idempotency header.
- 404: case or job is outside the seeded demo scope or does not exist.
- 409: report not ready, or conflicting idempotency-key reuse.
- 503: backend failure before acceptance or while retrieving data.

Status responses exclude raw drafts, ownership tokens, and request fingerprints.
`SUCCEEDED` means generation and storage succeeded, not that a dispute was resolved.

## Verification and current limits

Install testing dependencies using `python -m pip install -r requirements-dev.txt`.
Run the model-free integration suites with LocalStack running:

```bash
RUN_LOCALSTACK_TESTS=1 python -m unittest tests.test_api_localstack tests.test_worker_localstack -v
```

The API tests cover concurrent idempotent submissions, queue outages and restart
recovery, the send/acknowledgement gap, a fast worker finishing before dispatch is
marked, report readiness, job-specific retrieval, schema validation, database
failures, and paginated pending-dispatch discovery. Temporary test resources are
isolated from the main queues, case table, and reports. No model is invoked.

The local outbox uses a paginated table scan, up to 100 pending jobs per pass.
An indexed outbox or DynamoDB Streams would be appropriate at larger scale.
There is no submission rate limiting, production authentication, outbox expiry,
or production deployment yet. Existing worker crash-recovery limitations remain
documented in `WORKER_LESSON.md`.

The HTML architecture guide is a dated snapshot from December 20; its diagram
predates this API milestone.

Verification on December 21, 2026: all 26 API and worker integration tests passed.
The live server returned HTTP 200 for `/health`, `/openapi.json`, and `/docs`.
Python compilation and dependency consistency checks passed. Verification made
no Gemini requests and used temporary LocalStack resources for investigations.
