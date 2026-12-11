import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from stacks.config_loader import load_service_config
from stacks.iam.iam_stack import IamStack
from stacks.lambda_fn.lambda_stack import LambdaStack
from stacks.s3.s3_stack import S3Stack
from stacks.sns.sns_stack import SnsStack


def test_lambda_wired_to_configured_buckets_and_topics():
    app = cdk.App()
    iam_cfg = load_service_config("dev", "iam")
    s3_cfg = load_service_config("dev", "s3")
    sns_cfg = load_service_config("dev", "sns")
    lambda_cfg = load_service_config("dev", "lambda")
    aws_env = cdk.Environment(account=iam_cfg["account"], region=iam_cfg["region"])

    iam_stack = IamStack(app, "test-IamStack", cfg=iam_cfg, env=aws_env)
    s3_stack = S3Stack(app, "test-S3Stack", cfg=s3_cfg, env=aws_env)
    sns_stack = SnsStack(app, "test-SnsStack", cfg=sns_cfg, env=aws_env)

    lambda_stack = LambdaStack(
        app,
        "test-LambdaStack",
        cfg=lambda_cfg,
        execution_roles=iam_stack.roles,
        buckets=s3_stack.buckets,
        topics=sns_stack.topics,
        sns_kms_key=sns_stack.kms_key,
        env=aws_env,
    )

    template = Template.from_stack(lambda_stack)
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "handler.lambda_handler",
            "Runtime": "python3.13",
            "MemorySize": lambda_cfg["lambda"]["memory_size"],
            "Timeout": lambda_cfg["lambda"]["timeout_seconds"],
            "Environment": {
                "Variables": Match.object_like(
                    {
                        "ENV_NAME": "dev",
                        "LOG_LEVEL": "DEBUG",
                    }
                )
            },
        },
    )
