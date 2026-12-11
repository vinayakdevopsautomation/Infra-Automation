from pathlib import Path
from typing import Dict, Optional

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sns as sns
from constructs import Construct

RETENTION_MAP = {
    7: logs.RetentionDays.ONE_WEEK,
    14: logs.RetentionDays.TWO_WEEKS,
    30: logs.RetentionDays.ONE_MONTH,
    90: logs.RetentionDays.THREE_MONTHS,
    365: logs.RetentionDays.ONE_YEAR,
}


class LambdaStack(Stack):
    """Provisions Lambda compute and wires least-privilege grants to configured S3/SNS resources."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        cfg: dict,
        execution_roles: Dict[str, iam.IRole],
        buckets: Dict[str, s3.IBucket],
        topics: Dict[str, sns.ITopic],
        sns_kms_key: Optional[kms.IKey] = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        env_name = cfg["env_name"]
        lambda_cfg = cfg["lambda"]
        retain = cfg.get("retain_stateful_resources", False)
        removal_policy = RemovalPolicy.RETAIN if retain else RemovalPolicy.DESTROY

        execution_role = execution_roles[lambda_cfg["role_id"]]
        primary_bucket = buckets[lambda_cfg["primary_bucket_id"]]
        primary_topic = topics[lambda_cfg["primary_topic_id"]]

        handler_dir = (
            Path(__file__).resolve().parents[2]
            / "src"
            / "lambda_handlers"
            / "event_processor"
        )

        function_name = f"{cfg['project_name']}-{env_name}-{lambda_cfg['function_name']}"
        retention_days = RETENTION_MAP.get(
            lambda_cfg.get("log_retention_days", 14),
            logs.RetentionDays.TWO_WEEKS,
        )

        log_group = logs.LogGroup(
            self,
            "EventProcessorLogGroup",
            log_group_name=f"/aws/lambda/{function_name}",
            retention=retention_days,
            removal_policy=removal_policy,
        )

        self.processor_fn = lambda_.Function(
            self,
            "EventProcessorFunction",
            function_name=function_name,
            description=f"Processes EventBridge payloads, persists to S3, and notifies SNS ({env_name})",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset(str(handler_dir)),
            role=execution_role,
            memory_size=lambda_cfg.get("memory_size", 256),
            timeout=Duration.seconds(lambda_cfg.get("timeout_seconds", 30)),
            log_group=log_group,
            environment={
                "ENV_NAME": env_name,
                "BUCKET_NAME": primary_bucket.bucket_name,
                "SNS_TOPIC_ARN": primary_topic.topic_arn,
                "LOG_LEVEL": lambda_cfg.get("log_level", "INFO"),
            },
        )

        # Grant least-privilege access only to the buckets/topics listed in lambda.json
        for bucket_id in lambda_cfg.get("grant_read_write_bucket_ids", []):
            buckets[bucket_id].grant_read_write(execution_role)

        for topic_id in lambda_cfg.get("grant_publish_topic_ids", []):
            topics[topic_id].grant_publish(execution_role)

        if sns_kms_key is not None and lambda_cfg.get("grant_publish_topic_ids"):
            sns_kms_key.grant_encrypt_decrypt(execution_role)

        CfnOutput(
            self,
            "EventProcessorFunctionName",
            value=self.processor_fn.function_name,
            export_name=f"{env_name}-EventProcessorFunctionName",
        )
        CfnOutput(
            self,
            "EventProcessorFunctionArn",
            value=self.processor_fn.function_arn,
            export_name=f"{env_name}-EventProcessorFunctionArn",
        )
