from typing import Dict

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct


class IamStack(Stack):
    """Provisions IAM execution roles defined in config/<env>/iam.json.

    Resource-specific grants (S3, SNS, KMS) are attached in consumer stacks
    to prevent CloudFormation circular dependencies.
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
        project_name = cfg["project_name"]
        self.roles: Dict[str, iam.Role] = {}

        for item in cfg["iam"]["roles"]:
            role_id = item["id"]
            if role_id in self.roles:
                raise ValueError(f"Duplicate IAM role id in config: '{role_id}'")

            managed_policies = [
                iam.ManagedPolicy.from_aws_managed_policy_name(policy_name)
                for policy_name in item.get("managed_policies", [])
            ]

            role = iam.Role(
                self,
                role_id,
                role_name=f"{project_name}-{env_name}-{item['role_name_suffix']}",
                description=f"Execution role {role_id} for {project_name} ({env_name})",
                assumed_by=iam.ServicePrincipal(item["service_principal"]),
                managed_policies=managed_policies,
            )

            self.roles[role_id] = role

            CfnOutput(
                self,
                f"{role_id}Arn",
                value=role.role_arn,
                export_name=f"{env_name}-{role_id}-Arn",
            )
