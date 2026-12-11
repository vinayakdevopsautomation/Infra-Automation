import copy

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from stacks.config_loader import load_service_config
from stacks.s3.s3_stack import S3Stack


def test_s3_buckets_policies_and_eventbridge_configuration():
    app = cdk.App()
    cfg = load_service_config("dev", "s3")
    stack = S3Stack(
        app,
        "test-S3Stack",
        cfg=cfg,
        env=cdk.Environment(account=cfg["account"], region=cfg["region"]),
    )
    template = Template.from_stack(stack)

    template.resource_count_is("AWS::S3::Bucket", len(cfg["s3"]["buckets"]))
    # Each bucket has an SSL-enforced BucketPolicy + any custom policy statements
    template.resource_count_is("AWS::S3::BucketPolicy", len(cfg["s3"]["buckets"]))

    # Verify custom DenyUnencryptedObjectUploads statement exists on RawEvents bucket policy
    template.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Sid": "DenyUnencryptedObjectUploads",
                                "Effect": "Deny",
                                "Action": "s3:PutObject",
                            }
                        )
                    ]
                )
            }
        },
    )

    # Verify EventBridge notification is enabled on RawEvents bucket
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "NotificationConfiguration": {
                "EventBridgeConfiguration": {"EventBridgeEnabled": True}
            }
        },
    )


def test_appending_new_bucket_does_not_alter_existing_bucket_logical_ids():
    base_cfg = load_service_config("dev", "s3")
    updated_cfg = copy.deepcopy(base_cfg)
    updated_cfg["s3"]["buckets"].append(
        {
            "id": "AnalyticsArchive",
            "name_prefix": "cdk-platform-analytics-archive",
            "versioned": True,
            "event_bridge_enabled": False,
            "transition_to_ia_days": 30,
            "noncurrent_expiration_days": 90,
            "policy_statements": [],
        }
    )

    aws_env = cdk.Environment(account=base_cfg["account"], region=base_cfg["region"])

    app1 = cdk.App()
    s1 = S3Stack(app1, "dev-S3Stack", cfg=base_cfg, env=aws_env)
    buckets_before = Template.from_stack(s1).find_resources("AWS::S3::Bucket")

    app2 = cdk.App()
    s2 = S3Stack(app2, "dev-S3Stack", cfg=updated_cfg, env=aws_env)
    buckets_after = Template.from_stack(s2).find_resources("AWS::S3::Bucket")

    assert len(buckets_after) == len(buckets_before) + 1
    for logical_id, resource_def in buckets_before.items():
        assert logical_id in buckets_after
        assert buckets_after[logical_id] == resource_def
