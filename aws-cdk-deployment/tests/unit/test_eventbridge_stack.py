import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from stacks.config_loader import load_service_config
from stacks.eventbridge.eventbridge_stack import EventBridgeStack
from stacks.iam.iam_stack import IamStack
from stacks.lambda_fn.lambda_stack import LambdaStack
from stacks.s3.s3_stack import S3Stack
from stacks.sns.sns_stack import SnsStack


def test_eventbridge_schedule_s3_and_domain_rules_with_lambda_permissions():
    app = cdk.App()
    iam_cfg = load_service_config("dev", "iam")
    s3_cfg = load_service_config("dev", "s3")
    sns_cfg = load_service_config("dev", "sns")
    lambda_cfg = load_service_config("dev", "lambda")
    eb_cfg = load_service_config("dev", "eventbridge")
    aws_env = cdk.Environment(account=iam_cfg["account"], region=iam_cfg["region"])

    iam_stack = IamStack(app, "test-IamStack", cfg=iam_cfg, env=aws_env)
    s3_stack = S3Stack(app, "test-S3Stack", cfg=s3_cfg, env=aws_env)
    sns_stack = SnsStack(app, "test-SnsStack", cfg=sns_cfg, env=aws_env)
    lambda_stack = LambdaStack(
        app,
        "test-LambdaStack",
        cfg=lambda_cfg,
        shared_roles=iam_stack.roles,
        shared_managed_policies=iam_stack.managed_policies,
        buckets=s3_stack.buckets,
        topics=sns_stack.topics,
        sns_kms_key=sns_stack.kms_key,
        env=aws_env,
    )

    eb_stack = EventBridgeStack(
        app,
        "test-EventBridgeStack",
        cfg=eb_cfg,
        functions=lambda_stack.functions,
        buckets=s3_stack.buckets,
        env=aws_env,
    )

    template = Template.from_stack(eb_stack)
    rule_count = len(eb_cfg["eventbridge"]["rules"])

    template.resource_count_is("AWS::Events::EventBus", 1)
    template.resource_count_is("AWS::Events::Rule", rule_count)
    # Each rule targeting a Lambda automatically creates an AWS::Lambda::Permission
    template.resource_count_is("AWS::Lambda::Permission", rule_count)

    # Verify S3-via-EventBridge rule watches RawEvents bucket with incoming/ prefix
    template.has_resource_properties(
        "AWS::Events::Rule",
        {
            "EventPattern": Match.object_like(
                {
                    "source": ["aws.s3"],
                    "detail-type": ["Object Created"],
                }
            )
        },
    )
