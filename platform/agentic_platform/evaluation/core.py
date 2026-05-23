from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Sequence, Tuple


HARD_GATE_ORDER = (
    "schema_validity",
    "required_fields",
    "evidence_coverage",
    "integration_checks",
    "latency",
)


@dataclass(frozen=True)
class EvaluationPack:
    pack_id: str
    version: str
    required_fields: Tuple[str, ...]
    latency_threshold_ms: int
    warning_thresholds: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class IntegrationCheck:
    name: str
    passed: bool


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    requires_evidence: bool
    available_chunk_ids: Tuple[str, ...] = ()
    integration_checks: Tuple[IntegrationCheck, ...] = ()


@dataclass(frozen=True)
class OutputEvaluation:
    payload: Mapping[str, Any]
    latency_ms: int
    factuality_score: float = 1.0
    cost_usd: float = 0.0


@dataclass(frozen=True)
class GateDetail:
    passed: bool
    missing_fields: List[str] = field(default_factory=list)
    missing_chunk_ids: List[str] = field(default_factory=list)
    failed_checks: List[str] = field(default_factory=list)
    message: str = ""


@dataclass(frozen=True)
class EvaluationResult:
    passed: bool
    failed_gates: List[str]
    warnings: List[str]
    details: Dict[str, GateDetail]


@dataclass(frozen=True)
class CandidatePromotionRequest:
    candidate_id: str
    redaction_check_passed: bool
    dataset_owner_approved: bool
    dedupe_check_passed: bool


@dataclass(frozen=True)
class PromotionDecision:
    promoted: bool
    missing: Tuple[str, ...] = ()


def evaluate_output(pack: EvaluationPack, case: EvaluationCase, output: OutputEvaluation) -> EvaluationResult:
    details = {
        "schema_validity": _schema_validity_detail(pack, output.payload),
        "required_fields": _required_fields_detail(pack.required_fields, output.payload),
        "evidence_coverage": _evidence_coverage_detail(case, output.payload),
        "integration_checks": _integration_checks_detail(case.integration_checks),
        "latency": _latency_detail(pack.latency_threshold_ms, output.latency_ms),
    }
    failed_gates = [gate for gate in HARD_GATE_ORDER if not details[gate].passed]
    warnings = _warnings(pack.warning_thresholds, output)
    return EvaluationResult(
        passed=not failed_gates,
        failed_gates=failed_gates,
        warnings=warnings,
        details=details,
    )


def promote_candidate(request: CandidatePromotionRequest) -> PromotionDecision:
    missing: List[str] = []
    if not request.redaction_check_passed:
        missing.append("redaction_check")
    if not request.dedupe_check_passed:
        missing.append("dedupe_check")
    if not request.dataset_owner_approved:
        missing.append("dataset_owner_approval")
    return PromotionDecision(promoted=not missing, missing=tuple(missing))


def _schema_validity_detail(pack: EvaluationPack, payload: Mapping[str, Any]) -> GateDetail:
    missing_fields = _missing_required_fields(pack.required_fields, payload)
    evidence = payload.get("evidence_chunk_ids")
    evidence_shape_is_valid = evidence is None or (
        isinstance(evidence, Sequence) and not isinstance(evidence, (str, bytes))
    )
    if missing_fields:
        return GateDetail(False, message="payload is missing required schema fields")
    if not evidence_shape_is_valid:
        return GateDetail(False, message="evidence_chunk_ids must be a list or tuple when present")
    return GateDetail(True)


def _required_fields_detail(required_fields: Sequence[str], payload: Mapping[str, Any]) -> GateDetail:
    missing_fields = _missing_required_fields(required_fields, payload)
    return GateDetail(passed=not missing_fields, missing_fields=missing_fields)


def _evidence_coverage_detail(case: EvaluationCase, payload: Mapping[str, Any]) -> GateDetail:
    if not case.requires_evidence:
        return GateDetail(True)
    evidence_chunk_ids = payload.get("evidence_chunk_ids")
    if not isinstance(evidence_chunk_ids, Sequence) or isinstance(evidence_chunk_ids, (str, bytes)):
        return GateDetail(False, missing_fields=["evidence_chunk_ids"], message="evidence chunk IDs are required")
    available = set(case.available_chunk_ids)
    missing_chunk_ids = [chunk_id for chunk_id in evidence_chunk_ids if chunk_id not in available]
    return GateDetail(passed=bool(evidence_chunk_ids) and not missing_chunk_ids, missing_chunk_ids=missing_chunk_ids)


def _integration_checks_detail(checks: Sequence[IntegrationCheck]) -> GateDetail:
    failed_checks = [check.name for check in checks if not check.passed]
    return GateDetail(passed=not failed_checks, failed_checks=failed_checks)


def _latency_detail(threshold_ms: int, latency_ms: int) -> GateDetail:
    return GateDetail(
        passed=latency_ms <= threshold_ms,
        message=f"{latency_ms}ms exceeded {threshold_ms}ms" if latency_ms > threshold_ms else "",
    )


def _missing_required_fields(required_fields: Sequence[str], payload: Mapping[str, Any]) -> List[str]:
    return [field_name for field_name in required_fields if field_name not in payload or payload[field_name] is None]


def _warnings(thresholds: Mapping[str, float], output: OutputEvaluation) -> List[str]:
    warnings: List[str] = []
    factuality_min = thresholds.get("factuality_score_min")
    if factuality_min is not None and output.factuality_score < factuality_min:
        warnings.append("factuality_score")
    cost_max = thresholds.get("cost_usd_max")
    if cost_max is not None and output.cost_usd > cost_max:
        warnings.append("cost_usd")
    return warnings
