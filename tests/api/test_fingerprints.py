from __future__ import annotations

from pathlib import Path

from apps.api.fingerprints import fingerprint_prototype
from platform_sdk.errors import PlatformError


def _prototype(tmp_path: Path) -> Path:
    root = tmp_path / "support_agent"
    (root / "evals").mkdir(parents=True)
    (root / "prototype.yaml").write_text("name: support_agent\n")
    (root / "prototype.py").write_text("async def run_chat(message, deps):\n    return message\n")
    (root / "evals" / "cases.yaml").write_text("cases: []\n")
    return root


def test_fingerprint_is_stable_for_same_files(tmp_path: Path) -> None:
    root = _prototype(tmp_path)

    first = fingerprint_prototype(root)
    second = fingerprint_prototype(root)

    assert first.fingerprint == second.fingerprint
    assert first.source_snapshot["files"] == second.source_snapshot["files"]


def test_fingerprint_changes_when_source_changes(tmp_path: Path) -> None:
    root = _prototype(tmp_path)
    first = fingerprint_prototype(root)

    (root / "prototype.py").write_text("async def run_chat(message, deps):\n    return 'changed'\n")
    second = fingerprint_prototype(root)

    assert first.fingerprint != second.fingerprint


def test_fingerprint_requires_expected_source_files(tmp_path: Path) -> None:
    root = _prototype(tmp_path)
    (root / "evals" / "cases.yaml").unlink()

    try:
        fingerprint_prototype(root)
    except PlatformError as exc:
        assert exc.error_code == "CONFIGURATION_ERROR"
        assert "evals/cases.yaml" in exc.message
    else:
        raise AssertionError("expected PlatformError")
