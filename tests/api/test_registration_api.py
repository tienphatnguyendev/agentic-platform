from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

import apps.api.main as api_main
from apps.api.manifest import PrototypeManifest
from apps.api.services.registration import RegistrationService
from apps.api.storage.supabase_store import SupabasePlatformStore


class FakeRegistrationService:
    def list_prototypes(self) -> list[dict[str, object]]:
        return [
            {
                "name": "support_agent",
                "namespace": "support.local.support_agent",
                "display_name": "Support Agent",
                "owner": "local_builder",
                "environment": "dev",
                "risk_level": "low",
                "enabled": True,
                "active_version_id": "version_123",
                "fingerprint": "abc123",
                "model_alias": "support.fast",
                "latest_registration_status": "active",
            }
        ]

    def register(self, name: str) -> dict[str, object]:
        assert name == "support_agent"
        return {
            "name": "support_agent",
            "namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "fingerprint": "abc123",
            "idempotent": False,
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
            "audit_event_id": "audit_123",
            "warnings": [],
        }


class FakeStore:
    def list_prototypes(self) -> list[dict[str, object]]:
        return [
            {
                "name": "support_agent",
                "namespace": "support.local.support_agent",
                "display_name": "Support Agent",
                "owner_actor_id": "local_builder",
                "environment": "dev",
                "risk_level": "low",
                "enabled": True,
                "active_version_id": "version_123",
                "model_alias": "support.fast",
            }
        ]

    def version_by_id(self, version_id: str) -> dict[str, object] | None:
        assert version_id == "version_123"
        return {"fingerprint": "abc123", "status": "active"}


class FakeQuery:
    def __init__(self, client: "FakeSupabaseClient", table: str, operation: str) -> None:
        self.client = client
        self.table = table
        self.operation = operation
        self.payload: Any = None
        self.filters: dict[str, object] = {}

    def upsert(self, payload: dict[str, object], on_conflict: str) -> "FakeQuery":
        self.payload = payload
        return self

    def insert(self, payload: dict[str, object]) -> "FakeQuery":
        self.payload = payload
        return self

    def update(self, payload: dict[str, object]) -> "FakeQuery":
        self.payload = payload
        return self

    def select(self, columns: str) -> "FakeQuery":
        return self

    def eq(self, column: str, value: object) -> "FakeQuery":
        self.filters[column] = value
        return self

    def limit(self, count: int) -> "FakeQuery":
        return self

    def execute(self):
        self.client.calls.append((self.operation, self.table, self.payload))
        if self.operation == "insert" and self.table == "prototype_model_routes":
            self.client.routes.append(self.payload)
        if self.operation == "insert" and self.table == "prototype_tools":
            self.client.tools.append(self.payload)
        data: list[dict[str, object]] = []
        if self.operation == "select" and self.table == "prototype_versions":
            data = [{"prototype_version_id": "version_existing", "fingerprint": "abc123"}]
        if self.operation == "select" and self.table == "prototype_model_routes":
            data = self.client.routes
        if self.operation == "select" and self.table == "prototype_tools":
            data = [{"tool_name": tool["tool_name"]} for tool in self.client.tools]
        return type("Response", (), {"data": data})()


class FakeTable:
    def __init__(self, client: "FakeSupabaseClient", name: str) -> None:
        self.client = client
        self.name = name

    def upsert(self, payload: dict[str, object], on_conflict: str) -> FakeQuery:
        return FakeQuery(self.client, self.name, "upsert").upsert(payload, on_conflict)

    def insert(self, payload: dict[str, object]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "insert").insert(payload)

    def update(self, payload: dict[str, object]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "update").update(payload)

    def select(self, columns: str) -> FakeQuery:
        return FakeQuery(self.client, self.name, "select").select(columns)


class FakeSupabaseClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any]] = []
        self.routes: list[dict[str, object]] = []
        self.tools: list[dict[str, object]] = []

    def table(self, name: str) -> FakeTable:
        return FakeTable(self, name)


def _manifest() -> PrototypeManifest:
    return PrototypeManifest.model_validate(
        {
            "name": "support_agent",
            "namespace": "support.local.support_agent",
            "display_name": "Support Agent",
            "owner": "local_builder",
            "environment": "dev",
            "model_alias": "support.fast",
            "risk_level": "low",
            "data_classification": "sample",
            "auth_required": True,
            "tools": [
                {"name": "support-kb.search", "kind": "database", "mode": "read"},
                {"name": "jira.create_ticket", "kind": "service", "mode": "proposed_write"},
                {"name": "slack.notify", "kind": "service", "mode": "local_custom_event"},
            ],
            "evaluation": {"pack": "support_agent_default", "minimum_cases": 5, "latency_threshold_ms": 8000},
            "dashboard": {"baseline_manual_minutes": 10},
            "promotion": {"target": "local_only", "notes": "Not approved for UAT or production."},
        }
    )


def test_registration_service_lists_active_fingerprint() -> None:
    service = RegistrationService(store=FakeStore(), prototypes_root=Path("unused"))  # type: ignore[arg-type]

    result = service.list_prototypes()

    assert result[0]["fingerprint"] == "abc123"
    assert result[0]["latest_registration_status"] == "active"


def test_idempotent_registration_repairs_dependencies_before_activation() -> None:
    client = FakeSupabaseClient()
    store = SupabasePlatformStore(client)  # type: ignore[arg-type]

    store.upsert_registration(
        manifest=_manifest(),
        fingerprint="abc123",
        source_snapshot={"schema_version": "1", "files": []},
        idempotent_version={"prototype_version_id": "version_existing"},
    )

    activation_index = next(
        index
        for index, call in enumerate(client.calls)
        if call[0] == "update" and call[1] == "prototypes" and call[2] == {"active_version_id": "version_existing"}
    )
    route_insert_index = next(index for index, call in enumerate(client.calls) if call[1] == "prototype_model_routes")
    tool_insert_index = next(index for index, call in enumerate(client.calls) if call[1] == "prototype_tools")
    first_prototype_upsert = next(call for call in client.calls if call[0] == "upsert" and call[1] == "prototypes")

    assert "active_version_id" not in first_prototype_upsert[2]
    assert route_insert_index < activation_index
    assert tool_insert_index < activation_index


def test_list_prototypes_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.registration_service] = lambda: FakeRegistrationService()
    try:
        response = TestClient(app).get("/prototypes")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototypes"][0]["name"] == "support_agent"
    assert "secret" not in repr(response.json()).lower()


def test_platform_error_from_dependency_returns_structured_response(monkeypatch) -> None:
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    response = TestClient(api_main.app, raise_server_exceptions=False).get("/prototypes")

    assert response.status_code == 400
    assert response.json()["detail"]["error_code"] == "CONFIGURATION_ERROR"


def test_register_prototype_route() -> None:
    app = api_main.app
    app.dependency_overrides[api_main.registration_service] = lambda: FakeRegistrationService()
    try:
        response = TestClient(app).post("/prototypes/support_agent/register")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["prototype_version_id"] == "version_123"
    assert response.json()["litellm_virtual_key_ref"] == "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT"
