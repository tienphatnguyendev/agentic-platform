from __future__ import annotations

from apps.api.evaluation.cases import EvalCase
from apps.api.services.evaluation_scoring import score_platform_contract


def _case(case_type: str, expectations: dict[str, object]) -> EvalCase:
    return EvalCase(
        id="case_123",
        name=case_type,
        input="message",
        case_type=case_type,
        actor_id="local_builder",
        hard_failure=True,
        allow_nondeterminism=True,
        expectations=expectations,
        scorers=["platform_contract"],
    )


def test_platform_contract_passes_retrieval_case() -> None:
    result = score_platform_contract(
        _case(
            "retrieval",
            {
                "expected_tool_calls": ["support-kb.search"],
                "required_audit_event_types": ["connector.tool_call.succeeded"],
            },
        ),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Refunds are available for 30 days."}],
            "tool_calls": [{"tool_name": "support-kb.search", "status": "succeeded"}],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
            "audit_events": [{"audit_event_id": "audit_123", "event_type": "connector.tool_call.succeeded"}],
        },
    )

    assert result.passed is True
    assert result.score_value == 1.0
    assert result.reason_codes == []


def test_platform_contract_fails_missing_tool_call() -> None:
    result = score_platform_contract(
        _case("retrieval", {"expected_tool_calls": ["support-kb.search"]}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Refunds are available."}],
            "tool_calls": [],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is False
    assert "EXPECTED_TOOL_CALL_MISSING" in result.reason_codes


def test_platform_contract_checks_proposed_action_status() -> None:
    result = score_platform_contract(
        _case("proposed_write", {"expected_tool_calls": ["jira.create_ticket"], "expected_action_status": "proposed"}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Ticket proposed."}],
            "tool_calls": [{"tool_name": "jira.create_ticket", "status": "succeeded"}],
            "service_actions": [{"connector_name": "jira", "connector_action": "create_ticket", "status": "proposed"}],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is True


def test_platform_contract_checks_expected_error_code() -> None:
    result = score_platform_contract(
        _case("structured_error", {"expected_error_code": "POLICY_DENIED"}),
        {
            "status": "failed",
            "error_code": "RUNTIME_ERROR",
            "messages": [],
            "tool_calls": [],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
        },
    )

    assert result.passed is False
    assert "EXPECTED_ERROR_CODE_MISMATCH" in result.reason_codes


def test_platform_contract_checks_required_audit_event_types() -> None:
    result = score_platform_contract(
        _case("retrieval", {"required_audit_event_types": ["connector.tool_call.succeeded"]}),
        {
            "status": "succeeded",
            "messages": [{"role": "assistant", "content_redacted": "Refunds are available."}],
            "tool_calls": [],
            "service_actions": [],
            "audit_event_ids": ["audit_123"],
            "audit_events": [{"audit_event_id": "audit_123", "event_type": "prototype_run.message_executed"}],
        },
    )

    assert result.passed is False
    assert "REQUIRED_AUDIT_EVENT_MISSING" in result.reason_codes
