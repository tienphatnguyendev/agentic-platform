from __future__ import annotations

import os

import pytest
from supabase import Client, create_client


pytestmark = pytest.mark.supabase_live


def _supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


def test_sdk_run_schema_tables_exist() -> None:
    client = _supabase()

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
        response = client.table(table).select("*").limit(1).execute()
        assert response.data == [] or isinstance(response.data, list)


def test_seed_records_required_by_registration_exist() -> None:
    client = _supabase()

    aliases = client.table("model_aliases").select("alias,enabled").eq("alias", "support.fast").execute()
    identities = client.table("local_identities").select("actor_id").eq("actor_id", "local_builder").execute()
    permissions = (
        client.table("prototype_permissions")
        .select("prototype_name,actor_id,permission")
        .eq("prototype_name", "support_agent")
        .eq("actor_id", "local_builder")
        .eq("permission", "chat")
        .execute()
    )

    assert aliases.data == [{"alias": "support.fast", "enabled": True}]
    assert identities.data == [{"actor_id": "local_builder"}]
    assert permissions.data == [
        {"prototype_name": "support_agent", "actor_id": "local_builder", "permission": "chat"}
    ]
