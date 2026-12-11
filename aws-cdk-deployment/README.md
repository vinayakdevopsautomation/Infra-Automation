# AWS CDK Platform v2 (Per-Service Configs, Multi-Resource Stacks & ADO Pipelines)

Modular Python AWS CDK v2 repository featuring:
- **Isolated stack directories** per service (`IAM`, `S3`, `SNS`, `Lambda`, `EventBridge`)
- **Separate JSON config files** per service and environment (`config/<env>/<service>.json`)
- **Multiple S3 buckets & SNS topics** managed safely via permanent construct IDs so adding new resources leaves existing ones untouched
- **Separate path-triggered Azure DevOps pipelines** per service plus a full-platform deployment pipeline
- **Per-service unit tests** using `aws_cdk.assertions`

## Adding a New S3 Bucket or SNS Topic Safely

Append a new entry with a unique `id` to `config/<env>/s3.json` or `config/<env>/sns.json`:

```json
{
  "id": "AnalyticsArchive",
  "name_prefix": "cdk-platform-analytics-archive",
  "versioned": true,
  "transition_to_ia_days": 30,
  "noncurrent_expiration_days": 90
}
```

Rules for zero impact on previously deployed resources:
1. Never rename or remove an existing `id` or `name_prefix`.
2. Keep `retain_stateful_resources: true` in `config/prod/common.json`.
3. Verify in the `ValidateAndDiff` pipeline stage that `cdk diff` only lists `[+]` additions for the new resource.

## Local Setup & Commands

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run all unit tests
PYTHONPATH=. pytest -v tests/unit

# Synthesize all stacks for dev
cdk synth -c env=dev

# Deploy all stacks for initial bootstrap
cdk deploy --all -c env=dev

# Deploy only S3Stack after adding a new bucket
cdk deploy dev-S3Stack --exclusively -c env=dev
```

## Azure DevOps Setup

1. Install the **AWS Toolkit for Azure DevOps** extension.
2. Create AWS Service Connections: `aws-dev-connection`, `aws-stage-connection`, `aws-prod-connection`.
3. Create ADO Environments (`aws-dev`, `aws-stage`, `aws-prod`) with approval gates on `aws-stage` and `aws-prod`.
4. Register pipelines in ADO:
   - `pipelines/all-stacks-pipeline.yml` (initial full-environment deployment)
   - `pipelines/iam-pipeline.yml`
   - `pipelines/s3-pipeline.yml`
   - `pipelines/sns-pipeline.yml`
   - `pipelines/lambda-pipeline.yml`
   - `pipelines/eventbridge-pipeline.yml`
