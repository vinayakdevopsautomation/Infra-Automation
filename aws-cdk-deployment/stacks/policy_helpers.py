from typing import Dict, List, Optional

from aws_cdk import aws_iam as iam


def parse_principal(spec: str) -> iam.IPrincipal:
    """Converts a compact config principal string into an iam.IPrincipal.

    Supported formats:
      - "*"                       -> iam.AnyPrincipal()
      - "account:111111111111"    -> iam.AccountPrincipal("111111111111")
      - "service:events.amazonaws.com" -> iam.ServicePrincipal("events.amazonaws.com")
      - "arn:aws:iam::..."        -> iam.ArnPrincipal("arn:aws:iam::...")
    """
    spec = spec.strip()
    if spec == "*":
        return iam.AnyPrincipal()
    if spec.startswith("account:"):
        return iam.AccountPrincipal(spec.split(":", 1)[1])
    if spec.startswith("service:"):
        return iam.ServicePrincipal(spec.split(":", 1)[1])
    if spec.startswith("arn:"):
        return iam.ArnPrincipal(spec)
    raise ValueError(f"Unsupported principal specification: '{spec}'")


def build_policy_statement(
    stmt_cfg: dict,
    placeholders: Optional[Dict[str, str]] = None,
) -> iam.PolicyStatement:
    """Builds an aws_iam.PolicyStatement from a JSON dictionary."""
    placeholders = placeholders or {}

    def _substitute(value: str) -> str:
        result = value
        for key, replacement in placeholders.items():
            result = result.replace(f"{{{key}}}", replacement)
        return result

    effect_str = stmt_cfg.get("effect", "ALLOW").upper()
    effect = iam.Effect.ALLOW if effect_str == "ALLOW" else iam.Effect.DENY

    resources: List[str] = [_substitute(r) for r in stmt_cfg.get("resources", [])]
    principals = [parse_principal(p) for p in stmt_cfg.get("principals", [])]

    kwargs = {
        "sid": stmt_cfg.get("sid"),
        "effect": effect,
        "actions": stmt_cfg["actions"],
        "resources": resources,
    }
    if principals:
        kwargs["principals"] = principals
    if stmt_cfg.get("conditions"):
        kwargs["conditions"] = stmt_cfg["conditions"]

    return iam.PolicyStatement(**kwargs)
