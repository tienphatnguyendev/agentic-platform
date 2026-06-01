from __future__ import annotations

import json
from pathlib import Path

import pytest

from apps.api.manifest import ManifestLookup, load_and_validate_manifest
from platform_sdk.errors import PlatformError


class FakeLookup:
    def __init__(self) -> None:
        self.identities = {"local_builder"}
        self.aliases = {"support.fast"}
        self.connectors = {"support-kb", "jira", "slack"}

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
  - name: slack.notify
    kind: service
    mode: local_custom_event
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
    assert {
        (tool.connector_name, tool.connector_action, tool.kind, tool.mode)
        for tool in manifest.tools
    } == {
        ("support-kb", "search", "database", "read"),
        ("jira", "create_ticket", "service", "proposed_write"),
        ("slack", "notify", "service", "local_custom_event"),
    }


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


def test_manifest_rejects_malformed_yaml_with_platform_error(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, "name: [unterminated\n")

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "YAML" in exc.value.message


def test_manifest_rejects_invalid_encoding_with_platform_error(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    root.mkdir()
    (root / "prototype.yaml").write_bytes(b"\xff\xfe\xfa")

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "encoding" in exc.value.message


def test_manifest_rejects_missing_file_with_platform_error(tmp_path: Path) -> None:
    root = tmp_path / "support_agent"
    root.mkdir()

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "prototype.yaml" in exc.value.message


@pytest.mark.parametrize("body", ["not-a-mapping\n", "- name: support_agent\n", "false\n", "0\n"])
def test_manifest_rejects_non_mapping_yaml_with_platform_error(tmp_path: Path, body: str) -> None:
    root = _write_manifest(tmp_path, body)

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "mapping" in exc.value.message


def test_manifest_validation_error_does_not_expose_raw_secret_input(tmp_path: Path) -> None:
    root = _write_manifest(
        tmp_path,
        VALID_MANIFEST.replace("minimum_cases: 5", "minimum_cases: sk-secret-case"),
    )

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "minimum_cases" in exc.value.message
    assert "sk-secret-case" not in exc.value.message
    assert "sk-secret-case" not in repr(exc.value.to_dict())


def test_manifest_rejects_empty_tool_action(tmp_path: Path) -> None:
    root = _write_manifest(tmp_path, VALID_MANIFEST.replace("support-kb.search", "support-kb."))

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    assert exc.value.error_code == "CONFIGURATION_ERROR"
    assert "tool" in exc.value.message


@pytest.mark.parametrize(
    "body",
    [
        VALID_MANIFEST.replace("namespace: support.local.support_agent", "namespace: support"),
        VALID_MANIFEST.replace("support-kb.search", "support-kb."),
    ],
)
def test_manifest_validation_errors_are_json_serializable(tmp_path: Path, body: str) -> None:
    root = _write_manifest(tmp_path, body)

    with pytest.raises(PlatformError) as exc:
        load_and_validate_manifest(root, ManifestLookup(FakeLookup()))

    json.dumps(exc.value.to_dict())
