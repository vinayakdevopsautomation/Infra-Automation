#!/usr/bin/env bash
set -euo pipefail

if [ -z "${TF_VAR_rds_password:-}" ]; then
  echo "ERROR: Please export TF_VAR_rds_password before running ./deploy.sh"
  echo "Example: export TF_VAR_rds_password='YourStrongPassword123!'"
  exit 1
fi

echo "==> Packaging Consumer Lambda dependencies (psycopg2-binary)..."
mkdir -p apps/consumer/package
cp apps/consumer/handler.py apps/consumer/package/
pip install -q -r apps/consumer/requirements.txt -t apps/consumer/package/ \
  --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 || \
  pip install -q -r apps/consumer/requirements.txt -t apps/consumer/package/

echo "==> Deploying infrastructure with Terraform..."
cd terraform
terraform init -input=false
terraform apply -var-file="../config/terraform.tfvars.json" -auto-approve

echo "==> Deployment complete! Outputs:"
terraform output
