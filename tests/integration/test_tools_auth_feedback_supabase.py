import os
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import httpx
import pytest
from postgrest.exceptions import APIError
from supabase import Client, create_client


pytestmark = pytest.mark.supabase_live

ResponseT = TypeVar("ResponseT")
MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "services"
    / "supabase"
    / "supabase"
    / "migrations"
    / "0003_tools_auth_feedback.sql"
)
EXPECTED_KB_DOCUMENTS = {
    "support_kb_refunds": "Refund policy",
    "support_kb_password_reset": "Password reset",
    "support_kb_billing_outage": "Billing outage handling",
}
TABLE_COLUMNS = {
    "tool_calls": (
        "tool_call_id",
        "prototype_run_id",
        "connector_name",
        "connector_action",
        "tool_name",
        "tool_mode",
        "status",
        "input_snapshot",
        "output_snapshot",
    ),
    "service_actions": (
        "service_action_id",
        "prototype_run_id",
        "connector_name",
        "connector_action",
        "tool_call_id",
        "status",
        "payload_snapshot",
    ),
    "service_action_decisions": (
        "service_action_decision_id",
        "service_action_id",
        "reviewer_actor_id",
        "decision",
        "reason_redacted",
        "audit_event_id",
    ),
    "feedback_events": (
        "feedback_event_id",
        "prototype_run_id",
        "message_id",
        "rating",
        "comment_redacted",
        "is_eval_candidate",
        "metadata_snapshot",
    ),
    "support_kb_documents": (
        "document_id",
        "title",
        "body",
        "tags",
        "enabled",
    ),
}


def _supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


def _execute_or_skip(operation: Callable[[], ResponseT], resource: str) -> ResponseT:
    try:
        return operation()
    except httpx.RequestError as exc:
        pytest.skip(f"local Supabase unavailable while querying {resource}: {exc}")
    except APIError as exc:
        if exc.code in {"PGRST000", "PGRST001", "PGRST002"}:
            pytest.skip(f"local Supabase unavailable while querying {resource}: {exc.message}")
        raise


def test_migration_defines_tools_auth_feedback_tables() -> None:
    sql = MIGRATION_PATH.read_text()

    for table in TABLE_COLUMNS:
        assert f"create table if not exists {table}" in sql
        assert f"alter table {table} enable row level security;" in sql

    assert "status in ('attempted', 'succeeded', 'failed', 'denied')" in sql
    assert "status in ('proposed', 'confirmed_local_only', 'rejected', 'expired', 'failed')" in sql
    assert "decision in ('confirm_local_only', 'reject')" in sql
    assert "rating in ('thumbs_up', 'thumbs_down', 'neutral')" in sql
    assert "prototype_runs_evidence_identity_key" in sql
    assert "chat_messages_message_run_key" in sql
    assert "prototype_tools_connector_action_mode_key" in sql
    assert "prototype_connectors_connector_action_mode_key" in sql
    assert "references prototype_runs(" in sql
    assert "references prototype_tools(" in sql
    assert "connector_mode text not null default 'proposed_write' check (connector_mode = 'proposed_write')" in sql
    assert "references prototype_connectors(prototype_name, connector_name, connector_action, mode)" in sql
    assert "foreign key (tool_call_id, prototype_run_id)" in sql
    assert "references tool_calls(tool_call_id, prototype_run_id)" in sql
    assert "foreign key (message_id, prototype_run_id)" in sql
    assert "references chat_messages(message_id, prototype_run_id)" in sql


def test_tools_auth_feedback_tables_exist() -> None:
    client = _supabase()

    for table, columns in TABLE_COLUMNS.items():
        response = _execute_or_skip(
            lambda table=table, columns=columns: (
                client.table(table).select(",".join(columns)).limit(1).execute()
            ),
            table,
        )
        assert response.data == [] or isinstance(response.data, list)


def test_seed_data_contains_support_kb_and_slack_local_event() -> None:
    client = _supabase()

    kb = _execute_or_skip(
        lambda: (
            client.table("support_kb_documents")
            .select("document_id,title,enabled")
            .in_("document_id", list(EXPECTED_KB_DOCUMENTS))
            .execute()
        ),
        "support_kb_documents",
    )
    slack = _execute_or_skip(
        lambda: (
            client.table("connectors")
            .select("connector_name,connector_mode,enabled")
            .eq("connector_name", "slack")
            .execute()
        ),
        "connectors",
    )
    slack_tool = _execute_or_skip(
        lambda: (
            client.table("prototype_connectors")
            .select("prototype_name,connector_name,connector_action,mode")
            .eq("prototype_name", "support_agent")
            .eq("connector_name", "slack")
            .eq("connector_action", "notify")
            .execute()
        ),
        "prototype_connectors",
    )

    kb_documents = {row["document_id"]: row for row in kb.data}
    assert kb_documents == {
        document_id: {"document_id": document_id, "title": title, "enabled": True}
        for document_id, title in EXPECTED_KB_DOCUMENTS.items()
    }
    assert slack.data == [
        {"connector_name": "slack", "connector_mode": "local_custom_event", "enabled": True}
    ]
    assert slack_tool.data == [
        {
            "prototype_name": "support_agent",
            "connector_name": "slack",
            "connector_action": "notify",
            "mode": "local_custom_event",
        }
    ]
