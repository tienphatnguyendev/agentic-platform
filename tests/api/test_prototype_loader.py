from __future__ import annotations

import os
from pathlib import Path

import pytest

from apps.api.prototype_loader import dry_run_import, load_runtime_entrypoint
from platform_sdk.errors import PlatformError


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
