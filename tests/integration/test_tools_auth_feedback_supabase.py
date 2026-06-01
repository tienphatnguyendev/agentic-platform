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
            .eq("enabled", True)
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

    assert len(kb.data) >= 3
    assert slack.data == [
        {"connector_name": "slack", "connector_mode": "local_custom_event", "enabled": True}
    ]
