# Optional real Bedrock RAG resources. These are never created by local tests.
variable "create_knowledge_base" {
  type    = bool
  default = false
}
provider "aws" {
  alias  = "bedrock"
  region = var.bedrock_region
}
locals {
  policy_documents = { for p in jsondecode(file("${path.module}/../../data/policies.json")) : p.id => p }
  effective_kb_id  = var.create_knowledge_base ? aws_bedrockagent_knowledge_base.policies[0].id : var.knowledge_base_id
}
resource "aws_s3_bucket" "policies" {
  count    = var.create_knowledge_base ? 1 : 0
  provider = aws.bedrock
  bucket   = "${local.prefix}-policies"
}
resource "aws_s3_bucket_public_access_block" "policies" {
  count                   = var.create_knowledge_base ? 1 : 0
  provider                = aws.bedrock
  bucket                  = aws_s3_bucket.policies[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "policies" {
  count    = var.create_knowledge_base ? 1 : 0
  provider = aws.bedrock
  bucket   = aws_s3_bucket.policies[0].id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3vectors_vector_bucket" "policies" {
  count              = var.create_knowledge_base ? 1 : 0
  provider           = aws.bedrock
  vector_bucket_name = "${local.prefix}-vectors"
}
resource "aws_s3vectors_index" "policies" {
  count              = var.create_knowledge_base ? 1 : 0
  provider           = aws.bedrock
  vector_bucket_name = aws_s3vectors_vector_bucket.policies[0].vector_bucket_name
  index_name         = "policy-passages"
  data_type          = "float32"
  dimension          = 1024
  distance_metric    = "cosine"
  metadata_configuration {
    non_filterable_metadata_keys = ["AMAZON_BEDROCK_TEXT", "AMAZON_BEDROCK_METADATA"]
  }
}
resource "aws_iam_role" "knowledge_base" {
  count       = var.create_knowledge_base ? 1 : 0
  name_prefix = "${var.name}-kb-"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow", Principal = { Service = "bedrock.amazonaws.com" }, Action = "sts:AssumeRole",
    Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id } }
  }] })
}
resource "aws_iam_role_policy" "knowledge_base" {
  count = var.create_knowledge_base ? 1 : 0
  role  = aws_iam_role.knowledge_base[0].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:ListBucket"], Resource = aws_s3_bucket.policies[0].arn },
    { Effect = "Allow", Action = ["s3:GetObject"], Resource = "${aws_s3_bucket.policies[0].arn}/policies/*" },
    { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = "arn:${data.aws_partition.current.partition}:bedrock:${var.bedrock_region}::foundation-model/amazon.titan-embed-text-v2:0" },
    { Effect = "Allow", Action = ["s3vectors:GetIndex", "s3vectors:PutVectors", "s3vectors:GetVectors", "s3vectors:DeleteVectors", "s3vectors:QueryVectors"], Resource = aws_s3vectors_index.policies[0].index_arn }
  ] })
}
resource "aws_bedrockagent_knowledge_base" "policies" {
  count    = var.create_knowledge_base ? 1 : 0
  provider = aws.bedrock
  name     = "${local.prefix}-policies"
  role_arn = aws_iam_role.knowledge_base[0].arn
  knowledge_base_configuration {
    type = "VECTOR"
    vector_knowledge_base_configuration {
      embedding_model_arn = "arn:${data.aws_partition.current.partition}:bedrock:${var.bedrock_region}::foundation-model/amazon.titan-embed-text-v2:0"
    }
  }
  storage_configuration {
    type = "S3_VECTORS"
    s3_vectors_configuration {
      index_arn = aws_s3vectors_index.policies[0].index_arn
    }
  }
  depends_on = [aws_iam_role_policy.knowledge_base]
}
resource "aws_bedrockagent_data_source" "policies" {
  count             = var.create_knowledge_base ? 1 : 0
  provider          = aws.bedrock
  knowledge_base_id = aws_bedrockagent_knowledge_base.policies[0].id
  name              = "fictional-policies"
  data_source_configuration {
    type = "S3"
    s3_configuration {
      bucket_arn         = aws_s3_bucket.policies[0].arn
      inclusion_prefixes = ["policies/"]
    }
  }
}
resource "aws_s3_object" "policy_text" {
  for_each     = var.create_knowledge_base ? local.policy_documents : {}
  provider     = aws.bedrock
  bucket       = aws_s3_bucket.policies[0].id
  key          = "policies/${each.key}.txt"
  content      = "FICTIONAL DEMONSTRATION POLICY\n${each.value.text}"
  content_type = "text/plain"
}
resource "aws_s3_object" "policy_metadata" {
  for_each     = var.create_knowledge_base ? local.policy_documents : {}
  provider     = aws.bedrock
  bucket       = aws_s3_bucket.policies[0].id
  key          = "policies/${each.key}.txt.metadata.json"
  content      = jsonencode({ metadataAttributes = { policy_id = each.key, version = each.value.version, fictional = true, section = each.value.section } })
  content_type = "application/json"
}
output "knowledge_base_id" { value = local.effective_kb_id }
output "policy_data_source_id" { value = var.create_knowledge_base ? aws_bedrockagent_data_source.policies[0].data_source_id : null }
