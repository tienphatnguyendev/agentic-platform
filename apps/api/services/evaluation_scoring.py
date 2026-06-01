from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.api.evaluation.cases import EvalCase
from platform_sdk.errors import redact_sensitive_text


@dataclass(frozen=True)
class PlatformScore:
    scorer_name: str
    scorer_kind: str
    score_value: float
    passed: bool
    rationale_redacted: str
    reason_codes: list[str]
    metadata_snapshot: dict[str, Any]


def _assistant_messages(run_read_model: dict[str, Any]) -> list[str]:
    return [
        str(message.get("content_redacted", ""))
        for message in run_read_model.get("messages", [])
        if message.get("role") == "assistant"
    ]


def _tool_names(run_read_model: dict[str, Any]) -> set[str]:
    return {str(call.get("tool_name", "")) for call in run_read_model.get("tool_calls", [])}


def _action_statuses(run_read_model: dict[str, Any]) -> set[str]:
    return {str(action.get("status", "")) for action in run_read_model.get("service_actions", [])}


def _audit_event_types(run_read_model: dict[str, Any]) -> set[str]:
    return {str(event.get("event_type", "")) for event in run_read_model.get("audit_events", [])}


def score_platform_contract(case: EvalCase, run_read_model: dict[str, Any]) -> PlatformScore:
    reason_codes: list[str] = []
    expectations = case.expectations

    assistant_text = "\n".join(_assistant_messages(run_read_model)).strip()
    if case.case_type in {"happy_path", "retrieval", "proposed_write"} and not assistant_text:
        reason_codes.append("ASSISTANT_MESSAGE_EMPTY")

    expected_error_code = expectations.get("expected_error_code")
    if expected_error_code is not None and run_read_model.get("error_code") != expected_error_code:
        reason_codes.append("EXPECTED_ERROR_CODE_MISMATCH")

    for expected_tool in expectations.get("expected_tool_calls", []):
        if expected_tool not in _tool_names(run_read_model):
            reason_codes.append("EXPECTED_TOOL_CALL_MISSING")

    expected_action_status = expectations.get("expected_action_status")
    if expected_action_status is not None and expected_action_status not in _action_statuses(run_read_model):
        reason_codes.append("EXPECTED_ACTION_STATUS_MISSING")

    for required_event_type in expectations.get("required_audit_event_types", []):
        if required_event_type not in _audit_event_types(run_read_model):
            reason_codes.append("REQUIRED_AUDIT_EVENT_MISSING")

    passed = not reason_codes
    return PlatformScore(
        scorer_name="platform_contract",
        scorer_kind="platform_contract",
        score_value=1.0 if passed else 0.0,
        passed=passed,
        rationale_redacted=redact_sensitive_text("All platform checks passed" if passed else ", ".join(reason_codes)),
        reason_codes=reason_codes,
        metadata_snapshot={
            "schema_version": "1",
            "case_type": case.case_type,
            "run_status": run_read_model.get("status"),
            "error_code": run_read_model.get("error_code"),
            "tool_names": sorted(_tool_names(run_read_model)),
            "action_statuses": sorted(_action_statuses(run_read_model)),
            "audit_event_types": sorted(_audit_event_types(run_read_model)),
        },
    )
