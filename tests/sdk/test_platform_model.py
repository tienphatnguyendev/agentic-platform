from __future__ import annotations

import pytest
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.test import TestModel

from platform_sdk import PlatformDeps, platform_context, platform_model
from platform_sdk.errors import PlatformError


def _deps(**overrides: object) -> PlatformDeps:
    values = {
        "prototype_run_id": "run_123",
        "trace_id": "trace_123",
        "prototype_namespace": "support.local.support_agent",
        "prototype_version_id": "version_123",
        "environment": "dev",
        "actor_id": "local_builder",
        "session_id": "session_123",
        "model_alias": "support.fast",
        "permission_snapshot_id": "perm_123",
        "litellm_virtual_key_ref": "env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    }
    values.update(overrides)
    return PlatformDeps(
        **values,
    )


def test_platform_model_returns_test_model_during_registration_dry_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLATFORM_REGISTRATION_DRY_RUN", "1")

    model = platform_model("support.fast")

    assert isinstance(model, TestModel)


def test_platform_model_requires_proxy_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.delenv("LITELLM_PROXY_URL", raising=False)
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            platform_model("support.fast")

    assert exc.value.error_code == "CONFIGURATION_ERROR"


def test_platform_model_rejects_alias_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        with pytest.raises(PlatformError) as exc:
            platform_model("analysis.strong")

    assert exc.value.error_code == "POLICY_DENIED"


def test_platform_model_builds_openai_model_for_litellm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        model = platform_model("support.fast")

    assert isinstance(model, OpenAIModel)
    assert model.model_name == "support.fast"
    assert model.base_url.rstrip("/") == "http://localhost:4000/v1"


def test_platform_model_does_not_double_append_v1(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000/v1")
    monkeypatch.setenv("PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT", "sk-local-prototype")

    with platform_context(_deps()):
        model = platform_model("support.fast")

    assert isinstance(model, OpenAIModel)
    assert model.base_url.rstrip("/") == "http://localhost:4000/v1"


def test_platform_model_rejects_empty_env_virtual_key_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")

    with platform_context(_deps(litellm_virtual_key_ref="env:")):
        with pytest.raises(PlatformError) as exc:
            platform_model("support.fast")

    assert exc.value.error_code == "CONFIGURATION_ERROR"


def test_platform_deps_redaction_policy_snapshot_is_not_mutable() -> None:
    policy = {"mode": "strict"}
    deps = _deps(redaction_policy_snapshot=policy)

    policy["mode"] = "raw"

    assert deps.redaction_policy_snapshot is not None
    assert deps.redaction_policy_snapshot["mode"] == "strict"
    with pytest.raises(TypeError):
        deps.redaction_policy_snapshot["mode"] = "raw"


def test_platform_model_requires_run_context(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)
    monkeypatch.setenv("LITELLM_PROXY_URL", "http://localhost:4000")

    with pytest.raises(PlatformError) as exc:
        platform_model("support.fast")

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "PlatformDeps" in exc.value.message
