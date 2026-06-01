from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from apps.api.prototype_loader import dry_run_import, load_runtime_entrypoint
from platform_sdk import PlatformDeps, platform_context, platform_runtime
from platform_sdk.errors import PlatformError
from platform_sdk.runtime import PlatformActor


def _write_module(root: Path, source: str) -> None:
    root.mkdir()
    (root / "prototype.py").write_text(source)


def test_dry_run_import_allows_entrypoint_definition(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "async def run_chat(message, deps):\n"
        "    return message\n",
    )

    module = dry_run_import(root)

    assert hasattr(module, "run_chat")


def test_dry_run_import_rejects_missing_entrypoint(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(root, "VALUE = 1\n")

    with pytest.raises(PlatformError) as exc:
        dry_run_import(root)

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "run_chat" in exc.value.message


def test_runtime_loader_returns_entrypoint(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "async def run_chat(message, deps):\n"
        "    return f'echo: {message}'\n",
    )

    entrypoint = load_runtime_entrypoint(root)

    assert entrypoint.__name__ == "run_chat"


def test_runtime_loader_supports_postponed_nested_tool_annotations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "from __future__ import annotations\n"
        "from pydantic_ai import Agent, RunContext\n"
        "from platform_sdk import PlatformDeps, current_user, platform_model, requires_auth\n"
        "\n"
        "@requires_auth\n"
        "async def run_chat(message: str, deps: PlatformDeps) -> str:\n"
        "    agent = Agent(platform_model('support.fast'), deps_type=PlatformDeps)\n"
        "\n"
        "    @agent.tool\n"
        "    async def whoami(ctx: RunContext[PlatformDeps]) -> str:\n"
        "        return current_user(ctx).actor_id\n"
        "\n"
        "    return 'registered'\n",
    )

    class Runtime:
        def require_permission(self, deps: PlatformDeps, permission: str) -> None:
            return None

        def current_user(self, deps: PlatformDeps) -> PlatformActor:
            return PlatformActor(actor_id=deps.actor_id, display_name="Local Builder", role="builder")

        def database(self, name: str, deps: PlatformDeps):
            raise AssertionError("database is not used")

        def service(self, name: str, deps: PlatformDeps):
            raise AssertionError("service is not used")

        def record_feedback(self, feedback, deps=None):
            raise AssertionError("feedback is not used")

    deps = PlatformDeps(
        prototype_run_id="run_123",
        trace_id="trace_123",
        prototype_namespace="support.local.support_agent",
        prototype_version_id="version_123",
        environment="dev",
        actor_id="local_builder",
        session_id="session_123",
        model_alias="support.fast",
        permission_snapshot_id="perm_123",
        litellm_virtual_key_ref="env:PLATFORM_LITELLM_VIRTUAL_KEY_SUPPORT_AGENT",
    )
    monkeypatch.setenv("PLATFORM_REGISTRATION_DRY_RUN", "1")
    entrypoint = load_runtime_entrypoint(root)

    async def run() -> str:
        with platform_context(deps), platform_runtime(Runtime()):
            return await entrypoint("hello", deps)

    assert asyncio.run(run()) == "registered"


def test_dry_run_import_restores_existing_env_on_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "support_agent"
    _write_module(root, "VALUE = 1\n")
    monkeypatch.setenv("PLATFORM_REGISTRATION_DRY_RUN", "existing")

    with pytest.raises(PlatformError):
        dry_run_import(root)

    assert os.environ["PLATFORM_REGISTRATION_DRY_RUN"] == "existing"


def test_dry_run_import_clears_env_when_previously_unset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "support_agent"
    _write_module(
        root,
        "async def run_chat(message, deps):\n"
        "    return message\n",
    )
    monkeypatch.delenv("PLATFORM_REGISTRATION_DRY_RUN", raising=False)

    dry_run_import(root)

    assert "PLATFORM_REGISTRATION_DRY_RUN" not in os.environ


def test_dry_run_import_wraps_import_time_failure(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    _write_module(root, "raise RuntimeError('boom')\n")

    with pytest.raises(PlatformError) as exc:
        dry_run_import(root)

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "imported" in exc.value.message


@pytest.mark.parametrize(
    "source",
    [
        "async def run_chat():\n    return 'missing args'\n",
        "async def run_chat(message):\n    return message\n",
        "async def run_chat(message, *, deps):\n    return message\n",
    ],
)
def test_dry_run_import_rejects_entrypoint_with_wrong_signature(tmp_path: Path, source: str) -> None:
    root = tmp_path / "support_agent"
    _write_module(root, source)

    with pytest.raises(PlatformError) as exc:
        dry_run_import(root)

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "message, deps" in exc.value.message
