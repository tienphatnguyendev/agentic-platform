from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.manifest import ManifestLookup, load_and_validate_manifest
from platform_sdk.errors import PlatformError


class FakeLookup:
    def __init__(self) -> None:
        self.identities = {"local_builder"}
        self.aliases = {"support.fast"}
        self.connectors = {"support-kb", "jira"}

    def owner_exists(self, actor_id: str) -> bool:
        return actor_id in self.identities

    def model_alias_enabled(self, alias: str) -> bool:
        return alias in self.aliases

    def connector_enabled(self, connector_name: str) -> bool:
        return connector_name in self.connectors


def _write_manifest(tmp_path: Path, body: str) -> Path:
    root = tmp_path / "support_agent"
    root.mkdir()
    (root / "prototype.yaml").write_text(body)
    return root


VALID_MANIFEST = """
name: support_agent
namespace: support.local.support_agent
display_name: Support Agent
owner: local_builder
environment: dev
model_alias: support.fast
risk_level: low
data_classification: sample
auth_required: true
tools:
  - name: support-kb.search
    kind: database
    mode: read
  - name: jira.create_ticket
    kind: service
    mode: proposed_write
evaluation:
  pack: support_agent_default
  minimum_cases: 5
  latency_threshold_ms: 8000
dashboard:
  baseline_manual_minutes: 10
promotion:
  target: local_only
  notes: Not approved for UAT or production.
"""


def test_load_and_validate_manifest_accepts_support_agent(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, VALID_MANIFEST)

    manifest = load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert manifest.name == "support_agent"
    assert manifest.namespace == "support.local.support_agent"
    assert manifest.tools[0].connector_name == "support-kb"
    assert manifest.tools[0].connector_action == "search"


@pytest.mark.parametrize(
    ("replacement", "error_fragment"),
    [
        ("namespace: support", "namespace"),
        ("environment: prod", "environment"),
        ("risk_level: critical", "risk_level"),
        ("model_alias: missing.alias", "model_alias"),
        ("owner: missing_owner", "owner"),
        ("mode: write", "mode"),
    ],
)
def test_manifest_validation_rejects_invalid_governance_fields(
    tmp_path: Path,
    replacement: str,
    error_fragment: str,
) -> None:
    text = VALID_MANIFEST
    for line in VALID_MANIFEST.splitlines():
        if replacement.split(":", 1)[0] == line.strip().split(":", 1)[0]:
            text = text.replace(line, f"{line[: len(line) - len(line.lstrip())]}{replacement}")
            break
    root = _write_manifest(tmp_path, text)

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert error_fragment in exc.value.message


def test_manifest_rejects_unknown_top_level_fields(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, VALID_MANIFEST + "\nextra_field: nope\n")

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "extra_field" in exc.value.message
