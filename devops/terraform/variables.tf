variable "region" {
  description = "AWS region selected by the Jenkins environment configuration."
  type        = string
}

variable "project_name" {
  description = "Prefix used for AWS resource names."
  type        = string
}

variable "environment" {
  description = "Deployment environment selected from dev, qa, or main."
  type        = string
  validation {
    condition     = contains(["dev", "qa", "main"], var.environment)
    error_message = "environment must be dev, qa, or main."
  }
}

variable "data_bucket" {
  description = "Environment-specific S3 bucket for raw, delta, transformed, and final data."
  type        = string
}

variable "artifact_bucket" {
  description = "Environment-specific S3 bucket for Glue scripts and dependencies."
  type        = string
}

variable "database_secret_name" {
  description = "Environment-specific Secrets Manager name containing MySQL connection credentials."
  type        = string
}

variable "vpc_id" {
  description = "VPC containing the MySQL endpoint and Glue subnet."
  type        = string
}

variable "glue_subnet_id" {
  description = "Private subnet ID used by Glue extract jobs to connect to MySQL."
  type        = string
}

variable "glue_security_group_ids" {
  description = "Security groups attached to Glue ENIs; they must permit MySQL and the required S3 route."
  type        = list(string)
}

variable "subscriber_tables" {
  description = "Comma-separated tables extracted for the subscriber details workflow."
  type        = string
}

variable "complaint_tables" {
  description = "Comma-separated tables extracted for the complaint details workflow."
  type        = string
}

variable "jdbc_jar_key" {
  description = "S3 object key for the MySQL JDBC driver in the artifact bucket."
  type        = string
}

variable "delta_prefix" {
  description = "S3 prefix where Jenkins publishes delta CSV inputs."
  type        = string
}

variable "transformed_prefix" {
  description = "S3 prefix for transformed workflow outputs."
  type        = string
}

variable "final_prefix" {
  description = "S3 prefix for published workflow outputs."
  type        = string
}

variable "glue_version" {
  description = "AWS Glue runtime version."
  type        = string
  default     = "4.0"
}
