from __future__ import annotations

from apps.cli.prototype import prototype_list, prototype_register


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
