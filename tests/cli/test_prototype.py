from __future__ import annotations

from apps.cli.prototype import prototype_list, prototype_register
from platform_sdk.errors import PlatformError


class FakeRegistrationService:
    def list_prototypes(self) -> list[dict[str, object]]:
        return [
            {
                "name": "support_agent",
                "namespace": "support.local.support_agent",
                "model_alias": "support.fast",
                "active_version_id": "version_123",
            }
        ]

    def register(self, name: str) -> dict[str, object]:
        return {
            "name": name,
            "namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "fingerprint": "abc123",
            "idempotent": False,
            "model_alias": "support.fast",
            "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
            "audit_event_id": "audit_123",
            "warnings": [],
        }


class FailingRegistrationService:
    def list_prototypes(self) -> list[dict[str, object]]:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required",
            component="test",
        )

    def register(self, name: str) -> dict[str, object]:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required",
            component="test",
        )


class SecretRefRegistrationService(FakeRegistrationService):
    def register(self, name: str) -> dict[str, object]:
        result = super().register(name)
        result["litellm_virtual_key_ref"] = "sk-live-secret"
        return result


def test_prototype_list_prints_registered_prototypes(capsys) -> None:
    exit_code = prototype_list(service=FakeRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "support_agent" in captured.out
    assert "support.fast" in captured.out


def test_prototype_register_prints_version_and_audit(capsys) -> None:
    exit_code = prototype_register("support_agent", service=FakeRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "version_123" in captured.out
    assert "audit_123" in captured.out
    assert "sk-" not in captured.out


def test_prototype_list_prints_platform_error(capsys) -> None:
    exit_code = prototype_list(service=FailingRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "issue CONFIGURATION_ERROR" in captured.out


def test_prototype_register_rejects_path_like_name(capsys) -> None:
    exit_code = prototype_register("../support_agent", service=FakeRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "issue CONFIGURATION_ERROR" in captured.out


def test_prototype_register_redacts_literal_secret_ref(capsys) -> None:
    exit_code = prototype_register("support_agent", service=SecretRefRegistrationService())

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "sk-" not in captured.out
    assert "[REDACTED]" in captured.out
