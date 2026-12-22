terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region  = var.region
  profile = "banking-risk"

  default_tags {
    tags = {
      Project   = var.name
      Purpose   = "temporary-learning"
      ManagedBy = "Terraform"
    }
  }
}