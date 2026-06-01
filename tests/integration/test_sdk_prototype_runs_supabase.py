from __future__ import annotations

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
    / "0002_sdk_prototype_runs.sql"
)
RUNTIME_TABLE_COLUMNS = {
    "prototype_versions": (
        "prototype_version_id",
        "prototype_name",
        "namespace",
        "fingerprint",
        "manifest_snapshot",
        "source_snapshot",
        "status",
    ),
    "prototype_model_routes": (
        "route_id",
        "prototype_name",
        "prototype_version_id",
        "model_alias",
        "litellm_virtual_key_ref",
        "enabled",
    ),
    "prototype_tools": (
        "prototype_tool_id",
        "prototype_name",
        "prototype_version_id",
        "tool_name",
        "tool_kind",
        "tool_mode",
        "connector_name",
        "connector_action",
    ),
    "local_sessions": ("session_id", "actor_id", "environment", "expires_at"),
    "prototype_runs": (
        "prototype_run_id",
        "trace_id",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "actor_id",
        "session_id",
        "environment",
        "model_alias",
        "route_id",
        "status",
    ),
    "chat_messages": (
        "message_id",
        "prototype_run_id",
        "role",
        "content_redacted",
        "metadata_snapshot",
        "status",
    ),
    "model_calls": (
        "model_call_id",
        "prototype_run_id",
        "prototype_version_id",
        "actor_id",
        "trace_id",
        "model_alias",
        "route_id",
        "litellm_virtual_key_ref",
        "status",
    ),
    "audit_events": (
        "audit_event_id",
        "event_type",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "prototype_run_id",
        "actor_id",
        "trace_id",
        "status",
        "metadata_snapshot",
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


def _raise(error: Exception) -> Callable[[], object]:
    def raise_error() -> object:
        raise error

    return raise_error


def test_execute_or_skip_skips_when_supabase_is_unreachable() -> None:
    with pytest.raises(pytest.skip.Exception):
        _execute_or_skip(_raise(httpx.ConnectError("connection refused")), "test_table")


def test_execute_or_skip_skips_postgrest_unavailable_errors() -> None:
    error = APIError(
        {
            "message": "Database connection error",
            "code": "PGRST000",
            "hint": None,
            "details": None,
        }
    )

    with pytest.raises(pytest.skip.Exception):
        _execute_or_skip(_raise(error), "test_table")


def test_execute_or_skip_preserves_schema_api_errors() -> None:
    error = APIError(
        {
            "message": "relation public.prototype_runs does not exist",
            "code": "42P01",
            "hint": None,
            "details": None,
        }
    )

    with pytest.raises(APIError):
        _execute_or_skip(_raise(error), "prototype_runs")


def test_migration_hardens_route_run_model_call_integrity() -> None:
    sql = MIGRATION_PATH.read_text()

    assert "constraint prototypes_active_version_fk" in sql
    assert "foreign key (active_version_id, name)" in sql
    assert "deferrable initially deferred" in sql
    assert "foreign key (prototype_version_id, prototype_name)" in sql
    assert "foreign key (prototype_version_id, prototype_name, prototype_namespace)" in sql
    assert "foreign key (route_id, prototype_name, prototype_version_id, model_alias)" in sql
    assert "foreign key (session_id, actor_id)" in sql
    assert (
        "foreign key (prototype_run_id, prototype_version_id, actor_id, trace_id, model_alias, route_id)"
        in sql
    )
    assert (
        "foreign key (route_id, prototype_version_id, model_alias, litellm_virtual_key_ref)"
        in sql
    )


def test_migration_enables_rls_without_broad_policies() -> None:
    sql = MIGRATION_PATH.read_text()

    for table in (
        "prototype_versions",
        "prototype_model_routes",
        "prototype_tools",
        "local_sessions",
        "prototype_runs",
        "chat_messages",
        "model_calls",
        "audit_events",
    ):
        assert f"alter table {table} enable row level security;" in sql

    assert "create policy" not in sql.lower()


def test_migration_defines_runtime_lookup_indexes() -> None:
    sql = MIGRATION_PATH.read_text()

    for index in (
        "idx_prototype_versions_name_status",
        "idx_prototype_model_routes_version",
        "idx_prototype_runs_version",
        "idx_chat_messages_run",
        "idx_model_calls_run",
        "idx_audit_events_run",
    ):
        assert f"create index if not exists {index}" in sql

    assert "create unique index if not exists idx_prototype_model_routes_enabled_version_alias" in sql
    assert "on prototype_model_routes (prototype_version_id, model_alias)" in sql
    assert "where enabled is true" in sql


def test_sdk_run_schema_tables_exist() -> None:
    client = _supabase()

    for table, columns in RUNTIME_TABLE_COLUMNS.items():
        response = _execute_or_skip(
            lambda table=table, columns=columns: (
                client.table(table).select(",".join(columns)).limit(1).execute()
            ),
            table,
        )
        assert response.data == [] or isinstance(response.data, list)


def test_seed_records_required_by_registration_exist() -> None:
    client = _supabase()

    aliases = _execute_or_skip(
        lambda: (
            client.table("model_aliases")
            .select("alias,enabled")
            .eq("alias", "support.fast")
            .execute()
        ),
        "model_aliases",
    )
    identities = _execute_or_skip(
        lambda: (
            client.table("local_identities")
            .select("actor_id")
            .eq("actor_id", "local_builder")
            .execute()
        ),
        "local_identities",
    )
    permissions = _execute_or_skip(
        lambda: (
            client.table("prototype_permissions")
            .select("prototype_name,actor_id,permission")
            .eq("prototype_name", "support_agent")
            .eq("actor_id", "local_builder")
            .eq("permission", "chat")
            .execute()
        ),
        "prototype_permissions",
    )

    assert aliases.data == [{"alias": "support.fast", "enabled": True}]
    assert identities.data == [{"actor_id": "local_builder"}]
    assert permissions.data == [
        {"prototype_name": "support_agent", "actor_id": "local_builder", "permission": "chat"}
    ]


def test_register_support_agent_writes_version_route_and_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from apps.api.main import app
    from apps.api.services.registration import RegistrationService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    service = RegistrationService(store=store, prototypes_root=Path("prototypes"))

    result = service.register("support_agent")
    repeated = service.register("support_agent")
    api_response = TestClient(app).post("/prototypes/support_agent/register")

    assert result["name"] == "support_agent"
    assert result["model_alias"] == "support.fast"
    assert result["litellm_virtual_key_ref"] == "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT"
    assert repeated["prototype_version_id"] == result["prototype_version_id"]
    assert repeated["idempotent"] is True
    assert api_response.status_code == 200
    assert api_response.json()["prototype_version_id"] == result["prototype_version_id"]

    versions = _execute_or_skip(
        lambda: (
            store.client.table("prototype_versions")
            .select("prototype_version_id,fingerprint,status")
            .eq("prototype_version_id", result["prototype_version_id"])
            .execute()
        ),
        "prototype_versions",
    )
    audits = _execute_or_skip(
        lambda: (
            store.client.table("audit_events")
            .select("event_type,prototype_version_id,status")
            .eq("prototype_version_id", result["prototype_version_id"])
            .eq("event_type", "prototype.registration")
            .execute()
        ),
        "audit_events",
    )
    routes = _execute_or_skip(
        lambda: (
            store.client.table("prototype_model_routes")
            .select("prototype_version_id,model_alias,litellm_virtual_key_ref,enabled")
            .eq("prototype_version_id", result["prototype_version_id"])
            .eq("enabled", True)
            .execute()
        ),
        "prototype_model_routes",
    )
    tools = _execute_or_skip(
        lambda: (
            store.client.table("prototype_tools")
            .select("prototype_version_id,tool_name,tool_mode")
            .eq("prototype_version_id", result["prototype_version_id"])
            .execute()
        ),
        "prototype_tools",
    )

    assert versions.data[0]["status"] == "active"
    assert audits.data
    assert routes.data == [
        {
            "prototype_version_id": result["prototype_version_id"],
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
            "enabled": True,
        }
    ]
    assert {row["tool_name"] for row in tools.data} == {
        "support-kb.search",
        "jira.create_ticket",
        "slack.notify",
    }


def test_create_run_writes_supabase_records() -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    registration_service = RegistrationService(store=store, prototypes_root=Path("prototypes"))
    run_service = RunService(store=store, prototypes_root=Path("prototypes"))

    registration = registration_service.register("support_agent")
    created = run_service.create_run(
        prototype_name="support_agent",
        actor_id="local_builder",
        session_id=None,
        prototype_version_id=None,
    )
    read = run_service.read_run(created["prototype_run_id"])

    assert created["status"] == "created"
    assert created["prototype_run_id"].startswith("run_")
    assert created["trace_id"].startswith("trace_")
    assert created["session_id"].startswith("session_")
    assert created["prototype_version_id"] == registration["prototype_version_id"]
    assert created["model_alias"] == "support.fast"
    assert read["status"] == "created"
    assert read["prototype_run_id"] == created["prototype_run_id"]
    assert read["trace_id"] == created["trace_id"]
    assert read["model_alias"] == "support.fast"
    assert read["messages"] == []
    assert read["model_calls"] == []
    assert read["audit_event_ids"]


def test_unknown_actor_fails_closed() -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    store = SupabasePlatformStore(_supabase())
    RegistrationService(store=store, prototypes_root=Path("prototypes")).register("support_agent")
    service = RunService(store=store, prototypes_root=Path("prototypes"))

    with pytest.raises(Exception) as exc:
        service.create_run("support_agent", "missing_actor", None, None)

    assert "Actor is unknown" in str(exc.value)


def test_execute_message_records_failure_when_virtual_key_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.api.services.registration import RegistrationService
    from apps.api.services.runs import RunService
    from apps.api.storage.supabase_store import SupabasePlatformStore

    monkeypatch.delenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")

    store = SupabasePlatformStore(_supabase())
    RegistrationService(store=store, prototypes_root=Path("prototypes")).register("support_agent")
    service = RunService(store=store, prototypes_root=Path("prototypes"))
    run = service.create_run("support_agent", "local_builder", None, None)

    with pytest.raises(Exception) as exc:
        import asyncio

        asyncio.run(service.execute_message(run["prototype_run_id"], "hello"))

    read_model = service.read_run(run["prototype_run_id"])
    failure_audit = store.audit_events_for_run(run["prototype_run_id"])[-1]
    assert "PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT" in str(exc.value)
    assert exc.value.audit_event_id in read_model["audit_event_ids"]
    assert read_model["status"] == "failed"
    assert read_model["error_code"] == "CONFIGURATION_ERROR"
    assert read_model["messages"][0]["role"] == "user"
    assert read_model["model_calls"][0]["status"] == "failed"
    assert read_model["model_calls"][0]["error_code"] == "CONFIGURATION_ERROR"
    assert failure_audit["audit_event_id"] == exc.value.audit_event_id
    assert failure_audit["event_type"] == "prototype_run.message_failed"
    assert failure_audit["status"] == "failed"
    assert failure_audit["error_code"] == "CONFIGURATION_ERROR"
    assert failure_audit["metadata_snapshot"]["model_call_id"] == read_model["model_calls"][0]["model_call_id"]
