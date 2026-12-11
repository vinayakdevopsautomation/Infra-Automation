# AWS CDK Platform v3 (Full Policies, Self-Contained Lambda IAM & Event Triggers)

Production-structured Python AWS CDK v2 repository with isolated per-service stacks, per-service JSON configs, custom resource policies, self-contained Lambda IAM & triggers, and path-triggered Azure DevOps pipelines.

## Key Capabilities in v3

- **S3 (`stacks/s3/s3_stack.py` + `config/<env>/s3.json`):**
  - Multiple buckets with permanent construct IDs (adding new buckets never modifies existing ones)
  - Automatic SSL-only bucket policy + config-driven **custom bucket policies** (`policy_statements`)
  - Optional **EventBridge notifications** (`event_bridge_enabled`) and **CORS rules**
- **IAM (`stacks/iam/iam_stack.py` + `config/<env>/iam.json`):**
  - Shared customer-managed policies, shared roles, inline policies, and optional permission boundaries
- **SNS (`stacks/sns/sns_stack.py` + `config/<env>/sns.json`):**
  - Multiple standard and FIFO KMS-encrypted topics with config-driven **custom topic policies** and email subscriptions
- **Lambda (`stacks/lambda_fn/lambda_stack.py` + `config/<env>/lambda.json`):**
  - Multiple functions (`EventProcessor`, `AlertConsumer`) with selectable runtime (`python3.12`, `python3.13`, `python3.14`)
  - **Self-contained dedicated IAM roles and least-privilege IAM policies** synthesized inside `LambdaStack` (so `--exclusively` deploys update code, env vars, permissions, and triggers together with zero cyclic dependencies)
  - Direct **SNS triggers** (`sns_trigger_topic_ids`) with auto-generated `AWS::Lambda::Permission`
  - Custom inline policy statements (`custom_policy_statements`)
- **EventBridge (`stacks/eventbridge/eventbridge_stack.py` + `config/<env>/eventbridge.json`):**
  - Config-driven `schedule`, `s3_event` (S3 -> EventBridge -> Lambda), and `custom_event` rules with automatic Lambda invoke permissions

## Local Setup & Commands

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run all unit tests
PYTHONPATH=. pytest -v tests/unit

# Synthesize all stacks for dev
cdk synth -c env=dev

# Initial full-environment deploy
cdk deploy --all -c env=dev

# Independent service deploys after initial bootstrap
cdk deploy dev-S3Stack --exclusively -c env=dev
cdk deploy dev-LambdaStack --exclusively -c env=dev
cdk deploy dev-EventBridgeStack --exclusively -c env=dev
```

## Azure DevOps Setup

1. Install the **AWS Toolkit for Azure DevOps** extension.
2. Create AWS Service Connections: `aws-dev-connection`, `aws-stage-connection`, `aws-prod-connection`.
3. Create ADO Environments (`aws-dev`, `aws-stage`, `aws-prod`) with approval gates on `aws-stage` and `aws-prod`.
4. Register pipelines:
   - `pipelines/all-stacks-pipeline.yml` (initial full-environment deployment)
   - `pipelines/iam-pipeline.yml`
   - `pipelines/s3-pipeline.yml`
   - `pipelines/sns-pipeline.yml`
   - `pipelines/lambda-pipeline.yml`
   - `pipelines/eventbridge-pipeline.yml`
