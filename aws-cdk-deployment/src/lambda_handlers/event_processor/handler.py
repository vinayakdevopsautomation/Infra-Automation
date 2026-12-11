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
    """Processes scheduled, domain, and S3-via-EventBridge events.

    Writes processed output to PROCESSED_BUCKET_NAME (with AES256 server-side encryption)
    and publishes a status notification to ALERTS_TOPIC_ARN.
    """
    env_name = os.environ["ENV_NAME"]
    processed_bucket = os.environ["PROCESSED_BUCKET_NAME"]
    alerts_topic_arn = os.environ["ALERTS_TOPIC_ARN"]

    now = datetime.now(timezone.utc)
    record_id = str(uuid.uuid4())
    event_source = event.get("source", "unknown")
    s3_key = f"processed/{env_name}/{now:%Y/%m/%d}/{record_id}.json"

    payload = {
        "record_id": record_id,
        "environment": env_name,
        "event_source": event_source,
        "processed_at": now.isoformat(),
        "request_id": getattr(context, "aws_request_id", "local"),
        "event": event,
    }

    logger.info("Writing processed record to s3://%s/%s", processed_bucket, s3_key)
    s3_client.put_object(
        Bucket=processed_bucket,
        Key=s3_key,
        Body=json.dumps(payload, default=str).encode("utf-8"),
        ContentType="application/json",
        ServerSideEncryption="AES256",
    )

    notification_subject = f"[{env_name.upper()}] Processed {event_source} ({record_id[:8]})"
    logger.info("Publishing notification to %s", alerts_topic_arn)
    sns_client.publish(
        TopicArn=alerts_topic_arn,
        Subject=notification_subject,
        Message=json.dumps(
            {
                "status": "processed",
                "record_id": record_id,
                "event_source": event_source,
                "s3_location": f"s3://{processed_bucket}/{s3_key}",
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
