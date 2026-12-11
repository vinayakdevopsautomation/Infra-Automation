import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from stacks.config_loader import load_service_config
from stacks.sns.sns_stack import SnsStack


def test_sns_topics_kms_and_custom_topic_policies():
    app = cdk.App()
    cfg = load_service_config("dev", "sns")
    stack = SnsStack(
        app,
        "test-SnsStack",
        cfg=cfg,
        env=cdk.Environment(account=cfg["account"], region=cfg["region"]),
    )
    template = Template.from_stack(stack)

    template.resource_count_is("AWS::SNS::Topic", len(cfg["sns"]["topics"]))
    template.resource_count_is("AWS::KMS::Key", 1)
    template.has_resource_properties(
        "AWS::SNS::Topic",
        {
            "TopicName": "platform-order-events-dev.fifo",
            "FifoTopic": True,
            "ContentBasedDeduplication": True,
        },
    )
    template.has_resource_properties(
        "AWS::SNS::TopicPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Sid": "AllowEventBridgePublish",
                                "Effect": "Allow",
                                "Action": "sns:Publish",
                            }
                        )
                    ]
                )
            }
        },
    )
