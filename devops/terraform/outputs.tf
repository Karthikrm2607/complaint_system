output "data_bucket_name" {
  value       = aws_s3_bucket.data.bucket
  description = "Bucket containing both workflow datasets and their raw, delta, transformed, and final prefixes."
}

output "artifact_bucket_name" {
  value       = aws_s3_bucket.artifacts.bucket
  description = "Bucket containing all Glue scripts and the MySQL JDBC driver."
}

output "subscriber_glue_job_names" {
  value = {
    extract   = aws_glue_job.subscriber_extract.name
    transform = aws_glue_job.subscriber_transform.name
    load      = aws_glue_job.subscriber_load.name
  }
  description = "Glue job names used by the subscriber details Airflow DAG."
}

output "complaint_glue_job_names" {
  value = {
    extract   = aws_glue_job.complaint_extract.name
    transform = aws_glue_job.complaint_transform.name
    load      = aws_glue_job.complaint_load.name
  }
  description = "Glue job names used by the complaint details Airflow DAG."
}
