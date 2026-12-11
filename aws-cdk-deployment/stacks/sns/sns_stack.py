from typing import Dict

from aws_cdk import CfnOutput, RemovalPolicy, Stack
from aws_cdk import aws_kms as kms
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sns_subscriptions as sns_subs
from constructs import Construct


class SnsStack(Stack):
    """Provisions multiple KMS-encrypted SNS topics from config/<env>/sns.json.

    Supports both standard and FIFO topics with stable construct IDs so adding
    new topics does not alter previously deployed topics.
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
        sns_cfg = cfg["sns"]
        retain = cfg.get("retain_stateful_resources", False)
        removal_policy = RemovalPolicy.RETAIN if retain else RemovalPolicy.DESTROY

        self.kms_key = kms.Key(
            self,
            "SnsSharedKmsKey",
            alias=f"alias/{cfg['project_name']}-{env_name}-{sns_cfg.get('kms_key_alias_suffix', 'sns')}",
            description=f"Customer-managed KMS key for {env_name} SNS topics",
            enable_key_rotation=True,
            removal_policy=removal_policy,
        )

        self.topics: Dict[str, sns.Topic] = {}

        for item in sns_cfg["topics"]:
            topic_id = item["id"]
            if topic_id in self.topics:
                raise ValueError(f"Duplicate SNS topic id in config: '{topic_id}'")

            is_fifo = item.get("fifo", False)
            suffix = ".fifo" if is_fifo else ""
            topic_name = f"{item['topic_name']}-{env_name}{suffix}"

            topic = sns.Topic(
                self,
                f"{topic_id}Topic",
                topic_name=topic_name,
                display_name=item.get("display_name", f"{topic_id} ({env_name})"),
                fifo=is_fifo,
                content_based_deduplication=is_fifo,
                master_key=self.kms_key,
                enforce_ssl=True,
            )

            for email in item.get("emails", []):
                cleaned = email.strip()
                if cleaned:
                    topic.add_subscription(sns_subs.EmailSubscription(cleaned))

            self.topics[topic_id] = topic

            CfnOutput(
                self,
                f"{topic_id}TopicArn",
                value=topic.topic_arn,
                export_name=f"{env_name}-{topic_id}-TopicArn",
            )

        CfnOutput(
            self,
            "SnsSharedKmsKeyArn",
            value=self.kms_key.key_arn,
            export_name=f"{env_name}-SnsSharedKmsKeyArn",
        )
