from typing import Dict

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_s3 as s3
from constructs import Construct

from stacks.policy_helpers import build_policy_statement

HTTP_METHODS_MAP = {
    "GET": s3.HttpMethods.GET,
    "PUT": s3.HttpMethods.PUT,
    "POST": s3.HttpMethods.POST,
    "DELETE": s3.HttpMethods.DELETE,
    "HEAD": s3.HttpMethods.HEAD,
}


class S3Stack(Stack):
    """Provisions multiple encrypted S3 buckets, custom bucket policies, and EventBridge integration.

    Each bucket uses its permanent `id` from config/<env>/s3.json as its CDK construct ID
    so appending new buckets never alters or replaces previously deployed buckets.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        cfg: dict,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        env_name = cfg["env_name"]
        default_retain = cfg.get("retain_stateful_resources", False)
        self.buckets: Dict[str, s3.Bucket] = {}

        for item in cfg["s3"]["buckets"]:
            bucket_id = item["id"]
            if bucket_id in self.buckets:
                raise ValueError(f"Duplicate S3 bucket id in config: '{bucket_id}'")

            retain = item.get("retain", default_retain)
            removal_policy = RemovalPolicy.RETAIN if retain else RemovalPolicy.DESTROY
            bucket_name = (
                f"{item['name_prefix']}-{env_name}-{cfg['account']}-{cfg['region']}"
            )

            lifecycle_rules = [
                s3.LifecycleRule(
                    id=f"{bucket_id}Lifecycle",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(
                                item.get("transition_to_ia_days", 30)
                            ),
                        )
                    ],
                    noncurrent_version_expiration=Duration.days(
                        item.get("noncurrent_expiration_days", 90)
                    ),
                )
            ]

            cors_rules = []
            for cors_cfg in item.get("cors", []):
                cors_rules.append(
                    s3.CorsRule(
                        allowed_methods=[
                            HTTP_METHODS_MAP[m.upper()]
                            for m in cors_cfg["allowed_methods"]
                        ],
                        allowed_origins=cors_cfg["allowed_origins"],
                        allowed_headers=cors_cfg.get("allowed_headers", ["*"]),
                        exposed_headers=cors_cfg.get("exposed_headers", []),
                        max_age=cors_cfg.get("max_age", 3000),
                    )
                )

            bucket = s3.Bucket(
                self,
                f"{bucket_id}Bucket",
                bucket_name=bucket_name,
                versioned=item.get("versioned", True),
                encryption=s3.BucketEncryption.S3_MANAGED,
                enforce_ssl=True,
                block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
                event_bridge_enabled=item.get("event_bridge_enabled", False),
                lifecycle_rules=lifecycle_rules,
                cors=cors_rules or None,
                removal_policy=removal_policy,
                auto_delete_objects=not retain,
            )

            # Attach config-driven custom S3 bucket policy statements
            placeholders = {"bucket_arn": bucket.bucket_arn}
            for stmt_cfg in item.get("policy_statements", []):
                bucket.add_to_resource_policy(
                    build_policy_statement(stmt_cfg, placeholders=placeholders)
                )

            self.buckets[bucket_id] = bucket

            CfnOutput(
                self,
                f"{bucket_id}BucketName",
                value=bucket.bucket_name,
                export_name=f"{env_name}-{bucket_id}-BucketName",
            )
            CfnOutput(
                self,
                f"{bucket_id}BucketArn",
                value=bucket.bucket_arn,
                export_name=f"{env_name}-{bucket_id}-BucketArn",
            )
