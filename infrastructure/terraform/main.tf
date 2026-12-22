data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}
resource "random_id" "suffix" { byte_length = 4 }
resource "random_password" "reader" {
  length  = 32
  special = false
}
resource "random_password" "api" {
  length  = 48
  special = false
}
locals {
  prefix = "${var.name}-${random_id.suffix.hex}"
  tables = { cases = "case_id", jobs = "job_id", audit = "job_id" }
}
resource "aws_kms_key" "app" {
  description             = "Banking risk synthetic data encryption"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}
resource "aws_s3_bucket" "reports" {
  bucket        = "${local.prefix}-evidence"
  force_destroy = var.learning_mode
}
resource "aws_s3_bucket_public_access_block" "reports" {
  bucket                  = aws_s3_bucket.reports.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "reports" {
  bucket = aws_s3_bucket.reports.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "reports" {
  bucket = aws_s3_bucket.reports.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.app.arn
    }
    bucket_key_enabled = true
  }
}
resource "aws_s3_bucket_policy" "tls" {
  bucket = aws_s3_bucket.reports.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Deny", Principal = "*", Action = "s3:*",
    Resource  = [aws_s3_bucket.reports.arn, "${aws_s3_bucket.reports.arn}/*"],
    Condition = { Bool = { "aws:SecureTransport" = "false" } }
  }] })
}
resource "aws_dynamodb_table" "app" {
  for_each     = local.tables
  name         = "${local.prefix}-${each.key}"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = each.value
  range_key    = each.key == "audit" ? "event_id" : null
  attribute {
    name = each.value
    type = "S"
  }
  dynamic "attribute" {
    for_each = each.key == "audit" ? [1] : []
    content {
      name = "event_id"
      type = "S"
    }
  }
  point_in_time_recovery { enabled = true }
  server_side_encryption {
    enabled     = true
    kms_key_arn = aws_kms_key.app.arn
  }
}
resource "aws_sqs_queue" "dlq" {
  name                      = "${local.prefix}-dlq"
  message_retention_seconds = 1209600
  kms_master_key_id         = aws_kms_key.app.arn
}
resource "aws_sqs_queue" "jobs" {
  name                       = "${local.prefix}-jobs"
  visibility_timeout_seconds = 60
  receive_wait_time_seconds  = 10
  kms_master_key_id          = aws_kms_key.app.arn
  redrive_policy             = jsonencode({ deadLetterTargetArn = aws_sqs_queue.dlq.arn, maxReceiveCount = 3 })
}
resource "aws_sqs_queue_redrive_allow_policy" "dlq" {
  queue_url            = aws_sqs_queue.dlq.id
  redrive_allow_policy = jsonencode({ redrivePermission = "byQueue", sourceQueueArns = [aws_sqs_queue.jobs.arn] })
}
resource "aws_ecr_repository" "app" {
  force_delete         = var.learning_mode
  name                 = var.name
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = aws_kms_key.app.arn
  }
}
resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({ rules = [{ rulePriority = 1, description = "Keep latest 10 images",
    selection = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 },
  action = { type = "expire" } }] })
}
resource "aws_security_group" "alb" {
  name_prefix = "${var.name}-alb-"
  vpc_id      = var.vpc_id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "tasks" {
  name_prefix = "${var.name}-tasks-"
  vpc_id      = var.vpc_id
  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "db" {
  name_prefix = "${var.name}-db-"
  vpc_id      = var.vpc_id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.tasks.id]
  }
}
resource "aws_db_subnet_group" "db" { subnet_ids = var.private_subnet_ids }
resource "aws_db_instance" "db" {
  identifier                      = local.prefix
  engine                          = "postgres"
  engine_version                  = "16"
  instance_class                  = "db.t4g.micro"
  allocated_storage               = 20
  storage_type                    = "gp3"
  storage_encrypted               = true
  kms_key_id                      = aws_kms_key.app.arn
  db_name                         = "risk"
  username                        = "risk_admin"
  manage_master_user_password     = true
  master_user_secret_kms_key_id   = aws_kms_key.app.arn
  db_subnet_group_name            = aws_db_subnet_group.db.name
  vpc_security_group_ids          = [aws_security_group.db.id]
  publicly_accessible             = false
  backup_retention_period         = 7
  deletion_protection             = !var.learning_mode
  skip_final_snapshot             = var.learning_mode
  final_snapshot_identifier       = var.learning_mode ? null : "${local.prefix}-final"
  enabled_cloudwatch_logs_exports = ["postgresql"]
}
resource "aws_secretsmanager_secret" "reader" {
  name_prefix = "${var.name}-reader-"
  kms_key_id  = aws_kms_key.app.arn
}
resource "aws_secretsmanager_secret_version" "reader" {
  secret_id     = aws_secretsmanager_secret.reader.id
  secret_string = jsonencode({ password = random_password.reader.result })
}
resource "aws_secretsmanager_secret" "api" {
  name_prefix = "${var.name}-api-"
  kms_key_id  = aws_kms_key.app.arn
}
resource "aws_secretsmanager_secret_version" "api" {
  secret_id = aws_secretsmanager_secret.api.id
  secret_string = jsonencode({ API_TOKENS_JSON = jsonencode({
    (random_password.api.result) = { merchant_id = "MERCHANT-001", actor_id = "portfolio-reviewer", role = "reviewer" }
  }) })
}
resource "aws_cloudwatch_log_group" "app" {
  for_each          = toset(["api", "worker"])
  name              = "/ecs/${var.name}/${each.key}"
  retention_in_days = 14
}
data "aws_iam_policy_document" "ecs_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}
resource "aws_iam_role" "execution" {
  name_prefix        = "${var.name}-execution-"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}
resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}
resource "aws_iam_role_policy" "execution_secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = [aws_secretsmanager_secret.api.arn, aws_secretsmanager_secret.reader.arn] },
    { Effect = "Allow", Action = ["kms:Decrypt"], Resource = aws_kms_key.app.arn }
  ] })
}
resource "aws_iam_role" "task" {
  for_each           = toset(["api", "worker"])
  name_prefix        = "${var.name}-${each.key}-"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}
resource "aws_iam_role_policy" "task" {
  for_each = aws_iam_role.task
  role     = each.value.id
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query", "dynamodb:Scan"], Resource = [for t in aws_dynamodb_table.app : t.arn] },
    { Effect = "Allow", Action = each.key == "api" ? ["sqs:SendMessage", "sqs:GetQueueUrl"] : ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:ChangeMessageVisibility", "sqs:GetQueueUrl"], Resource = aws_sqs_queue.jobs.arn },
    { Effect = "Allow", Action = each.key == "api" ? ["s3:GetObject"] : ["s3:GetObject", "s3:PutObject"], Resource = "${aws_s3_bucket.reports.arn}/*" },
    { Effect = "Allow", Action = ["kms:Decrypt", "kms:GenerateDataKey"], Resource = aws_kms_key.app.arn }
    ], each.key == "worker" ? [
    { Effect = "Allow", Action = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"], Resource = "arn:${data.aws_partition.current.partition}:bedrock:${var.bedrock_region}::foundation-model/${var.bedrock_model_id}" }
    ] : [], each.key == "worker" && local.effective_kb_id != "" ? [
    { Effect = "Allow", Action = ["bedrock:Retrieve"], Resource = "arn:${data.aws_partition.current.partition}:bedrock:${var.bedrock_region}:${data.aws_caller_identity.current.account_id}:knowledge-base/${local.effective_kb_id}" }
  ] : []) })
}
resource "aws_ecs_cluster" "app" {
  name = var.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}
