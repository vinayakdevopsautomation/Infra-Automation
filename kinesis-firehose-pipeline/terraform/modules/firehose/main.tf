variable "name" { type = string }
variable "kinesis_arn" { type = string }
variable "s3_bucket_arn" { type = string }
variable "role_arn" { type = string }
variable "buffer_interval" { type = number }
variable "buffer_size_mb" { type = number }

resource "aws_kinesis_firehose_delivery_stream" "this" {
  name        = var.name
  destination = "extended_s3"

  kinesis_source_configuration {
    kinesis_stream_arn = var.kinesis_arn
    role_arn           = var.role_arn
  }

  extended_s3_configuration {
    role_arn            = var.role_arn
    bucket_arn          = var.s3_bucket_arn
    prefix              = "raw/year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/"
    error_output_prefix = "errors/!{firehose:error-output-type}/year=!{timestamp:yyyy}/"
    buffering_interval  = var.buffer_interval
    buffering_size      = var.buffer_size_mb
    compression_format  = "GZIP"
  }
}

output "delivery_stream_name" { value = aws_kinesis_firehose_delivery_stream.this.name }
output "delivery_stream_arn" { value = aws_kinesis_firehose_delivery_stream.this.arn }
