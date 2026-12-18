import base64
import json
import os
import psycopg2

DB_HOST = os.environ["DB_HOST"]
DB_NAME = os.environ["DB_NAME"]
DB_USER = os.environ["DB_USER"]
DB_PASS = os.environ["DB_PASS"]

_conn = None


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
                    ingested_at TIMESTAMPTZ DEFAULT NOW()
                );
                """
            )
        _conn.commit()
    return _conn


def lambda_handler(event, context):
    conn = get_conn()
    inserted = 0

    with conn.cursor() as cur:
        for record in event.get("Records", []):
            raw_bytes = base64.b64decode(record["kinesis"]["data"])
            payload = json.loads(raw_bytes.decode("utf-8").strip())
            event_id = payload.get("event_id", record["eventID"])
            seq = record["kinesis"].get("sequenceNumber", "")

            cur.execute(
                """
                INSERT INTO stream_events (event_id, shard_sequence, payload)
                VALUES (%s, %s, %s)
                ON CONFLICT (event_id) DO NOTHING;
                """,
                (event_id, seq, json.dumps(payload)),
            )
            inserted += 1

    conn.commit()
    return {"status": "ok", "inserted": inserted}
