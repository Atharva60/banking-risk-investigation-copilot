variable "name" {
  type    = string
  default = "banking-risk"
}
variable "region" {
  type    = string
  default = "us-east-1"
}
variable "vpc_id" { type = string }
variable "public_subnet_ids" { type = list(string) }
variable "private_subnet_ids" { type = list(string) }
variable "certificate_arn" { type = string }
variable "image_tag" { type = string }
variable "bedrock_region" {
  type    = string
  default = "us-east-1"
}
variable "bedrock_model_id" {
  type    = string
  default = "amazon.nova-micro-v1:0"
}
variable "knowledge_base_id" {
  type    = string
  default = ""
}
variable "notification_email" { type = string }
variable "monthly_budget_usd" {
  type    = string
  default = "20"
}

variable "model_provider" {
  description = "Model provider used by the investigation worker."
  type        = string
  default     = "gemini"

  validation {
    condition     = contains(["gemini", "bedrock"], var.model_provider)
    error_message = "Choose gemini or bedrock."
  }
}

variable "gemini_model_id" {
  type    = string
  default = "gemini-3.5-flash-lite"
}

variable "learning_mode" {
  description = "Enable settings for a temporary synthetic-data learning deployment."
  type        = bool
  default     = false
}