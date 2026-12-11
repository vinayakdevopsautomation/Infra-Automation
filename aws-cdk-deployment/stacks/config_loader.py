import json
from pathlib import Path

CONFIG_ROOT = Path(__file__).resolve().parents[1] / "config"


def load_common_config(env_name: str) -> dict:
    common_path = CONFIG_ROOT / env_name / "common.json"
    if not common_path.exists():
        raise FileNotFoundError(
            f"Common config not found for environment '{env_name}': {common_path}"
        )
    return json.loads(common_path.read_text(encoding="utf-8"))


def load_service_config(env_name: str, service_name: str) -> dict:
    common = load_common_config(env_name)
    service_path = CONFIG_ROOT / env_name / f"{service_name}.json"
    if not service_path.exists():
        raise FileNotFoundError(
            f"Service config '{service_name}' not found for '{env_name}': {service_path}"
        )
    service_cfg = json.loads(service_path.read_text(encoding="utf-8"))
    return {**common, service_name: service_cfg}
