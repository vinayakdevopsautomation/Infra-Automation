import gzip
import json
import os
from datetime import datetime, timedelta, timezone
import boto3
import psycopg2

DB_HOST = os.environ["DB_HOST"]
DB_NAME = os.environ["DB_NAME"]
DB_USER = os.environ["DB_USER"]
DB_PASS = os.environ["DB_PASS"]
S3_BUCKET = os.environ["S3_BUCKET"]
REPLAY_FN = os.environ["REPLAY_LAMBDA_NAME"]

s3 = boto3.client("s3")
lam = boto3.client("lambda")


def count_s3_records(prefix):
    total = 0
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=S3_BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if not key.endswith(".gz"):
                continue
            body = s3.get_object(Bucket=S3_BUCKET, Key=key)["Body"].read()
            text = gzip.decompress(body).decode("utf-8")
            total += sum(1 for line in text.splitlines() if line.strip())
    return total


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    target_day = now - timedelta(hours=1)
    prefix = f"raw/year={target_day:%Y}/month={target_day:%m}/day={target_day:%d}/"

    s3_count = count_s3_records(prefix)

    conn = psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASS, connect_timeout=10
    )
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*) FROM stream_events
            WHERE ingested_at >= date_trunc('day', %s::timestamptz)
              AND ingested_at <  date_trunc('day', %s::timestamptz) + interval '1 day';
            """,
            (target_day.isoformat(), target_day.isoformat()),
        )
        rds_count = cur.fetchone()[0]
    conn.close()

    drift = s3_count - rds_count
    report = {
        "checked_at": now.isoformat(),
        "prefix": prefix,
        "s3_count": s3_count,
        "rds_count": rds_count,
        "drift": drift,
        "auto_replay_triggered": drift > 0,
    }

    report_key = f"reconciliation/year={now:%Y}/month={now:%m}/day={now:%d}/report-{now:%H%M}.json"
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=report_key,
        Body=json.dumps(report, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    if drift > 0:
        lam.invoke(
            FunctionName=REPLAY_FN,
            InvocationType="Event",
            Payload=json.dumps({"prefix": prefix}).encode("utf-8"),
        )

    return report
