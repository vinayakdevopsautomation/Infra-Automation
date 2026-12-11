import json
import logging
import os
import uuid
from datetime import datetime, timezone

import boto3

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)

s3_client = boto3.client("s3")
sns_client = boto3.client("sns")


def lambda_handler(event: dict, context) -> dict:
    """Processes incoming EventBridge events, stores records in S3, and publishes SNS alerts."""
    env_name = os.environ["ENV_NAME"]
    bucket_name = os.environ["BUCKET_NAME"]
    sns_topic_arn = os.environ["SNS_TOPIC_ARN"]

    now = datetime.now(timezone.utc)
    record_id = str(uuid.uuid4())
    s3_key = f"events/{env_name}/{now:%Y/%m/%d}/{record_id}.json"

    payload = {
        "record_id": record_id,
        "environment": env_name,
        "processed_at": now.isoformat(),
        "request_id": getattr(context, "aws_request_id", "local"),
        "event": event,
    }

    logger.info("Persisting event payload to s3://%s/%s", bucket_name, s3_key)
    s3_client.put_object(
        Bucket=bucket_name,
        Key=s3_key,
        Body=json.dumps(payload, default=str).encode("utf-8"),
        ContentType="application/json",
    )

    notification_subject = f"[{env_name.upper()}] Event Processed ({record_id[:8]})"
    logger.info("Publishing notification to %s", sns_topic_arn)
    sns_client.publish(
        TopicArn=sns_topic_arn,
        Subject=notification_subject,
        Message=json.dumps(
            {
                "status": "processed",
                "record_id": record_id,
                "s3_location": f"s3://{bucket_name}/{s3_key}",
                "processed_at": payload["processed_at"],
            },
            indent=2,
        ),
    )

    return {
        "statusCode": 200,
        "record_id": record_id,
        "s3_key": s3_key,
    }
