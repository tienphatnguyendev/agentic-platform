from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

import apps.api.main as api_main
from apps.api.services.registration import RegistrationService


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


def test_registration_service_lists_active_fingerprint() -> None:
    service = RegistrationService(store=FakeStore(), prototypes_root=Path("unused"))  # type: ignore[arg-type]

    result = service.list_prototypes()

    assert result[0]["fingerprint"] == "abc123"
    assert result[0]["latest_registration_status"] == "active"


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
