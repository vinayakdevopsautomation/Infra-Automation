from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_lambda as lambda_
from constructs import Construct


class EventBridgeStack(Stack):
    """Provisions custom EventBridge bus, scheduled rules, and Lambda targets."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        cfg: dict,
        target_function: lambda_.IFunction,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        env_name = cfg["env_name"]
        eb_cfg = cfg["eventbridge"]
        rule_enabled = eb_cfg.get("rule_enabled", True)

        self.event_bus = events.EventBus(
            self,
            "PlatformEventBus",
            event_bus_name=f"{eb_cfg['event_bus_name']}-{env_name}",
        )

        lambda_target = targets.LambdaFunction(
            target_function,
            max_event_age=Duration.hours(2),
            retry_attempts=2,
        )

        # 1. Scheduled rule (EventBridge schedules run on the default event bus)
        self.schedule_rule = events.Rule(
            self,
            "ScheduledProcessorRule",
            rule_name=f"{cfg['project_name']}-{env_name}-scheduled-trigger",
            description=f"Triggers event processor on schedule ({env_name})",
            enabled=rule_enabled,
            schedule=events.Schedule.expression(eb_cfg["schedule_expression"]),
            targets=[lambda_target],
        )

        # 2. Custom event pattern rule on the custom event bus
        self.domain_event_rule = events.Rule(
            self,
            "DomainEventProcessorRule",
            rule_name=f"{cfg['project_name']}-{env_name}-domain-events",
            description=f"Routes custom platform events to Lambda processor ({env_name})",
            event_bus=self.event_bus,
            enabled=rule_enabled,
            event_pattern=events.EventPattern(
                source=[eb_cfg.get("event_source", "platform.events")],
            ),
            targets=[lambda_target],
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
        CfnOutput(
            self,
            "ScheduledRuleArn",
            value=self.schedule_rule.rule_arn,
            export_name=f"{env_name}-ScheduledRuleArn",
        )
