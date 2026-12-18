variable "aws_region" { type = string }
variable "environment" { type = string }
variable "project_name" { type = string }
variable "vpc_cidr" { type = string }
variable "kinesis_stream_mode" { type = string }
variable "kinesis_retention_hours" { type = number }
variable "firehose_buffer_interval_seconds" { type = number }
variable "firehose_buffer_size_mb" { type = number }
variable "rds_instance_class" { type = string }
variable "rds_db_name" { type = string }
variable "rds_username" { type = string }
variable "rds_password" {
  type      = string
  sensitive = true
}
variable "s3_bucket_prefix" { type = string }
variable "finops_idle_hours" { type = number }
variable "enable_reconciler_schedule" { type = bool }
variable "enable_finops_schedule" { type = bool }
