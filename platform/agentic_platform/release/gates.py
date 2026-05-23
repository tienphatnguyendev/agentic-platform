from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class ProductionGateEvidence:
    approved_ai_app_contract: bool = False
    approved_risk_card: bool = False
    immutable_release_record: bool = False
    release_manifest: bool = False
    sso_rbac_evidence: bool = False
    hard_gates_pass: bool = False
    audit_coverage: float = 0.0
    rollback_rehearsal: bool = False
    owner_approvals: bool = False


@dataclass(frozen=True)
class GateResult:
    allowed: bool
    missing: List[str]


def evaluate_production_gate(evidence: ProductionGateEvidence) -> GateResult:
    missing: List[str] = []
    for field_name in (
        "approved_ai_app_contract",
        "approved_risk_card",
        "immutable_release_record",
        "release_manifest",
        "sso_rbac_evidence",
        "hard_gates_pass",
        "rollback_rehearsal",
        "owner_approvals",
    ):
        if not getattr(evidence, field_name):
            missing.append(field_name)
    if evidence.audit_coverage != 1.0:
        missing.append("audit_coverage")
    return GateResult(allowed=not missing, missing=missing)
