import gzip
import json
import os
from datetime import datetime, timezone
import boto3
import psycopg2

DB_HOST = os.environ["DB_HOST"]
DB_NAME = os.environ["DB_NAME"]
DB_USER = os.environ["DB_USER"]
DB_PASS = os.environ["DB_PASS"]
S3_BUCKET = os.environ["S3_BUCKET"]

s3 = boto3.client("s3")


def get_conn():
    return psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASS, connect_timeout=10
    )


def lambda_handler(event, context):
    """
    Expected event:
    {
      "prefix": "raw/year=2026/month=12/day=18/"   # optional, defaults to today UTC
    }
    """
    now = datetime.now(timezone.utc)
    prefix = event.get("prefix", f"raw/year={now:%Y}/month={now:%m}/day={now:%d}/")

    conn = get_conn()
    scanned = 0
    replayed = 0

    paginator = s3.get_paginator("list_objects_v2")
    with conn.cursor() as cur:
        for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=prefix):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if not key.endswith(".gz"):
                    continue
                body = s3.get_object(Bucket=S3_BUCKET, Key=key)["Body"].read()
                text = gzip.decompress(body).decode("utf-8")

                for line in text.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    scanned += 1
                    payload = json.loads(line)
                    event_id = payload.get("event_id")
                    if not event_id:
                        continue

                    cur.execute(
                        """
                        INSERT INTO stream_events (event_id, shard_sequence, payload, has_drift)
                        VALUES (%s, %s, %s, FALSE)
                        ON CONFLICT (event_id) DO NOTHING;
                        """,
                        (event_id, "replayed-from-s3", json.dumps(payload)),
                    )
                    if cur.rowcount > 0:
                        replayed += 1

    conn.commit()
    conn.close()
    return {
        "status": "ok",
        "prefix": prefix,
        "scanned": scanned,
        "replayed_missing": replayed,
    }
