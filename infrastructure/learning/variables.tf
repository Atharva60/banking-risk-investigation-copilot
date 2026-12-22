variable "name" {
  type    = string
  default = "banking-risk-learning"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "vpc_id" {
  type        = string
  description = "Existing VPC ID in your AWS account."
}

variable "subnet_id" {
  type        = string
  description = "Existing public subnet ID in the selected VPC."
}
