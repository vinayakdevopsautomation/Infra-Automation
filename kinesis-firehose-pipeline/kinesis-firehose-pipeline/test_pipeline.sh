#!/usr/bin/env bash
set -euo pipefail

REGION=$(cd terraform && terraform output -raw aws_region)
PRODUCER_FN=$(cd terraform && terraform output -raw producer_lambda_name)
BUCKET=$(cd terraform && terraform output -raw s3_bucket_name)

echo "==> Sending valid test event..."
aws lambda invoke \
  --region "${REGION}" \
  --function-name "${PRODUCER_FN}" \
  --payload '{"order_id": 1001, "customer": "demo", "amount": 250.75}' \
  --cli-binary-format raw-in-base64-out \
  /tmp/producer_valid.json >/dev/null
cat /tmp/producer_valid.json && echo ""

echo "==> Sending schema-drift test event (extra unexpected field 'discount_code')..."
aws lambda invoke \
  --region "${REGION}" \
  --function-name "${PRODUCER_FN}" \
  --payload '{"order_id": 1002, "customer": "demo", "amount": 199.00, "discount_code": "VIP20"}' \
  --cli-binary-format raw-in-base64-out \
  /tmp/producer_drift.json >/dev/null
cat /tmp/producer_drift.json && echo ""

echo "==> Check S3 in ~60 seconds:"
echo "    aws s3 ls s3://${BUCKET}/raw/ --recursive"
echo "    aws s3 ls s3://${BUCKET}/quarantine/ --recursive"
