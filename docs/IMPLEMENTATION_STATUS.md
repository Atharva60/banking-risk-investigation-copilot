# Implementation and verification - December 21, 2026

Implemented locally:

- FastAPI asynchronous submission, status, Markdown/JSON/PDF retrieval.
- Durable submission/outbox, idempotency, SQS polling, leases, fencing,
  heartbeat renewal, checkpoint recovery, bounded attempts and DLQ handling.
- Four synthetic scenarios across two merchants; PostgreSQL evidence read model.
- Scoped stdio MCP server with six evidence tools plus policy retrieval.
- Strands/Gemini structured drafting; Bedrock model adapter and optional specialist mode.
- Cited fictional local policies and Bedrock Knowledge Base retrieval adapter.
- Draft identity/citation/recommendation validation, chronology schema, PDF export.
- Merchant/role bearer identities; optimistic analyst decisions and atomic audit events.
- Deterministic evaluation and explicit opt-in live model comparison.
- Non-root container, Compose application overlay, CI and manual ECR release workflow.
- Terraform for data stores, RDS, ECS/Fargate, IAM/secrets, HTTPS ALB, logs,
  alarms/budget and optional Bedrock KB/S3 Vectors/policy ingestion.

Verification performed:

- 26 existing API/worker integration tests passed after multi-merchant changes.
- 11 platform/reporting/PostgreSQL checks passed, including real MCP transport,
  tenant isolation, read-only SQL, structured persistence, PDF, review and audit.
- Two model-adapter/specialist-orchestration checks passed without provider calls.
- Four deterministic baseline scenarios passed. These do not measure LLM accuracy.
- A live Gemini check retrieved the refunded case through MCP/PostgreSQL and
  returned a validated DO_NOT_CONTEST draft with five cited findings.
- Terraform provider-schema validation and formatting passed; no plan/apply ran.
- Application container built locally. Dependencies and Python compilation checked.
- Sample PDF rendered and visually inspected.

Not executed or not claimed complete:

- Real AWS provisioning, database migration on RDS, image publication, KB ingestion,
  real Bedrock calls, and GitHub-hosted workflow runs need the user's account/repo.
- Bedrock access restriction cannot be resolved in application code.
- CI and Terraform require the documented credentials, networking and certificate.
- Actual UK/card-scheme eligibility and deadlines need authorized rules and domain review.
- Production OIDC/token rotation, retention/orphan cleanup, total model-call deadlines,
  independent semantic grounding evaluation and payment-network submission are not implemented.
- Redis, a dashboard, and a separate fraud-investigation module are future extensions.
- The HTML diagram remains its original dated snapshot.

This is a runnable synthetic-data reference implementation with deployment code,
not a deployed or certified banking system. Read README.md for the current entry points.
