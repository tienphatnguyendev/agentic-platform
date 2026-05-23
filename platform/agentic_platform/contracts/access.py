from dataclasses import dataclass

from agentic_platform.contracts.enums import Environment, RiskLevel
from agentic_platform.contracts.namespace import validate_namespace


@dataclass(frozen=True)
class AccessTuple:
    actor_id: str
    app_namespace: str
    environment: Environment
    asset_namespace: str
    action: str
    risk_level: RiskLevel
    policy_version: str

    def __post_init__(self) -> None:
        validate_namespace(self.app_namespace)
        validate_namespace(self.asset_namespace)
        if not self.actor_id:
            raise ValueError("actor_id is required")
        if not self.policy_version:
            raise ValueError("policy_version is required")

    def key(self) -> str:
        return "|".join(
            [
                self.actor_id,
                self.app_namespace,
                self.environment.value,
                self.asset_namespace,
                self.action,
                self.risk_level.value,
                self.policy_version,
            ]
        )
