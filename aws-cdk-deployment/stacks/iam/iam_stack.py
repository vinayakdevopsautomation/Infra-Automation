from typing import Dict

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_iam as iam
from constructs import Construct

from stacks.policy_helpers import build_policy_statement


class IamStack(Stack):
    """Provisions shared customer-managed policies and shared IAM roles.

    Dedicated Lambda execution roles and service-specific least-privilege policies
    live inside LambdaStack so `--exclusively` Lambda deployments remain 100% self-contained.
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
        iam_cfg = cfg["iam"]

        self.managed_policies: Dict[str, iam.ManagedPolicy] = {}
        self.roles: Dict[str, iam.Role] = {}

        # 1. Shared Customer-Managed Policies
        for pol_cfg in iam_cfg.get("managed_policies", []):
            pol_id = pol_cfg["id"]
            if pol_id in self.managed_policies:
                raise ValueError(f"Duplicate IAM managed policy id: '{pol_id}'")

            statements = [
                build_policy_statement(stmt) for stmt in pol_cfg.get("statements", [])
            ]

            managed_policy = iam.ManagedPolicy(
                self,
                pol_id,
                managed_policy_name=f"{project_name}-{env_name}-{pol_cfg['policy_name_suffix']}",
                description=pol_cfg.get("description", f"{pol_id} ({env_name})"),
                statements=statements,
            )
            self.managed_policies[pol_id] = managed_policy

            CfnOutput(
                self,
                f"{pol_id}Arn",
                value=managed_policy.managed_policy_arn,
                export_name=f"{env_name}-{pol_id}-Arn",
            )

        # 2. Shared IAM Roles
        for role_cfg in iam_cfg.get("roles", []):
            role_id = role_cfg["id"]
            if role_id in self.roles:
                raise ValueError(f"Duplicate IAM role id: '{role_id}'")

            attached_managed = [
                iam.ManagedPolicy.from_aws_managed_policy_name(name)
                for name in role_cfg.get("aws_managed_policies", [])
            ]
            for custom_pol_id in role_cfg.get("custom_managed_policy_ids", []):
                attached_managed.append(self.managed_policies[custom_pol_id])

            inline_docs = {}
            for inline_name, stmt_list in role_cfg.get("inline_policies", {}).items():
                inline_docs[inline_name] = iam.PolicyDocument(
                    statements=[build_policy_statement(s) for s in stmt_list]
                )

            permissions_boundary = None
            if role_cfg.get("permissions_boundary_arn"):
                permissions_boundary = iam.ManagedPolicy.from_managed_policy_arn(
                    self,
                    f"{role_id}Boundary",
                    role_cfg["permissions_boundary_arn"],
                )

            role = iam.Role(
                self,
                role_id,
                role_name=f"{project_name}-{env_name}-{role_cfg['role_name_suffix']}",
                description=f"Shared IAM role {role_id} for {project_name} ({env_name})",
                assumed_by=iam.ServicePrincipal(role_cfg["service_principal"]),
                managed_policies=attached_managed,
                inline_policies=inline_docs or None,
                permissions_boundary=permissions_boundary,
            )

            self.roles[role_id] = role

            CfnOutput(
                self,
                f"{role_id}Arn",
                value=role.role_arn,
                export_name=f"{env_name}-{role_id}-Arn",
            )
