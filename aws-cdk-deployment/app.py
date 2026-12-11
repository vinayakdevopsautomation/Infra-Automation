#!/usr/bin/env python3
import aws_cdk as cdk

from stacks.config_loader import load_common_config, load_service_config
from stacks.eventbridge.eventbridge_stack import EventBridgeStack
from stacks.iam.iam_stack import IamStack
from stacks.lambda_fn.lambda_stack import LambdaStack
from stacks.s3.s3_stack import S3Stack
from stacks.sns.sns_stack import SnsStack


def main() -> None:
    app = cdk.App()

    env_name = app.node.try_get_context("env") or "dev"
    common_cfg = load_common_config(env_name)

    aws_env = cdk.Environment(
        account=common_cfg["account"],
        region=common_cfg["region"],
    )

    # Apply standard environment tags across all stacks
    for key, value in common_cfg.get("tags", {}).items():
        cdk.Tags.of(app).add(key, value)

    # 1. Core independent stacks (each reads only common.json + its own service JSON)
    iam_stack = IamStack(
        app,
        f"{env_name}-IamStack",
        cfg=load_service_config(env_name, "iam"),
        env=aws_env,
    )

    s3_stack = S3Stack(
        app,
        f"{env_name}-S3Stack",
        cfg=load_service_config(env_name, "s3"),
        env=aws_env,
    )

    sns_stack = SnsStack(
        app,
        f"{env_name}-SnsStack",
        cfg=load_service_config(env_name, "sns"),
        env=aws_env,
    )

    # 2. Compute stack wired to specific buckets/topics defined in config/<env>/lambda.json
    lambda_stack = LambdaStack(
        app,
        f"{env_name}-LambdaStack",
        cfg=load_service_config(env_name, "lambda"),
        execution_roles=iam_stack.roles,
        buckets=s3_stack.buckets,
        topics=sns_stack.topics,
        sns_kms_key=sns_stack.kms_key,
        env=aws_env,
    )

    # 3. Eventing stack targeting the Lambda function
    EventBridgeStack(
        app,
        f"{env_name}-EventBridgeStack",
        cfg=load_service_config(env_name, "eventbridge"),
        target_function=lambda_stack.processor_fn,
        env=aws_env,
    )

    app.synth()


if __name__ == "__main__":
    main()
