output "aws_region" {
  value = var.aws_region
}

output "kinesis_stream_name" {
  value = module.kinesis.stream_name
}

output "firehose_stream_name" {
  value = module.firehose.delivery_stream_name
}

output "s3_bucket_name" {
  value = module.s3.bucket_name
}

output "rds_endpoint" {
  value = module.rds.endpoint
}

output "producer_lambda_name" {
  value = module.lambda_producer.function_name
}

output "consumer_lambda_name" {
  value = module.lambda_consumer.function_name
}
