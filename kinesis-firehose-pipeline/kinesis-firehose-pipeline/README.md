# AWS Kinesis Data Streams + Data Firehose Pipeline (v4 — Self-Healing & FinOps Stack)

A complete, serverless, modular AWS streaming stack (**no Kafka, no EC2, no Ansible**) driven by Terraform, JSON config, and Azure DevOps CI/CD, now enhanced with **5 production-differentiating capabilities** in one unified stack:

1. **Self-Healing Replay Gate (`apps/replay/handler.py`)**: Scans Firehose GZIP partitions in S3 (`raw/year=.../month=.../day=.../`) for a target time window, skips IDs already present in RDS `stream_events`, and backfills only missing records.
2. **Schema-Drift Quarantine & Auto-PR Bot (`apps/consumer/handler.py` + `apps/consumer/schema.json`)**: Fingerprints every incoming JSON event against the baseline schema. Unexpected fields or type mismatches are safely archived to `s3://<bucket>/quarantine/` and generate a structured drift diff for Azure DevOps PR creation.
3. **Cost-Aware Idle/Night Auto-Hibernate (`apps/finops_controller/handler.py`)**: Checks Kinesis `IncomingRecords` over the last idle window via CloudWatch Metrics. When zero traffic arrives, it automatically stops the RDS PostgreSQL instance—and starts it back up on schedule or on-demand via Azure DevOps.
4. **Dual-Sink Reconciliation Checker (`apps/reconciler/handler.py`)**: Compares Firehose S3 record counts against RDS `COUNT(*)` for the previous UTC hour. On mismatch, it writes a JSON drift report to `s3://<bucket>/reconciliation/` and automatically invokes the **Replay Lambda** to self-heal the gap.
5. **Ephemeral PR-Preview Data Stacks (`azure-pipelines.yml`)**: Pull requests spin up an isolated Terraform workspace (`pr-<id>`), run the end-to-end smoke test, and automatically destroy the preview stack on PR completion or manual trigger.

## Repository Layout
```text
kinesis-firehose-pipeline/
├── azure-pipelines.yml                  # 5-stage CI/CD + Replay + FinOps + PR-Preview
├── deploy.sh / destroy.sh / test_pipeline.sh
├── config/
│   └── terraform.tfvars.json            # Single JSON configuration source
├── apps/
│   ├── producer/handler.py              # Kinesis producer Lambda
│   ├── consumer/
│   │   ├── handler.py                   # RDS sink + schema-drift quarantine
│   │   ├── schema.json                  # Expected event schema contract
│   │   └── requirements.txt
│   ├── replay/
│   │   ├── handler.py                   # S3 -> RDS zero-loss replay Lambda
│   │   └── requirements.txt
│   ├── reconciler/
│   │   ├── handler.py                   # Dual-sink S3 vs RDS diff checker
│   │   └── requirements.txt
│   └── finops_controller/
│       └── handler.py                   # Idle/night RDS auto-stop/start Lambda
└── terraform/
    ├── backend.tf                       # S3 remote state + native use_lockfile
    ├── main.tf / variables.tf / outputs.tf
    └── modules/
        ├── vpc/
        ├── s3/
        ├── kinesis/
        ├── rds/
        ├── iam/
        ├── firehose/
        ├── lambda_producer/
        ├── lambda_consumer/
        ├── lambda_replay/
        ├── lambda_reconciler/
        └── lambda_finops/
```

## Quick Setup (Azure DevOps)
1. Create a versioned S3 bucket for Terraform state and update `bucket` in `terraform/backend.tf`.
2. Push this repo to Azure Repos (`main` branch).
3. Create Variable Group **`aws-kinesis-prod`** (`Pipelines -> Library`) with:
   - `AWS_ACCESS_KEY_ID` *(secret)*
   - `AWS_SECRET_ACCESS_KEY` *(secret)*
   - `AWS_REGION` (`me-central-1`)
   - `RDS_PASSWORD` *(secret)*
   - `ADO_PAT` *(optional secret, used by schema-drift webhook if enabled)*
4. Create Environment **`aws-prod`** (`Pipelines -> Environments`) with a manual approval check.
5. Run `azure-pipelines.yml`.
