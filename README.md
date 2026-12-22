# Banking Risk Investigation Copilot

A Python service that gathers synthetic chargeback evidence and produces cited preliminary reports for human review. Built with **FastAPI, Strands Agents, MCP, Gemini, PostgreSQL, and AWS**.

The project focuses on the engineering around an AI investigation: controlled evidence access, asynchronous processing, recoverable jobs, merchant boundaries, and a reproducible deployment.

> Portfolio and learning project. All case data and policy passages are fictional. No Barclays affiliation, real customer data, or automatic submission to payment networks.

## Demonstrated outcome

A temporary AWS deployment processed synthetic case **CB-1001** through the complete workflow:

1. An authenticated request returned **HTTP 202** and a job ID.
2. SQS delivered the investigation to the background worker.
3. The worker retrieved evidence through scoped MCP tools and drafted a report using Strands and Gemini.
4. The job reached **SUCCEEDED on its first recorded attempt**.
5. The saved Markdown report was retrieved with **HTTP 200**, marked `PENDING_HUMAN_REVIEW`.
6. The learning infrastructure was subsequently torn down. There is no always-on public demo.

The cloud exercise used one ARM64 EC2 host running API, worker, and PostgreSQL containers, with real S3, SQS, and DynamoDB. Access used Systems Manager port forwarding. The larger ECS/RDS architecture is a separate, unexecuted deployment option.

**Known report defect:** the observed draft described `45000` minor GBP units as `45000 GBP`; the correct display is **GBP 450.00**. Structural validation did not catch that numerical wording error. It remains an explicit limitation and a next regression-test target.

## Architecture

```mermaid
flowchart TD
    Analyst[Analyst / API client] --> API[FastAPI: authentication and validation]
    API --> Jobs[(DynamoDB: durable job and outbox)]
    API --> Queue[SQS investigation queue]
    Jobs -. dispatch recovery .-> Queue
    Queue --> Worker[Worker: lease, heartbeat, checkpoint]
    Worker --> MCP[Merchant-scoped MCP child process]
    MCP --> Cases[(DynamoDB cases)]
    MCP --> Postgres[(PostgreSQL evidence)]
    MCP --> Evidence[(S3 delivery documents)]
    MCP --> Policies[Fictional versioned policy passages]
    Worker --> Agent[Strands + Gemini: structured drafting]
    Agent --> Validation[Identity, citation and recommendation checks]
    Validation --> Reports[(S3: Markdown and JSON)]
    Worker --> Jobs
    API --> Reports
    API --> Review[Versioned analyst review and audit]
    Queue -. repeated delivery failures .-> DLQ[SQS dead-letter queue]
```

The expanded implementation collects a bounded evidence packet **deterministically through MCP**, then uses Strands for structured drafting. The model does not execute arbitrary SQL or select a merchant identity. The earlier two-tool agent remains as a smaller learning example.

## Features

- **Asynchronous API:** durable submission, status polling, and saved report retrieval.
- **Recoverable processing:** conditional claims, owner tokens, lease renewal, checkpoints, bounded retries, and a dead-letter queue.
- **Idempotency:** merchant-scoped submission keys and completed-job duplicate detection.
- **Controlled tools:** keyed DynamoDB reads, parameterised read-only PostgreSQL queries, and scoped S3 retrieval.
- **Structured reports:** typed findings, source references, missing evidence, contradictions, and analyst checks.
- **Human review:** reviewer-only decisions, optimistic review versions, feedback, and audit events.
- **Multiple views:** Markdown, structured JSON, and PDF export.
- **Model modes:** Gemini, a Bedrock adapter, and a local deterministic baseline; optional specialist-agent experiments.
- **Deployment tooling:** non-root application image, Terraform, Compose, CI configuration, and optional manual ECR publishing.

These controls do not establish production readiness, correctness of every generated claim, or card-scheme eligibility.

## Stack

| Responsibility | Implementation |
| --- | --- |
| HTTP API | Python 3.12, FastAPI, Pydantic, Uvicorn |
| Agent framework | Strands Agents SDK |
| Demonstrated model provider | Gemini |
| Evidence tool protocol | MCP over stdio inside the worker |
| Queue | Amazon SQS with a dead-letter queue |
| Case, job, and audit records | Amazon DynamoDB |
| Documents and reports | Amazon S3 |
| Relational evidence | PostgreSQL JSONB read model |
| Local AWS development | LocalStack |
| Deployment tested | Docker on EC2, accessed through Systems Manager |
| Infrastructure definition | Terraform |
| Optional deployment design | ECS Fargate, RDS, ALB, ECR, Secrets Manager, Bedrock retrieval |

