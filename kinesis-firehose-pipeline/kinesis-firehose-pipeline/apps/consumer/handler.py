import base64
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
_conn = None

with open(os.path.join(os.path.dirname(__file__), "schema.json"), "r", encoding="utf-8") as fh:
    EXPECTED_SCHEMA = json.load(fh)


def _type_matches(value, expected_type):
    if expected_type == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "str":
        return isinstance(value, str)
    return True


def detect_schema_drift(data_obj):
    if not isinstance(data_obj, dict):
        return {"new_fields": [], "type_mismatches": {"_root": f"expected dict, got {type(data_obj).__name__}"}}

    new_fields = [k for k in data_obj.keys() if k not in EXPECTED_SCHEMA]
    type_mismatches = {}
    for k, expected in EXPECTED_SCHEMA.items():
        if k in data_obj and not _type_matches(data_obj[k], expected):
            type_mismatches[k] = f"expected {expected}, got {type(data_obj[k]).__name__}"

    if not new_fields and not type_mismatches:
        return None

    return {
        "new_fields": {k: type(data_obj[k]).__name__ for k in new_fields},
        "type_mismatches": type_mismatches,
        "suggested_sql": [
            f"ALTER TABLE stream_events ADD COLUMN IF NOT EXISTS {k} TEXT;"
            for k in new_fields
        ],
    }


def get_conn():
    global _conn
    if _conn is None or _conn.closed:
        _conn = psycopg2.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            connect_timeout=10,
        )
        with _conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS stream_events (
                    event_id TEXT PRIMARY KEY,
                    shard_sequence TEXT,
                    payload JSONB NOT NULL,
                    has_drift BOOLEAN DEFAULT FALSE,
                    ingested_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )
        _conn.commit()
    return _conn


def lambda_handler(event, context):
    conn = get_conn()
    inserted = 0
    quarantined = 0
    now = datetime.now(timezone.utc)

    with conn.cursor() as cur:
        for record in event.get("Records", []):
            raw_bytes = base64.b64decode(record["kinesis"]["data"])
            payload = json.loads(raw_bytes.decode("utf-8").strip())
            event_id = payload.get("event_id", record["eventID"])
            seq = record["kinesis"].get("sequenceNumber", "")

            drift = detect_schema_drift(payload.get("data", {}))
            if drift:
                quarantined += 1
                q_key = f"quarantine/year={now:%Y}/month={now:%m}/day={now:%d}/{event_id}.json"
                s3.put_object(
                    Bucket=S3_BUCKET,
                    Key=q_key,
                    Body=json.dumps({"event": payload, "drift": drift}).encode("utf-8"),
                    ContentType="application/json",
                )

            cur.execute(
                """
                INSERT INTO stream_events (event_id, shard_sequence, payload, has_drift)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING;
                """,
                (event_id, seq, json.dumps(payload), drift is not None),
            )
            inserted += 1

    conn.commit()
    return {"status": "ok", "inserted": inserted, "quarantined": quarantined}
