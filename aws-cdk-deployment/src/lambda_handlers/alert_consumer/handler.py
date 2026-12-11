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


def lambda_handler(event: dict, context) -> dict:
    """Consumes SNS alert notifications and archives them to AUDIT_BUCKET_NAME."""
    env_name = os.environ["ENV_NAME"]
    audit_bucket = os.environ["AUDIT_BUCKET_NAME"]
    now = datetime.now(timezone.utc)

    archived_keys = []
    for record in event.get("Records", []):
        sns_msg = record.get("Sns", {})
        archive_id = sns_msg.get("MessageId", str(uuid.uuid4()))
        s3_key = f"alerts/{env_name}/{now:%Y/%m/%d}/{archive_id}.json"

        archive_body = {
            "archive_id": archive_id,
            "subject": sns_msg.get("Subject"),
            "timestamp": sns_msg.get("Timestamp", now.isoformat()),
            "topic_arn": sns_msg.get("TopicArn"),
            "message": sns_msg.get("Message"),
        }

        logger.info("Archiving SNS alert to s3://%s/%s", audit_bucket, s3_key)
        s3_client.put_object(
            Bucket=audit_bucket,
            Key=s3_key,
            Body=json.dumps(archive_body, default=str).encode("utf-8"),
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        archived_keys.append(s3_key)

    return {
        "statusCode": 200,
        "archived_count": len(archived_keys),
        "keys": archived_keys,
    }
