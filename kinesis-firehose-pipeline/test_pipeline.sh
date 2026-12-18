#!/usr/bin/env bash
set -euo pipefail

REGION=$(cd terraform && terraform output -raw aws_region)
PRODUCER_FN=$(cd terraform && terraform output -raw producer_lambda_name)
BUCKET=$(cd terraform && terraform output -raw s3_bucket_name)

echo "==> Invoking Producer Lambda: ${PRODUCER_FN} in ${REGION}..."
aws lambda invoke \
  --region "${REGION}" \
  --function-name "${PRODUCER_FN}" \
  --payload '{"order_id": 1001, "customer": "demo", "amount": 250.75}' \
  --cli-binary-format raw-in-base64-out \
  /tmp/producer_response.json >/dev/null

echo "==> Producer response:"
cat /tmp/producer_response.json
echo ""
echo "==> Done! Firehose buffers for ~60 seconds before writing to s3://${BUCKET}/raw/"
echo "    To check S3 in ~1 minute run:"
echo "    aws s3 ls s3://${BUCKET}/raw/ --recursive"