## Run locally

### Prerequisites

- Python 3.12 and Docker with Docker Compose.
- A LocalStack account/token compatible with the supplied configuration.
- A Gemini API key only for live generation. The baseline path below uses no model requests.

### 1. Prepare Python

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

### 2. Configure local settings

On a **fresh checkout**, create private configuration:

```bash
cp .env.example .env
```

If you already have `.env`, keep it instead of overwriting it. Open it in your editor, set your `LOCALSTACK_AUTH_TOKEN`, and choose:

```dotenv
MODEL_PROVIDER=stub
```

For live drafting, use `MODEL_PROVIDER=gemini`, supply `GEMINI_API_KEY`, and select a model available to your account. The example records the model ID used during development; provider availability and quotas can change.

### 3. Start dependencies and initialise synthetic data

```bash
docker compose up -d --wait
python -m scripts.seed_platform
python -m scripts.migrate_postgres
```

The example settings point migration at the local owner connection and configure a SELECT-only reader. Its PostgreSQL passwords are **local demonstration values**, not credentials for a real environment. `seed_platform` creates local emulator resources; the EC2 deployment has a separate data-only seed.

### 4. Start the API and worker

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
source .venv/bin/activate
MODEL_PROVIDER=stub python -u -m scripts.investigation_worker
```

The explicit override keeps the first run model-free. To use Gemini, omit that override after configuring live settings.

Open **http://127.0.0.1:8000/docs**. Local anonymous mode is limited to `MERCHANT-001`; deployed mode requires a bearer token.

### 5. Submit a case

In another terminal:

```bash
curl -X POST http://127.0.0.1:8000/investigations \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: local-refund-demo-001' \
  -d '{"case_id":"CB-1002"}'
```

Save the returned `job_id`. Use it in Swagger to check status and retrieve the report. **202 means accepted, not completed.** The fully refunded fixture is constrained to `DO_NOT_CONTEST`. Reuse the key for retries of the same logical submission.

Stop local dependencies while preserving their volumes:

```bash
docker compose down
```

## API reference

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/health` | Process liveness, not full dependency readiness |
| POST | `/investigations` | Durable submission; requires `Idempotency-Key` |
| GET | `/investigations/{job_id}/status` | Processing state and report availability |
| GET | `/investigations/{job_id}/report` | Saved Markdown |
| GET | `/investigations/{job_id}/draft` | Structured envelope and current review metadata |
| GET | `/investigations/{job_id}/report.pdf` | PDF export of saved content |
| POST | `/investigations/{job_id}/review` | Versioned decision; reviewer role required |
| POST | `/investigations/{job_id}/feedback` | Rating and comment |
| GET | `/investigations/{job_id}/audit` | Review and feedback history |

Case status, job status, and review status are separate lifecycles. Approving a draft does not submit or automatically contest a chargeback.

## Synthetic scenarios

| Case | Scenario | Required safeguard |
| --- | --- | --- |
| `CB-1001` | Delivered/signature-available flags; signature not inspected | Gather more evidence |
| `CB-1002` | Completed full refund | Do not contest |
| `CB-1003` | Address mismatch and instruction-like customer text | Gather more evidence; treat text as untrusted |
| `CB-2001` | Different merchant and in-transit parcel | Enforce scope; gather more evidence |

Amounts are integer minor units. Policies in `data/policies.json` are fictional teaching material, not current scheme rules or legal guidance.

## Tests and evaluation

Unit checks and the offline baseline:

```bash
python -m unittest discover -v
python -m scripts.evaluate
```

After starting and preparing LocalStack/PostgreSQL, enable integration checks:

```bash
RUN_LOCALSTACK_TESTS=1 RUN_POSTGRES_TESTS=1 \
  python -m unittest discover -v
```

Checks cover queue recovery, ownership fencing, idempotency, tenant boundaries, read-only SQL, citations, and review/audit behaviour. Integration tests are skipped when their environment flags are absent.

