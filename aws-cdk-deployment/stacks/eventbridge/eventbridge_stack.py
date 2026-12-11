from typing import Dict

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_s3 as s3
from constructs import Construct


class EventBridgeStack(Stack):
    """Provisions custom EventBridge bus and config-driven rules targeting Lambda functions.

    Supports three rule types in config/<env>/eventbridge.json:
      - `schedule`: cron/rate schedule on the default event bus
      - `s3_event`: S3 -> EventBridge -> Lambda trigger (zero circular dependency)
      - `custom_event`: domain event pattern on the custom EventBridge bus
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        cfg: dict,
        functions: Dict[str, lambda_.IFunction],
        buckets: Dict[str, s3.IBucket],
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        env_name = cfg["env_name"]
        project_name = cfg["project_name"]
        eb_cfg = cfg["eventbridge"]

        self.event_bus = events.EventBus(
            self,
            "PlatformEventBus",
            event_bus_name=f"{eb_cfg['event_bus_name']}-{env_name}",
        )

        self.rules: Dict[str, events.Rule] = {}

        for rule_cfg in eb_cfg.get("rules", []):
            rule_id = rule_cfg["id"]
            if rule_id in self.rules:
                raise ValueError(f"Duplicate EventBridge rule id: '{rule_id}'")

            target_fn = functions[rule_cfg["target_function_id"]]
            lambda_target = targets.LambdaFunction(
                target_fn,
                max_event_age=Duration.hours(2),
                retry_attempts=rule_cfg.get("retry_attempts", 2),
            )

            rule_type = rule_cfg["type"]
            common_rule_kwargs = {
                "rule_name": f"{project_name}-{env_name}-{rule_cfg['rule_name_suffix']}",
                "description": rule_cfg.get("description", f"{rule_id} ({env_name})"),
                "enabled": rule_cfg.get("enabled", True),
                "targets": [lambda_target],
            }

            if rule_type == "schedule":
                rule = events.Rule(
                    self,
                    f"{rule_id}Rule",
                    schedule=events.Schedule.expression(rule_cfg["schedule_expression"]),
                    **common_rule_kwargs,
                )
            elif rule_type == "s3_event":
                bucket = buckets[rule_cfg["bucket_id"]]
                detail = {"bucket": {"name": [bucket.bucket_name]}}
                if rule_cfg.get("object_key_prefix"):
                    detail["object"] = {
                        "key": [{"prefix": rule_cfg["object_key_prefix"]}]
                    }
                rule = events.Rule(
                    self,
                    f"{rule_id}Rule",
                    event_pattern=events.EventPattern(
                        source=["aws.s3"],
                        detail_type=rule_cfg.get("detail_types", ["Object Created"]),
                        detail=detail,
                    ),
                    **common_rule_kwargs,
                )
            elif rule_type == "custom_event":
                rule = events.Rule(
                    self,
                    f"{rule_id}Rule",
                    event_bus=self.event_bus,
                    event_pattern=events.EventPattern(
                        source=rule_cfg["event_sources"],
                        detail_type=rule_cfg.get("detail_types"),
                    ),
                    **common_rule_kwargs,
                )
            else:
                raise ValueError(f"Unsupported EventBridge rule type: '{rule_type}'")

            self.rules[rule_id] = rule

            CfnOutput(
                self,
                f"{rule_id}RuleArn",
                value=rule.rule_arn,
                export_name=f"{env_name}-{rule_id}-RuleArn",
            )

        CfnOutput(
            self,
            "EventBusName",
            value=self.event_bus.event_bus_name,
            export_name=f"{env_name}-EventBusName",
        )
        CfnOutput(
            self,
            "EventBusArn",
            value=self.event_bus.event_bus_arn,
            export_name=f"{env_name}-EventBusArn",
        )
