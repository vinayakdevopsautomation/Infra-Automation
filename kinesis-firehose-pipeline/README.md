# AWS Kinesis Data Streams + Data Firehose Pipeline (Terraform + Azure DevOps CI/CD)

Production-ready, fully serverless data pipeline (**no Kafka, no EC2, no Ansible**):
- **Producer**: AWS Lambda (Python 3.12) pushes JSON events to Kinesis Data Streams.
- **Stream**: Amazon Kinesis Data Streams (`ON_DEMAND` mode, 24h retention).
- **S3 Sink**: Amazon Data Firehose (`extended_s3`) buffers and delivers GZIP-compressed JSON records to S3 with zero custom code.
- **RDS Sink**: Consumer Lambda (triggered via Kinesis Event Source Mapping inside a private VPC) inserts records into RDS PostgreSQL 16.4.
- **Remote State**: `terraform/backend.tf` configured for S3 backend with native locking (`use_lockfile = true`, Terraform >= 1.10).
- **CI/CD**: 4-stage Azure DevOps pipeline (`azure-pipelines.yml`):
  1. `Build_Package`: Packages Consumer Lambda (`psycopg2-binary` Linux x86_64 wheels).
  2. `Terraform_Plan`: Runs `fmt`, `init`, `validate`, `plan`, and saves an immutable `tfplan` artifact.
  3. `Terraform_Apply`: Pauses for manual approval on the `aws-prod` environment, then applies the reviewed `tfplan`.
  4. `Smoke_Test`: Invokes the Producer Lambda to verify end-to-end ingestion.

## One-Time Azure DevOps Setup
1. Create an S3 bucket for Terraform remote state (versioned, public access blocked) and update `bucket` in `terraform/backend.tf`.
2. Push this repository to **Azure Repos** (`main` branch).
3. In **Pipelines -> Library -> + Variable group**, create **`aws-kinesis-prod`** with:
   - `AWS_ACCESS_KEY_ID` *(secret)*
   - `AWS_SECRET_ACCESS_KEY` *(secret)*
   - `AWS_REGION` (e.g. `me-central-1`)
   - `RDS_PASSWORD` *(secret)*
4. In **Pipelines -> Environments -> New environment**, create **`aws-prod`** and add an **Approval** check under **Approvals and checks**.
5. Create a pipeline pointing to `azure-pipelines.yml` and run it.

## Quick Deploy (Local CLI)
If you prefer deploying locally (you can temporarily comment out `backend.tf` or use your S3 state bucket):
```bash
chmod +x deploy.sh test_pipeline.sh destroy.sh
export TF_VAR_rds_password='ChangeMeStrongPass123!'
./deploy.sh
./test_pipeline.sh
```
Tear down when done:
```bash
export TF_VAR_rds_password='ChangeMeStrongPass123!'
./destroy.sh
```
