import json
import os
import uuid
from datetime import datetime, timezone
import boto3

STREAM_NAME = os.environ["KINESIS_STREAM_NAME"]
kinesis = boto3.client("kinesis")


def lambda_handler(event, context):
    record_id = str(uuid.uuid4())
    payload = {
        "event_id": record_id,
        "request_id": getattr(context, "aws_request_id", "local"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": event,
    }

    response = kinesis.put_record(
        StreamName=STREAM_NAME,
        Data=(json.dumps(payload) + "\n").encode("utf-8"),
        PartitionKey=record_id,
    )

    return {
        "statusCode": 200,
        "body": json.dumps({
            "event_id": record_id,
            "shard_id": response["ShardId"],
            "sequence_number": response["SequenceNumber"],
        }),
    }
