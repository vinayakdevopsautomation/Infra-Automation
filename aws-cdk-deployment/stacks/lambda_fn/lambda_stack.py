from pathlib import Path
from typing import Dict, List, Optional

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as event_sources
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sns as sns
from constructs import Construct

from stacks.policy_helpers import build_policy_statement

RETENTION_MAP = {
    7: logs.RetentionDays.ONE_WEEK,
    14: logs.RetentionDays.TWO_WEEKS,
    30: logs.RetentionDays.ONE_MONTH,
    90: logs.RetentionDays.THREE_MONTHS,
    365: logs.RetentionDays.ONE_YEAR,
}

RUNTIME_MAP = {
    "python3.12": lambda_.Runtime.PYTHON_3_12,
    "python3.13": lambda_.Runtime.PYTHON_3_13,
    "python3.14": lambda_.Runtime.PYTHON_3_14,
}


class LambdaStack(Stack):
    """Provisions multiple Lambda functions with self-contained IAM roles, policies, and triggers.

    All function-specific IAM policies are synthesized directly inside LambdaStack
    (never mutating IamStack, S3Stack, or SnsStack), so `--exclusively` deployments
    update code, environment variables, IAM permissions, and SNS triggers together
    without CloudFormation circular dependencies.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        cfg: dict,
        shared_roles: Dict[str, iam.IRole],
        shared_managed_policies: Dict[str, iam.IManagedPolicy],
        buckets: Dict[str, s3.IBucket],
        topics: Dict[str, sns.ITopic],
        sns_kms_key: Optional[kms.IKey] = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        env_name = cfg["env_name"]
        project_name = cfg["project_name"]
        retain = cfg.get("retain_stateful_resources", False)
        removal_policy = RemovalPolicy.RETAIN if retain else RemovalPolicy.DESTROY
        handlers_root = Path(__file__).resolve().parents[2] / "src" / "lambda_handlers"

        self.functions: Dict[str, lambda_.Function] = {}
        self.roles: Dict[str, iam.IRole] = {}

        for fn_cfg in cfg["lambda"]["functions"]:
            fn_id = fn_cfg["id"]
            if fn_id in self.functions:
                raise ValueError(f"Duplicate Lambda function id in config: '{fn_id}'")

            function_name = f"{project_name}-{env_name}-{fn_cfg['function_name']}"

            # 1. Execution Role (dedicated in LambdaStack by default, or shared from IamStack)
            if fn_cfg.get("create_dedicated_role", True):
                managed_policies: List[iam.IManagedPolicy] = [
                    iam.ManagedPolicy.from_aws_managed_policy_name(
                        "service-role/AWSLambdaBasicExecutionRole"
                    )
                ]
                for pol_id in fn_cfg.get("shared_managed_policy_ids", []):
                    managed_policies.append(shared_managed_policies[pol_id])

                role: iam.IRole = iam.Role(
                    self,
                    f"{fn_id}ExecutionRole",
                    role_name=f"{function_name}-exec-role",
                    description=f"Dedicated execution role for {function_name}",
                    assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
                    managed_policies=managed_policies,
                )
            else:
                role = shared_roles[fn_cfg["shared_role_id"]]

            self.roles[fn_id] = role

            # 2. Build self-contained least-privilege IAM policy scoped inside LambdaStack
            policy_statements: List[iam.PolicyStatement] = []

            for bucket_id in fn_cfg.get("s3_read_bucket_ids", []):
                bucket = buckets[bucket_id]
                policy_statements.append(
                    iam.PolicyStatement(
                        sid=f"S3Read{bucket_id}",
                        actions=["s3:GetObject*", "s3:GetBucket*", "s3:List*"],
                        resources=[bucket.bucket_arn, bucket.arn_for_objects("*")],
                    )
                )

            for bucket_id in fn_cfg.get("s3_read_write_bucket_ids", []):
                bucket = buckets[bucket_id]
                policy_statements.append(
                    iam.PolicyStatement(
                        sid=f"S3ReadWrite{bucket_id}",
                        actions=[
                            "s3:GetObject*",
                            "s3:GetBucket*",
                            "s3:List*",
                            "s3:PutObject",
                            "s3:PutObjectLegalHold",
                            "s3:PutObjectRetention",
                            "s3:PutObjectTagging",
                            "s3:DeleteObject*",
                            "s3:Abort*",
                        ],
                        resources=[bucket.bucket_arn, bucket.arn_for_objects("*")],
                    )
                )

            publish_topic_ids = fn_cfg.get("sns_publish_topic_ids", [])
            if publish_topic_ids:
                policy_statements.append(
                    iam.PolicyStatement(
                        sid="SnsPublishAccess",
                        actions=["sns:Publish"],
                        resources=[topics[tid].topic_arn for tid in publish_topic_ids],
                    )
                )
                # Same-account IAM grant for the SNS KMS key (avoids mutating SnsStack key policy)
                if sns_kms_key is not None:
                    policy_statements.append(
                        iam.PolicyStatement(
                            sid="SnsKmsEncryptDecrypt",
                            actions=["kms:Decrypt", "kms:GenerateDataKey*"],
                            resources=[sns_kms_key.key_arn],
                        )
                    )

            for custom_stmt in fn_cfg.get("custom_policy_statements", []):
                policy_statements.append(build_policy_statement(custom_stmt))

            if policy_statements:
                fn_policy = iam.Policy(
                    self,
                    f"{fn_id}AccessPolicy",
                    policy_name=f"{function_name}-access-policy",
                    statements=policy_statements,
                )
                fn_policy.attach_to_role(role)

            # 3. CloudWatch Log Group
            retention_days = RETENTION_MAP.get(
                fn_cfg.get("log_retention_days", 14),
                logs.RetentionDays.TWO_WEEKS,
            )
            log_group = logs.LogGroup(
                self,
                f"{fn_id}LogGroup",
                log_group_name=f"/aws/lambda/{function_name}",
                retention=retention_days,
                removal_policy=removal_policy,
            )

            # 4. Environment Variables (resolved from bucket/topic IDs)
            env_vars = {
                "ENV_NAME": env_name,
                "LOG_LEVEL": fn_cfg.get("log_level", "INFO"),
            }
            for var_name, bucket_id in fn_cfg.get("env_buckets", {}).items():
                env_vars[var_name] = buckets[bucket_id].bucket_name
            for var_name, topic_id in fn_cfg.get("env_topics", {}).items():
                env_vars[var_name] = topics[topic_id].topic_arn
            for var_name, value in fn_cfg.get("extra_env", {}).items():
                env_vars[var_name] = str(value)

            # 5. Lambda Function
            runtime_key = fn_cfg.get("runtime", "python3.13")
            runtime = RUNTIME_MAP.get(runtime_key, lambda_.Runtime.PYTHON_3_13)

            fn = lambda_.Function(
                self,
                f"{fn_id}Function",
                function_name=function_name,
                description=fn_cfg.get("description", f"{fn_id} ({env_name})"),
                runtime=runtime,
                handler=fn_cfg.get("handler", "handler.lambda_handler"),
                code=lambda_.Code.from_asset(str(handlers_root / fn_cfg["code_dir"])),
                role=role,
                memory_size=fn_cfg.get("memory_size", 256),
                timeout=Duration.seconds(fn_cfg.get("timeout_seconds", 30)),
                log_group=log_group,
                environment=env_vars,
            )

            # 6. Direct SNS Triggers (creates SNS subscription + Lambda invoke permission in LambdaStack)
            for topic_id in fn_cfg.get("sns_trigger_topic_ids", []):
                fn.add_event_source(event_sources.SnsEventSource(topics[topic_id]))

            self.functions[fn_id] = fn

            CfnOutput(
                self,
                f"{fn_id}FunctionName",
                value=fn.function_name,
                export_name=f"{env_name}-{fn_id}-FunctionName",
            )
            CfnOutput(
                self,
                f"{fn_id}FunctionArn",
                value=fn.function_arn,
                export_name=f"{env_name}-{fn_id}-FunctionArn",
            )
