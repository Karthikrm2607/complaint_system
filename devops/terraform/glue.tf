# Map each business workflow to source tables, S3 paths, and its three Glue scripts.
locals {
  etl_workflows = {
    subscriber_details = {
      source_tables = var.subscriber_tables
      raw_path      = "${local.data_prefix}/raw/subscriber_details"
      transform     = "glue_scripts/subscriber_details/subscriber_transform/subscriber_transform.py"
      extract       = "glue_scripts/subscriber_details/subscriber_extract/subscriber_extract.py"
      load          = "glue_scripts/subscriber_details/subscriber_load/subscriber_load.py"
    }
    complaint_details = {
      source_tables = var.complaint_tables
      raw_path      = "${local.data_prefix}/raw/complaint_details"
      transform     = "glue_scripts/complaint_details/complaint_transform/complaint_transform.py"
      extract       = "glue_scripts/complaint_details/complaint_extract/complaint_extract.py"
      load          = "glue_scripts/complaint_details/complaint_load/complaint_load.py"
    }
  }
}

# Read existing VPC resources so lifecycle checks can reject cross-VPC networking.
data "aws_subnet" "glue" {
  id = var.glue_subnet_id
}

data "aws_security_group" "glue" {
  for_each = toset(var.glue_security_group_ids)
  id       = each.value
}

# Attach extract jobs to the supplied subnet and security groups for MySQL access.
resource "aws_glue_connection" "glue_network" {
  name            = "${local.name_prefix}-glue-network"
  connection_type = "NETWORK"

  physical_connection_requirements {
    subnet_id              = var.glue_subnet_id
    security_group_id_list = var.glue_security_group_ids
  }

  lifecycle {
    precondition {
      condition     = data.aws_subnet.glue.vpc_id == var.vpc_id
      error_message = "glue_subnet_id must belong to vpc_id."
    }
    precondition {
      condition     = alltrue([for security_group in data.aws_security_group.glue : security_group.vpc_id == var.vpc_id])
      error_message = "Every Glue security group must belong to vpc_id."
    }
  }
}

# Subscriber extract reads MySQL and writes raw tables to S3.
resource "aws_glue_job" "subscriber_extract" {
  name              = "${local.name_prefix}-subscriber-extract"
  role_arn          = aws_iam_role.glue_role.arn
  glue_version      = var.glue_version
  worker_type       = "G.1X"
  number_of_workers = 2
  max_retries       = 1
  timeout           = 30
  connections       = [aws_glue_connection.glue_network.name]

  command {
    name            = "glueetl"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.subscriber_details.extract}"
    python_version  = "3"
  }

  default_arguments = {
    "--SECRET_NAME"                     = var.database_secret_name
    "--TABLES"                           = local.etl_workflows.subscriber_details.source_tables
    "--RAW_OUTPUT_PATH"                 = local.etl_workflows.subscriber_details.raw_path
    "--SQL_JAR_PATH"                    = "${local.artifact_prefix}/${var.jdbc_jar_key}"
    "--extra-jars"                      = "${local.artifact_prefix}/${var.jdbc_jar_key}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

# Subscriber transform joins source and lookup data into a current-profile dataset.
resource "aws_glue_job" "subscriber_transform" {
  name              = "${local.name_prefix}-subscriber-transform"
  role_arn          = aws_iam_role.glue_role.arn
  glue_version      = var.glue_version
  worker_type       = "G.1X"
  number_of_workers = 2
  max_retries       = 1
  timeout           = 30

  command {
    name            = "glueetl"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.subscriber_details.transform}"
    python_version  = "3"
  }

  default_arguments = {
    "--RAW_INPUT_PATH"           = local.etl_workflows.subscriber_details.raw_path
    "--DELTA_INPUT_PATH"         = "${local.data_prefix}/${var.delta_prefix}"
    "--TRANSFORMED_OUTPUT_PATH" = "${local.data_prefix}/${var.transformed_prefix}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

# Subscriber load copies validated transformed objects to the final prefix.
resource "aws_glue_job" "subscriber_load" {
  name         = "${local.name_prefix}-subscriber-load"
  role_arn     = aws_iam_role.glue_role.arn
  glue_version = var.glue_version
  max_retries  = 1
  timeout      = 10

  command {
    name            = "pythonshell"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.subscriber_details.load}"
    python_version  = "3.9"
  }

  default_arguments = {
    "--TRANSFORMED_INPUT_PATH" = "${local.data_prefix}/${var.transformed_prefix}"
    "--FINAL_OUTPUT_PATH" = "${local.data_prefix}/${var.final_prefix}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

# Complaint extract reads complaint and lookup tables from MySQL into raw S3.
resource "aws_glue_job" "complaint_extract" {
  name              = "${local.name_prefix}-complaint-extract"
  role_arn          = aws_iam_role.glue_role.arn
  glue_version      = var.glue_version
  worker_type       = "G.1X"
  number_of_workers = 2
  max_retries       = 1
  timeout           = 30
  connections       = [aws_glue_connection.glue_network.name]

  command {
    name            = "glueetl"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.complaint_details.extract}"
    python_version  = "3"
  }

  default_arguments = {
    "--SECRET_NAME"                     = var.database_secret_name
    "--TABLES"                           = local.etl_workflows.complaint_details.source_tables
    "--RAW_OUTPUT_PATH"                 = local.etl_workflows.complaint_details.raw_path
    "--SQL_JAR_PATH"                    = "${local.artifact_prefix}/${var.jdbc_jar_key}"
    "--extra-jars"                      = "${local.artifact_prefix}/${var.jdbc_jar_key}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

# Complaint transform resolves latest complaint/reference rows and joins names.
resource "aws_glue_job" "complaint_transform" {
  name              = "${local.name_prefix}-complaint-transform"
  role_arn          = aws_iam_role.glue_role.arn
  glue_version      = var.glue_version
  worker_type       = "G.1X"
  number_of_workers = 2
  max_retries       = 1
  timeout           = 30

  command {
    name            = "glueetl"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.complaint_details.transform}"
    python_version  = "3"
  }

  default_arguments = {
    "--RAW_INPUT_PATH"           = local.etl_workflows.complaint_details.raw_path
    "--DELTA_INPUT_PATH"         = "${local.data_prefix}/${var.delta_prefix}"
    "--TRANSFORMED_OUTPUT_PATH" = "${local.data_prefix}/${var.transformed_prefix}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}

# Complaint load copies validated transformed objects to the final prefix.
resource "aws_glue_job" "complaint_load" {
  name         = "${local.name_prefix}-complaint-load"
  role_arn     = aws_iam_role.glue_role.arn
  glue_version = var.glue_version
  max_retries  = 1
  timeout      = 10

  command {
    name            = "pythonshell"
    script_location = "${local.artifact_prefix}/${local.etl_workflows.complaint_details.load}"
    python_version  = "3.9"
  }

  default_arguments = {
    "--TRANSFORMED_INPUT_PATH" = "${local.data_prefix}/${var.transformed_prefix}"
    "--FINAL_OUTPUT_PATH" = "${local.data_prefix}/${var.final_prefix}"
    "--enable-continuous-cloudwatch-log" = "true"
  }
}
