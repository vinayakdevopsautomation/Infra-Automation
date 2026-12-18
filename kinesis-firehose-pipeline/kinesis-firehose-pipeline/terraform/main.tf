terraform {
  required_version = ">= 1.10.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.60.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.aws_region
  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      Workspace   = terraform.workspace
      ManagedBy   = "Terraform"
    }
  }
}

locals {
  name_prefix = terraform.workspace == "default" ? var.project_name : "${var.project_name}-${terraform.workspace}"
}

resource "random_id" "suffix" {
  byte_length = 4
}

module "vpc" {
  source       = "./modules/vpc"
  project_name = local.name_prefix
  vpc_cidr     = var.vpc_cidr
}

module "s3" {
  source      = "./modules/s3"
  bucket_name = "${var.s3_bucket_prefix}-${var.environment}-${terraform.workspace}-${random_id.suffix.hex}"
}

module "kinesis" {
  source          = "./modules/kinesis"
  stream_name     = "${local.name_prefix}-stream-${var.environment}"
  stream_mode     = var.kinesis_stream_mode
  retention_hours = var.kinesis_retention_hours
}

module "rds" {
  source         = "./modules/rds"
  project_name   = local.name_prefix
  vpc_id         = module.vpc.vpc_id
  subnet_ids     = module.vpc.private_subnet_ids
  allowed_sg_id  = module.vpc.lambda_sg_id
  db_name        = var.rds_db_name
  db_username    = var.rds_username
  db_password    = var.rds_password
  instance_class = var.rds_instance_class
}

module "iam" {
  source             = "./modules/iam"
  project_name       = local.name_prefix
  kinesis_stream_arn = module.kinesis.stream_arn
  s3_bucket_arn      = module.s3.bucket_arn
  rds_arn            = module.rds.arn
}

module "firehose" {
  source          = "./modules/firehose"
  name            = "${local.name_prefix}-firehose-${var.environment}"
  kinesis_arn     = module.kinesis.stream_arn
  s3_bucket_arn   = module.s3.bucket_arn
  role_arn        = module.iam.firehose_role_arn
  buffer_interval = var.firehose_buffer_interval_seconds
  buffer_size_mb  = var.firehose_buffer_size_mb
}

module "lambda_producer" {
  source              = "./modules/lambda_producer"
  project_name        = local.name_prefix
  role_arn            = module.iam.producer_role_arn
  kinesis_stream_name = module.kinesis.stream_name
}

module "lambda_consumer" {
  source             = "./modules/lambda_consumer"
  project_name       = local.name_prefix
  role_arn           = module.iam.consumer_role_arn
  subnet_ids         = module.vpc.private_subnet_ids
  security_group_id  = module.vpc.lambda_sg_id
  kinesis_stream_arn = module.kinesis.stream_arn
  s3_bucket_name     = module.s3.bucket_name
  db_host            = module.rds.address
  db_name            = var.rds_db_name
  db_user            = var.rds_username
  db_password        = var.rds_password
}

module "lambda_replay" {
  source            = "./modules/lambda_replay"
  project_name      = local.name_prefix
  role_arn          = module.iam.replay_role_arn
  subnet_ids        = module.vpc.private_subnet_ids
  security_group_id = module.vpc.lambda_sg_id
  s3_bucket_name    = module.s3.bucket_name
  db_host           = module.rds.address
  db_name           = var.rds_db_name
  db_user           = var.rds_username
  db_password       = var.rds_password
}

module "lambda_reconciler" {
  source             = "./modules/lambda_reconciler"
  project_name       = local.name_prefix
  role_arn           = module.iam.reconciler_role_arn
  subnet_ids         = module.vpc.private_subnet_ids
  security_group_id  = module.vpc.lambda_sg_id
  s3_bucket_name     = module.s3.bucket_name
  replay_lambda_name = module.lambda_replay.function_name
  db_host            = module.rds.address
  db_name            = var.rds_db_name
  db_user            = var.rds_username
  db_password        = var.rds_password
  enable_schedule    = var.enable_reconciler_schedule
}

module "lambda_finops" {
  source              = "./modules/lambda_finops"
  project_name        = local.name_prefix
  role_arn            = module.iam.finops_role_arn
  kinesis_stream_name = module.kinesis.stream_name
  rds_identifier      = module.rds.identifier
  idle_hours          = var.finops_idle_hours
  enable_schedule     = var.enable_finops_schedule
}
