# Pin Terraform/AWS provider requirements and configure the S3 remote state backend.
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {}

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# Select the AWS region supplied by the Jenkins environment config.
provider "aws" {
  region = var.region
}

# Resolve the account ID for narrowly scoped Secrets Manager access.
data "aws_caller_identity" "current" {}

# Shared environment prefixes used to name AWS resources and S3 locations.
locals {
  name_prefix     = "${var.project_name}-${var.environment}"
  data_prefix     = "s3://${var.data_bucket}"
  artifact_prefix = "s3://${var.artifact_bucket}"
}