The deterministic evaluator writes under `output/evaluation/` and makes **zero model calls**. Passing fixture expectations does not measure LLM factual accuracy. `python -m scripts.evaluate_models --live` is a separate opt-in provider experiment that consumes quota.

Earlier development records report 39 checks across runs; these are historical results, not a claim that GitHub Actions has already passed.

## Deployment paths

| Path | Status and scope |
| --- | --- |
| `infrastructure/learning/` + `compose.learning.yaml` | Deployed on one ARM64 EC2 instance; subsequently destroyed |
| `infrastructure/terraform/` | Larger ECS/RDS/HTTPS design; not deployed in the learning session |
| `compose.yaml` | LocalStack and PostgreSQL dependencies |
| `compose.app.yaml` | Optional local application-container overlay |

The learning server had no inbound SSH/API firewall rules. Systems Manager forwarded Mac port `8001` to the server's loopback API port `8000`. A two-hour shutdown timer provided a backup; teardown removed the deployment rather than leaving a stopped server's disk behind.

**Review before reuse:** supply your own existing VPC and public subnet through Terraform variables, create the reviewed IAM boundary in your account, inspect a fresh plan, and estimate costs before applying. The server helper resolves its account ID through STS and writes it into private configuration; Compose forwards it to the guarded seed script. Never reuse someone else's state or saved plans. The 100-page manuscript describes the historical deployment snapshot before this portability update.

AWS compute, public IPv4 addresses, disks, storage requests, and model usage may incur charges. Budget alerts and shutdown timers are not hard spending caps.

See [the larger deployment reference](docs/AWS_DEPLOYMENT.md) for its separate networking, certificate, migration, and secret-management prerequisites. That document and the implementation-status notes predate the completed EC2 exercise.

## Repository map

```text
app/
  main.py                    API routes and lifecycle
  api/schemas.py             Request and response models
  security.py, context.py    Bearer identity and merchant scope
  local_aws.py               Local/AWS Boto3 connections
  agents/                   Original agent and expanded drafting pipeline
  mcp_server.py              Seven scoped evidence/policy tools
  reporting.py               Typed drafts, safeguards, citations, Markdown
  worker.py                  Polling, ownership, heartbeats, recovery
  services/                  Persistence, retrieval, review, PDF rendering
scripts/                     Setup, migration, seeding, evaluation, learning tools
data/                        Synthetic cases and fictional policies
tests/                       Unit and local integration checks
infrastructure/
  learning/                  Temporary EC2 deployment
  terraform/                 Larger optional deployment
  sql/                       Evidence read-model schema
docs/                        Teaching material and deployment references
.github/workflows/           CI and manual image-publishing definitions
```

## Learning material

- [100-page teaching manuscript](docs/book/manuscript.md): local setup through deployment and cleanup, including failures and corrections.
- [Function explanation notes](docs/book/function_notes.json): authored explanations used by the source companion.
- [Original API lesson](API_LESSON.md) and [worker lesson](WORKER_LESSON.md).
- `architecture.html`: older offline source-map snapshot; it predates the expanded platform and EC2 deployment.

Generated PDF/HTML artifacts live under ignored `output/`; they are not in the default source commit. `scripts/build_learning_book.py` generates them locally and currently uses macOS system fonts.

## Boundaries and next improvements

- Fix and regression-test monetary unit rendering; citation/schema checks do not verify every free-text claim.
- Replace static bearer grants with managed identity and token rotation for a real service.
- Add stronger semantic checks, retention/orphan cleanup, and end-to-end model deadlines.
- Establish authoritative scheme-policy ingestion and eligibility before real dispute use.
- Extend CI to validate the learning Terraform root as well as the original root.
- Redis, a dedicated fraud module, and a dashboard remain future extensions.

Standard SQS delivery and crash recovery do not guarantee exactly-once inference. A crash before the draft checkpoint can repeat a provider request. Application merchant checks and a shared EC2 role are not a fully isolated production tenancy design.

## Publishing and automation

Keep `.env*`, AWS credentials, private keys, Terraform state/plans, generated reports, and container archives out of commits. `.env.example` contains placeholders and local demo settings only. Provider lock files should remain versioned.

The push/pull-request workflow runs checks and builds an image; it does **not** run Terraform apply. The optional LocalStack job needs its token and enable flag. The manual release workflow publishes an ECR image after AWS/OIDC configuration is supplied; it does not provision the deployment.
