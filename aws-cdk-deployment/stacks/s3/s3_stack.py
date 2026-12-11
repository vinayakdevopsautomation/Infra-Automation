from typing import Dict

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_s3 as s3
from constructs import Construct


class S3Stack(Stack):
    """Provisions multiple encrypted S3 buckets from config/<env>/s3.json.

    Each bucket uses its permanent `id` from JSON as the CDK construct ID so
    appending new buckets never modifies or replaces previously deployed buckets.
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

            bucket = s3.Bucket(
                self,
                f"{bucket_id}Bucket",
                bucket_name=bucket_name,
                versioned=item.get("versioned", True),
                encryption=s3.BucketEncryption.S3_MANAGED,
                enforce_ssl=True,
                block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
                lifecycle_rules=lifecycle_rules,
                removal_policy=removal_policy,
                auto_delete_objects=not retain,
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
