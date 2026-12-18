variable "project_name" { type = string }
variable "role_arn" { type = string }
variable "subnet_ids" { type = list(string) }
variable "security_group_id" { type = string }
variable "s3_bucket_name" { type = string }
variable "replay_lambda_name" { type = string }
variable "db_host" { type = string }
variable "db_name" { type = string }
variable "db_user" { type = string }
variable "db_password" {
  type      = string
  sensitive = true
}
variable "enable_schedule" { type = bool }

data "archive_file" "zip" {
  type        = "zip"
  source_dir  = "${path.root}/../apps/reconciler/package"
  output_path = "${path.module}/reconciler.zip"
}

resource "aws_lambda_function" "this" {
  function_name    = "${var.project_name}-reconciler"
  role             = var.role_arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.zip.output_path
  source_code_hash = data.archive_file.zip.output_base64sha256
  timeout          = 180

  vpc_config {
    subnet_ids         = var.subnet_ids
    security_group_ids = [var.security_group_id]
  }

  environment {
    variables = {
      DB_HOST            = var.db_host
      DB_NAME            = var.db_name
      DB_USER            = var.db_user
      DB_PASS            = var.db_password
      S3_BUCKET          = var.s3_bucket_name
      REPLAY_LAMBDA_NAME = var.replay_lambda_name
    }
  }
}

resource "aws_cloudwatch_event_rule" "hourly" {
  count               = var.enable_schedule ? 1 : 0
  name                = "${var.project_name}-reconciler-hourly"
  schedule_expression = "rate(1 hour)"
}

resource "aws_cloudwatch_event_target" "hourly" {
  count = var.enable_schedule ? 1 : 0
  rule  = aws_cloudwatch_event_rule.hourly[0].name
  arn   = aws_lambda_function.this.arn
}

resource "aws_lambda_permission" "allow_eb" {
  count         = var.enable_schedule ? 1 : 0
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.hourly[0].arn
}

output "function_name" { value = aws_lambda_function.this.function_name }
