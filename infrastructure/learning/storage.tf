data "aws_caller_identity" "current" {}

locals {
  # S3 bucket names must be globally unique.
  prefix = "${var.name}-${data.aws_caller_identity.current.account_id}-${var.region}"

  tables = {
    cases = "case_id"
    jobs  = "job_id"
    audit = "job_id"
  }
}

# Delivery evidence and generated reports.
resource "aws_s3_bucket" "evidence" {
  bucket        = "${local.prefix}-evidence"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "evidence" {
  bucket = aws_s3_bucket.evidence.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "evidence_tls" {
  bucket = aws_s3_bucket.evidence.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource = [
        aws_s3_bucket.evidence.arn,
        "${aws_s3_bucket.evidence.arn}/*"
      ]
      Condition = {
        Bool = {
          "aws:SecureTransport" = "false"
        }
      }
    }]
  })
}

# Case records, job tracking, and review history.
resource "aws_dynamodb_table" "app" {
  for_each = local.tables

  name         = "${var.name}-${each.key}"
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
}

# Failed messages wait here for inspection.
resource "aws_sqs_queue" "dlq" {
  name                      = "${var.name}-dlq"
  message_retention_seconds = 86400
  sqs_managed_sse_enabled   = true
}

# Investigation requests wait here for the worker.
resource "aws_sqs_queue" "jobs" {
  name                       = "${var.name}-jobs"
  visibility_timeout_seconds = 60
  receive_wait_time_seconds  = 10
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 3
  })
}