# Reviewable AWS deployment

No Terraform apply, image push, ingestion, or AWS resource creation has been run.
LocalStack and PostgreSQL tests cannot verify your AWS identity, quota, model access,
subnet routing, service availability, certificate, or billing configuration.

## Infrastructure included

The Terraform root provisions S3, three DynamoDB tables, SQS/DLQ, KMS, ECR,
private RDS PostgreSQL, ECS Fargate API/worker services, an HTTPS load balancer,
Secrets Manager records, CloudWatch logs/alarms, SNS alerts, and a cost budget.
API and worker task permissions are separate. ECS execution permissions load
secrets; application task roles access data. MCP is a scoped stdio child process
inside the worker task, with the reader database credentials and no model key.

Optional `create_knowledge_base=true` adds a policy S3 bucket, S3 Vectors index,
Bedrock Knowledge Base/data source, metadata-bearing fictional documents, and its
service role in BEDROCK_REGION. Existing KBs can instead be referenced by ID.

## Prerequisites to resolve before applying

- Use a development identity/role, never root access keys. Resolve Bedrock access.
- Supply a VPC with at least two private subnets and public ALB subnets. Private
  tasks require NAT or suitable VPC endpoints for ECR, S3, DynamoDB, SQS, Secrets
  Manager, CloudWatch, and Bedrock. This module does not create that networking.
- Supply a validated ACM certificate in the application region and a DNS name.
  Point your DNS record to the ALB; its generated AWS hostname will not match your certificate.
- Select a model and region available to your account. The scoped model IAM policy
  targets a direct foundation-model ID; cross-region inference profiles need their
  corresponding profile and destination-model permissions before use.
- Review costs. Budgets are alerts, not spending caps. ALB, RDS, Fargate, NAT,
  vector storage and model inference can all incur charges.
- Configure encrypted remote Terraform state with locking before a shared/deployed
  environment. Local state can contain generated database/API secrets and is ignored by Git.

## Review and stage deployment

Create a private `.tfvars` file with name, region, VPC/subnet IDs, certificate_arn,
image_tag, notification_email, and optional Bedrock/KB/GitHub settings. Do not commit it.

```bash
terraform -chdir=infrastructure/terraform init
terraform -chdir=infrastructure/terraform fmt -check
terraform -chdir=infrastructure/terraform validate
terraform -chdir=infrastructure/terraform plan -var-file=your-private.tfvars -out=review.tfplan
```

Review the plan before applying. Bootstrap ECR and data resources first (a targeted
bootstrap is acceptable for this initial portfolio deployment), publish the exact
immutable image tag, migrate/seed the data, then apply the full reviewed service plan.
Do not expect ECS to become healthy if its ECR tag or database role does not exist.
No automatic deployment is triggered by pushing code.

## Database and synthetic data bootstrap

Terraform outputs the RDS host, owner-secret ARN and reader-secret ARN. From an
authorized private-network migration environment, retrieve credentials without
printing them into logs. Configure DATABASE_ADMIN_URL, PG_READER_PASSWORD matching
the generated reader secret, then run `python -m scripts.migrate_postgres` once.
The runtime role only needs SELECT; the owner credentials are not injected into tasks.

Configure ENVIRONMENT=aws, CASE_TABLE, JOB_TABLE, AUDIT_TABLE, REPORT_BUCKET, QUEUE_NAME,
DLQ_NAME, and AWS_REGION from Terraform outputs before running `scripts.seed_platform`
under a separate bootstrap role. The runtime roles intentionally lack resource-creation
permissions. Seeding is additive and must be explicitly approved for the target environment.

## Bedrock Knowledge Base ingestion

After the optional KB resources/documents exist, explicitly run:

```bash
python -m scripts.ingest_policies --knowledge-base-id YOUR_ID --data-source-id YOUR_ID
```

Check ingestion status in Bedrock before using POLICY_BACKEND=bedrock. Verify that
retrieval returns policy_id/version metadata. Generated local policies remain fictional;
real scheme rules require authorized documents, versioning, and domain review.

## GitHub Actions

CI compiles/tests code, builds the container, and validates Terraform. Configure
LOCALSTACK_AUTH_TOKEN as a repository secret and LOCALSTACK_CI_ENABLED=true to enable
the integration job; default CI still runs offline quality checks.

For the manual release workflow, configure an `aws-release` GitHub environment with
required reviewers. Supply AWS_REGION, ECR_REPOSITORY and AWS_RELEASE_ROLE_ARN as
environment variables. Optional Terraform github_repository and github_oidc_provider_arn
create a release role restricted to that repository/environment and ECR publishing.
Use the existing account GitHub OIDC provider. No long-term AWS keys are required.
The workflow only publishes the image; Terraform deployment remains a reviewed action.

## Monitoring and operation

CloudWatch log groups retain API/worker logs for 14 days. Alarms cover DLQ depth,
queue age, service CPU and ALB target 5xx counts. Confirm the SNS email subscription.
Generation events log provider, case ID and duration, never evidence or credentials.
Structured report JSON includes provider usage summaries for per-investigation analysis;
do not infer currency costs without the current model/region price schedule.

Production gaps to assess before real banking data: OIDC/short-lived identity and token
rotation, explicit end-to-end model deadlines, UK/scheme eligibility validation, data
retention and deletion, tenant-specific database enforcement, independent review of
generated claims, operational on-call processes and S3 orphan cleanup. This is a
portfolio reference implementation, not a certified payments product.

## Teardown

Stop ECS services and review data retention first. RDS deletion protection must be
deliberately disabled and a final snapshot retained before destroy. Versioned S3
objects, retained database snapshots and scheduled Secrets Manager/KMS deletion
need separate lifecycle decisions. Review `terraform plan -destroy` rather than
running an unattended destroy. None of these cleanup actions have been executed.
