terraform {
  backend "s3" {
    bucket       = "your-tfstate-bucket-name"
    key          = "kinesis-firehose/prod/terraform.tfstate"
    region       = "me-central-1"
    encrypt      = true
    use_lockfile = true
  }
}
