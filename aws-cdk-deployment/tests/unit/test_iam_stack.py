import aws_cdk as cdk
from aws_cdk.assertions import Template

from stacks.config_loader import load_service_config
from stacks.iam.iam_stack import IamStack


def test_iam_managed_policies_and_shared_roles():
    app = cdk.App()
    cfg = load_service_config("dev", "iam")
    stack = IamStack(
        app,
        "test-IamStack",
        cfg=cfg,
        env=cdk.Environment(account=cfg["account"], region=cfg["region"]),
    )
    template = Template.from_stack(stack)

    template.resource_count_is(
        "AWS::IAM::ManagedPolicy", len(cfg["iam"]["managed_policies"])
    )
    template.resource_count_is("AWS::IAM::Role", len(cfg["iam"]["roles"]))
    assert "PlatformSsmReadOnly" in stack.managed_policies
    assert "SharedOpsRole" in stack.roles
