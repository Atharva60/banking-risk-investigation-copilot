output "case_table" {
  value = aws_dynamodb_table.app["cases"].name
}

output "job_table" {
  value = aws_dynamodb_table.app["jobs"].name
}

output "audit_table" {
  value = aws_dynamodb_table.app["audit"].name
}

output "report_bucket" {
  value = aws_s3_bucket.evidence.id
}

output "queue_url" {
  value = aws_sqs_queue.jobs.url
}