resource "aws_ecs_task_definition" "app" {
  for_each                 = toset(["api", "worker"])
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task[each.key].arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }
  container_definitions = jsonencode([{
    name         = each.key, image = "${aws_ecr_repository.app.repository_url}:${var.image_tag}", essential = true,
    command      = each.key == "api" ? ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"] : ["python", "-u", "-m", "scripts.investigation_worker"],
    portMappings = each.key == "api" ? [{ containerPort = 8000, protocol = "tcp" }] : [],
    environment = [for k, v in {
      ENVIRONMENT    = "aws", AWS_REGION = var.region, ALLOW_ANONYMOUS_DEMO = "false",
      CASE_TABLE     = aws_dynamodb_table.app["cases"].name, JOB_TABLE = aws_dynamodb_table.app["jobs"].name,
      AUDIT_TABLE    = aws_dynamodb_table.app["audit"].name, REPORT_BUCKET = aws_s3_bucket.reports.id,
      QUEUE_URL      = aws_sqs_queue.jobs.url, EVIDENCE_BACKEND = "postgres", EVIDENCE_TRANSPORT = "mcp",
      MODEL_PROVIDER = "bedrock", BEDROCK_MODEL_ID = var.bedrock_model_id, BEDROCK_REGION = var.bedrock_region,
      POLICY_BACKEND = local.effective_kb_id == "" ? "local" : "bedrock", KNOWLEDGE_BASE_ID = local.effective_kb_id,
      DB_HOST        = aws_db_instance.db.address, DB_NAME = "risk", DB_USER = "risk_reader", DB_SSLMODE = "verify-full", DB_SSLROOTCERT = "/app/certs/rds.pem"
    } : { name = k, value = v }],
    secrets = each.key == "api" ? [{ name = "API_TOKENS_JSON", valueFrom = "${aws_secretsmanager_secret.api.arn}:API_TOKENS_JSON::" }] : [{ name = "DB_PASSWORD", valueFrom = "${aws_secretsmanager_secret.reader.arn}:password::" }],
    logConfiguration = { logDriver = "awslogs", options = { awslogs-group = aws_cloudwatch_log_group.app[each.key].name,
    awslogs-region = var.region, awslogs-stream-prefix = each.key } }
  }])
}
resource "aws_lb" "app" {
  name_prefix        = "risk-"
  load_balancer_type = "application"
  subnets            = var.public_subnet_ids
  security_groups    = [aws_security_group.alb.id]
}
resource "aws_lb_target_group" "api" {
  name_prefix = "risk-"
  port        = 8000
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id
  health_check { path = "/health" }
}
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.app.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate_arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}
resource "aws_ecs_service" "app" {
  for_each        = toset(["api", "worker"])
  name            = each.key
  cluster         = aws_ecs_cluster.app.id
  task_definition = aws_ecs_task_definition.app[each.key].arn
  desired_count   = 1
  launch_type     = "FARGATE"
  network_configuration {
    subnets = var.learning_mode ? var.public_subnet_ids : var.private_subnet_ids

    security_groups  = [aws_security_group.tasks.id]
    assign_public_ip = var.learning_mode
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  dynamic "load_balancer" {
    for_each = each.key == "api" ? [1] : []
    content {
      target_group_arn = aws_lb_target_group.api.arn
      container_name   = "api"
      container_port   = 8000
    }
  }
  depends_on = [aws_lb_listener.https, aws_iam_role_policy.task, aws_secretsmanager_secret_version.api, aws_secretsmanager_secret_version.reader]
}
resource "aws_sns_topic" "alerts" { name = "${local.prefix}-alerts" }
resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.notification_email
}
resource "aws_cloudwatch_metric_alarm" "dlq" {
  alarm_name          = "${var.name}-dead-letter-messages"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  dimensions          = { QueueName = aws_sqs_queue.dlq.name }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  treat_missing_data  = "notBreaching"
}
resource "aws_cloudwatch_metric_alarm" "queue_age" {
  alarm_name          = "${var.name}-old-queued-job"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 300
  comparison_operator = "GreaterThanThreshold"
  dimensions          = { QueueName = aws_sqs_queue.jobs.name }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  treat_missing_data  = "notBreaching"
}
resource "aws_budgets_budget" "project" {
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  time_unit    = "MONTHLY"
  limit_amount = var.monthly_budget_usd
  limit_unit   = "USD"
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }
}
