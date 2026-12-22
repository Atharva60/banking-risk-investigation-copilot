# Banking Risk & Dispute Resolution Platform

## Project context

This brief captures the project proposed in the supplied ChatGPT discussion.
The project is a portfolio application aimed at demonstrating skills relevant to
AI engineering roles at Barclays. It does not describe Barclays' internal systems
and is not affiliated with or endorsed by Barclays.

Primary use case: prepare evidence-backed chargeback representment drafts for
human review. Secondary use case: investigate potentially fraudulent transactions.

Use synthetic banking records and fictional policies. Build and test locally
before provisioning paid AWS infrastructure.

## Chargeback workflow

1. An analyst submits a dispute case through a FastAPI endpoint.
2. The API records the case and queues an asynchronous job.
3. A Strands supervisor coordinates evidence collection, policy retrieval,
   analysis, and draft generation.
4. A custom MCP server retrieves authorized evidence from multiple data sources.
5. The service stores a structured report and a draft representment document.
6. An analyst reviews the evidence, missing information, contradictions, and
   proposed response before deciding what action to take.

The system does not automatically submit disputes to payment networks. It must
support insufficient evidence and recommendations against representment.

## Proposed technology stack

| Layer | Technology |
| --- | --- |
| API | Python, FastAPI, Pydantic |
| Agent orchestration | Strands Agents SDK |
| Models | Amazon Bedrock; model selected during implementation |
| Evidence tools | Custom Python MCP server using FastMCP |
| Transactions, orders, refunds | PostgreSQL; Amazon RDS when deployed |
| Cases, device and authentication records | Amazon DynamoDB |
| Evidence files and reports | Amazon S3 |
| Policy retrieval | Amazon Bedrock Knowledge Bases |
| Asynchronous work | Amazon SQS, separate fraud and chargeback queues, DLQs |
| Containers and deployment | Docker, Amazon ECR, Amazon ECS Fargate |
| Monitoring and security | CloudWatch, IAM, KMS |
| Infrastructure | Terraform |
| CI/CD | GitHub Actions |
| Optional analyst dashboard | Streamlit |

## Agent responsibilities

- Supervisor: coordinate the case workflow and consolidate findings.
- Fraud analysis: examine transaction and customer behaviour with Python tools.
- Evidence collection: retrieve case-relevant records through MCP.
- Policy and compliance: retrieve applicable policy passages with citations.
- Representment and reporting: draft a grounded response with evidence references,
  chronology, gaps, contradictions, and suggested next steps.

## Controlled MCP tools

| Tool | Planned source |
| --- | --- |
| `get_transaction_details` | PostgreSQL |
| `get_customer_history` | PostgreSQL |
| `get_order_details` | PostgreSQL |
| `get_refund_status` | PostgreSQL |
| `get_device_intelligence` | DynamoDB |
| `get_authentication_details` | DynamoDB |
| `get_chargeback_history` | DynamoDB |
| `get_delivery_proof` | S3 |
| `get_customer_communication` | S3 |
| `get_dispute_rules` | Bedrock Knowledge Base |

Tools expose read-only, parameterized operations scoped to the authorized case
and merchant. Agents receive no unrestricted SQL access. Evidence and policy
content must be treated as untrusted input, not agent instructions.

## API surface proposed in the discussion

- `POST /investigations` — submit an investigation.
- `GET /investigations/{id}/status` — retrieve job status.
- `GET /investigations/{id}/report` — retrieve the report.
- `POST /investigations/{id}/feedback` — record analyst feedback.
- `GET /health` — service health.

Chargeback-specific routes and request schemas remain to be designed.

## Engineering requirements

- Handle at-least-once delivery using idempotent processing and safe state changes.
- Implement bounded retries, visibility management, and dead-letter handling.
- Account for failures between database writes and queue publication.
- Keep audit records of evidence retrieval, agent outputs, and analyst decisions.
- Ground material claims in evidence references and versioned policy citations.
- Record missing and contradictory evidence explicitly.
- Minimize personal data; use synthetic identities and tokenized card references.
- Scope access by case and merchant, and protect stored data and credentials.
- Measure report quality, processing time, evidence completeness, and model cost.
- Track recovery and win-rate metrics only when actual case outcomes are supplied;
  synthetic outcomes must be labelled as simulated.

## UK scope to validate

The source discussion requests a UK-oriented workflow. Before implementing
eligibility or deadline logic, verify current authoritative sources for the
relevant scheme, reason code, and dispute stage. Do not hardcode a universal
representment deadline. Keep Section 75 assessment separate from the chargeback
workflow. Fictional demonstration policies must be clearly labelled and must not
be presented as authoritative scheme or legal guidance.

## Delivery plan

1. **Local foundation:** Python project setup, configuration, synthetic data,
   representative dispute cases, and a documented local run path.
2. **API and case lifecycle:** validation, case storage, status/report retrieval,
   and analyst feedback.
3. **Evidence access:** local PostgreSQL and controlled MCP tools, followed by
   DynamoDB and S3 integration.
4. **Asynchronous processing:** queue producer and worker, duplicate handling,
   retries, failure recovery, and DLQs.
5. **Agent workflow:** Strands orchestration, Bedrock integration, deterministic
   calculations, and structured report generation.
6. **Policy retrieval and documents:** cited policy retrieval and representment
   draft generation, including PDF output.
7. **AWS deployment:** containers, Terraform, scoped IAM, ECS, and monitoring.
8. **Evaluation and portfolio presentation:** meaningful failure-path tests,
   grounding checks, CI/CD, architecture documentation, and a reproducible demo.

The discussion estimated 4–6 weeks at approximately 12 hours per week. Treat this
as an initial estimate to revisit after defining the local MVP.

## Current status

As of December 21, 2026, the synthetic chargeback workflow runs locally with
Strands/Gemini, evidence tools, LocalStack S3/DynamoDB/SQS, report persistence,
worker leases/heartbeats, draft checkpoint recovery, bounded retries, and a DLQ.

FastAPI now supports asynchronous submission, status polling, and job-specific
report retrieval. Submissions use idempotency keys and a durable pending-dispatch
record for recovery across database/queue failures. The API and worker have 26
passing model-free LocalStack integration tests. See `API_LESSON.md` and
`WORKER_LESSON.md` for the implementation walkthroughs.

The platform expansion adds scoped MCP evidence retrieval over PostgreSQL,
DynamoDB and S3; versioned fictional policies and a Bedrock KB adapter; typed
cited drafts; PDF export; merchant-scoped bearer identities; and optimistic,
audited analyst review/feedback. Optional specialist-agent mode is implemented.
The primary model remains Gemini; a live MCP/PostgreSQL/Gemini check passed on
the refunded synthetic case. Model-free baseline evaluation covers four cases.

Docker/Compose, GitHub CI/manual image publication, and provider-validated
Terraform for ECS/RDS/data stores/IAM/monitoring plus an optional Bedrock KB and
S3 Vectors are implemented. They have not been applied to a real AWS account.
Bedrock access remains blocked pending AWS review. Deployment needs the user's
VPC/subnets, certificate, AWS permissions, image release and database bootstrap.
The HTML architecture diagram remains a dated historical snapshot. See README.md
and docs/AWS_DEPLOYMENT.md for current behaviour and remaining production gaps.
