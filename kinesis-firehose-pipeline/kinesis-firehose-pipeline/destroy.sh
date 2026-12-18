#!/usr/bin/env bash
set -euo pipefail

if [ -z "${TF_VAR_rds_password:-}" ]; then
  echo "ERROR: Please export TF_VAR_rds_password before running ./destroy.sh"
  exit 1
fi

cd terraform
terraform destroy -var-file="../config/terraform.tfvars.json" -auto-approve
