variable "project_name" { type = string }
variable "role_arn" { type = string }
variable "kinesis_stream_name" { type = string }
variable "rds_identifier" { type = string }
variable "idle_hours" { type = number }
variable "enable_schedule" { type = bool }

data "archive_file" "zip" {
  type        = "zip"
  source_dir  = "${path.root}/../apps/finops_controller"
  output_path = "${path.module}/finops.zip"
}

resource "aws_lambda_function" "this" {
  function_name    = "${var.project_name}-finops-controller"
  role             = var.role_arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.zip.output_path
  source_code_hash = data.archive_file.zip.output_base64sha256
  timeout          = 60

  environment {
    variables = {
      KINESIS_STREAM_NAME = var.kinesis_stream_name
      RDS_IDENTIFIER      = var.rds_identifier
      IDLE_HOURS          = tostring(var.idle_hours)
    }
  }
}

resource "aws_cloudwatch_event_rule" "idle_check" {
  count               = var.enable_schedule ? 1 : 0
  name                = "${var.project_name}-finops-idle-check"
  schedule_expression = "rate(1 hour)"
}

resource "aws_cloudwatch_event_target" "idle_check" {
  count = var.enable_schedule ? 1 : 0
  rule  = aws_cloudwatch_event_rule.idle_check[0].name
  arn   = aws_lambda_function.this.arn
}

resource "aws_lambda_permission" "allow_eb" {
  count         = var.enable_schedule ? 1 : 0
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.idle_check[0].arn
}

output "function_name" { value = aws_lambda_function.this.function_name }
