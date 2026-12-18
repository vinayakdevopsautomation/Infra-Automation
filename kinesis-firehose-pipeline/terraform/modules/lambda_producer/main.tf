variable "project_name" { type = string }
variable "role_arn" { type = string }
variable "kinesis_stream_name" { type = string }

data "archive_file" "producer_zip" {
  type        = "zip"
  source_dir  = "${path.root}/../apps/producer"
  output_path = "${path.module}/producer.zip"
}

resource "aws_lambda_function" "this" {
  function_name    = "${var.project_name}-producer"
  role             = var.role_arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.producer_zip.output_path
  source_code_hash = data.archive_file.producer_zip.output_base64sha256
  timeout          = 15

  environment {
    variables = {
      KINESIS_STREAM_NAME = var.kinesis_stream_name
    }
  }
}

output "function_name" { value = aws_lambda_function.this.function_name }
output "function_arn" { value = aws_lambda_function.this.arn }
