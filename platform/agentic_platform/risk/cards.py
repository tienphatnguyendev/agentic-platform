from dataclasses import dataclass
from typing import Tuple

from agentic_platform.contracts.enums import RiskLevel
from agentic_platform.contracts.namespace import validate_namespace
from agentic_platform.risk.redaction import RedactionStrategy


@dataclass(frozen=True)
class SensitiveDataDeclaration:
    kind: str
    redaction_strategy: RedactionStrategy
    allow_in_audit_metadata: bool = False
    allow_in_mlflow_traces: bool = False
    allow_in_dashboard_metrics: bool = False
    allow_in_evaluation_exports: bool = False


@dataclass(frozen=True)
class RiskCard:
    asset_namespace: str
    risk_level: RiskLevel
    owner_actor_ids: Tuple[str, ...]
    human_review_required: bool
    sensitive_data: Tuple[SensitiveDataDeclaration, ...] = ()

    def __post_init__(self) -> None:
        validate_namespace(self.asset_namespace)
        if not self.owner_actor_ids:
            raise ValueError("Risk Card requires at least one owner")
        if self.risk_level in {RiskLevel.MEDIUM, RiskLevel.HIGH} and not self.human_review_required:
            raise ValueError("Medium and high risk cards require human review")
