import os
from datetime import datetime, timedelta, timezone
import boto3

STREAM_NAME = os.environ["KINESIS_STREAM_NAME"]
RDS_IDENTIFIER = os.environ["RDS_IDENTIFIER"]
IDLE_HOURS = int(os.environ.get("IDLE_HOURS", "2"))

cw = boto3.client("cloudwatch")
rds = boto3.client("rds")


def lambda_handler(event, context):
    """
    Supports explicit {"action": "start" | "stop"} or automatic idle check.
    """
    action = event.get("action", "auto")
    db = rds.describe_db_instances(DBInstanceIdentifier=RDS_IDENTIFIER)["DBInstances"][0]
    status = db["DBInstanceStatus"]

    if action == "start":
        if status == "stopped":
            rds.start_db_instance(DBInstanceIdentifier=RDS_IDENTIFIER)
            return {"action": "started", "previous_status": status}
        return {"action": "noop", "status": status}

    if action == "stop":
        if status == "available":
            rds.stop_db_instance(DBInstanceIdentifier=RDS_IDENTIFIER)
            return {"action": "stopped", "previous_status": status}
        return {"action": "noop", "status": status}

    # Auto idle detection via CloudWatch IncomingRecords
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=IDLE_HOURS)
    metrics = cw.get_metric_statistics(
        Namespace="AWS/Kinesis",
        MetricName="IncomingRecords",
        Dimensions=[{"Name": "StreamName", "Value": STREAM_NAME}],
        StartTime=start,
        EndTime=end,
        Period=IDLE_HOURS * 3600,
        Statistics=["Sum"],
    )

    total_records = sum(dp["Sum"] for dp in metrics.get("Datapoints", []))
    if total_records == 0 and status == "available":
        rds.stop_db_instance(DBInstanceIdentifier=RDS_IDENTIFIER)
        return {"action": "auto_stopped_idle", "idle_hours": IDLE_HOURS, "incoming_records": 0}

    return {"action": "kept_running", "status": status, "incoming_records": total_records}
