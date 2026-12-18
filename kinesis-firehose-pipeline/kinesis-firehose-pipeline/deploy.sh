#!/usr/bin/env bash
set -euo pipefail

if [ -z "${TF_VAR_rds_password:-}" ]; then
  echo "ERROR: Please export TF_VAR_rds_password before running ./deploy.sh"
  echo "Example: export TF_VAR_rds_password='YourStrongPassword123!'"
  exit 1
fi

package_lambda() {
  local dir="$1"
  echo "==> Packaging ${dir}..."
  rm -rf "${dir}/package"
  mkdir -p "${dir}/package"
  cp "${dir}"/*.py "${dir}/package/"
  if ls "${dir}"/*.json >/dev/null 2>&1; then
    cp "${dir}"/*.json "${dir}/package/"
  fi
  if [ -f "${dir}/requirements.txt" ]; then
    pip install -q -r "${dir}/requirements.txt" -t "${dir}/package/" \
      --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 || \
      pip install -q -r "${dir}/requirements.txt" -t "${dir}/package/"
  fi
}

package_lambda "apps/consumer"
package_lambda "apps/replay"
package_lambda "apps/reconciler"

echo "==> Deploying infrastructure with Terraform..."
cd terraform
terraform init -input=false
terraform apply -var-file="../config/terraform.tfvars.json" -auto-approve
terraform output
