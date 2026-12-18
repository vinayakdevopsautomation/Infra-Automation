variable "stream_name" { type = string }
variable "stream_mode" { type = string }
variable "retention_hours" { type = number }

resource "aws_kinesis_stream" "this" {
  name             = var.stream_name
  retention_period = var.retention_hours

  stream_mode_details {
    stream_mode = var.stream_mode
  }
}

output "stream_name" { value = aws_kinesis_stream.this.name }
output "stream_arn" { value = aws_kinesis_stream.this.arn }
