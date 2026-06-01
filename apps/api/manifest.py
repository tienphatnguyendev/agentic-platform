from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any
from typing import Protocol

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from platform_sdk.errors import PlatformError


NAME_RE = re.compile(r"^[a-z0-9_]+$")
NAMESPACE_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+\.[a-z0-9_]+$")
ALLOWED_TOP_LEVEL = {
    "name",
    "namespace",
    "display_name",
    "owner",
    "environment",
    "model_alias",
    "risk_level",
    "data_classification",
    "auth_required",
    "tools",
    "evaluation",
    "dashboard",
    "promotion",
    "extensions",
}


class MetadataLookup(Protocol):
    def owner_exists(self, actor_id: str) -> bool:
        raise NotImplementedError

    def model_alias_enabled(self, alias: str) -> bool:
        raise NotImplementedError

    def connector_enabled(self, connector_name: str) -> bool:
        raise NotImplementedError


@dataclass(frozen=True)
class ManifestLookup:
    lookup: MetadataLookup

    def owner_exists(self, actor_id: str) -> bool:
        return self.lookup.owner_exists(actor_id)

    def model_alias_enabled(self, alias: str) -> bool:
        return self.lookup.model_alias_enabled(alias)

    def connector_enabled(self, connector_name: str) -> bool:
        return self.lookup.connector_enabled(connector_name)


class ToolManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: str
    mode: str
    connector_name: str = Field(default="")
    connector_action: str = Field(default="")

    @model_validator(mode="after")
    def split_tool_name(self) -> ToolManifest:
        if "." not in self.name:
            raise ValueError("tool name must use connector.action syntax")
        connector, action = self.name.split(".", 1)
        if not connector or not action:
            raise ValueError("tool name must include non-empty connector and action")
        object.__setattr__(self, "connector_name", connector)
        object.__setattr__(self, "connector_action", action)
        return self


class EvaluationManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack: str
    minimum_cases: int
    latency_threshold_ms: int


class DashboardManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baseline_manual_minutes: int


class PromotionManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: str
    notes: str


class PrototypeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    namespace: str
    display_name: str
    owner: str
    environment: str
    model_alias: str
    risk_level: str
    data_classification: str
    auth_required: bool
    tools: list[ToolManifest]
    evaluation: EvaluationManifest
    dashboard: DashboardManifest
    promotion: PromotionManifest
    extensions: dict[str, object] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not NAME_RE.match(value):
            raise ValueError("name must use lowercase letters, numbers, and underscores")
        return value

    @field_validator("namespace")
    @classmethod
    def validate_namespace(cls, value: str) -> str:
        if not NAMESPACE_RE.match(value):
            raise ValueError("namespace must match domain.workflow.asset")
        return value


def _configuration_error(message: str, details: dict[str, object]) -> PlatformError:
    return PlatformError(
        error_code="CONFIGURATION_ERROR",
        message=message,
        component="manifest",
        retryable=False,
        details=details,
    )


def _read_manifest(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise _configuration_error("prototype.yaml is required", {"path": str(path)}) from exc
    except UnicodeDecodeError as exc:
        raise _configuration_error("prototype.yaml must use valid UTF-8 encoding", {"path": str(path)}) from exc
    except yaml.YAMLError as exc:
        raise _configuration_error("prototype.yaml contains invalid YAML", {"path": str(path)}) from exc

    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise _configuration_error("prototype.yaml must contain a mapping", {"path": str(path)})
    return raw


def _safe_validation_errors(exc: ValidationError) -> list[dict[str, object]]:
    return [
        {
            "type": str(error.get("type", "validation_error")),
            "loc": [str(part) for part in error.get("loc", ())],
            "msg": str(error.get("msg", "validation error")),
        }
        for error in exc.errors(include_input=False)
    ]


def _validation_message(exc: ValidationError) -> str:
    fields = []
    for error in _safe_validation_errors(exc):
        location = ".".join(error["loc"])
        if location:
            fields.append(location)
    if not fields:
        return "manifest validation failed"
    return f"manifest validation failed: {', '.join(sorted(set(fields)))}"


def load_and_validate_manifest(prototype_root: Path, lookup: ManifestLookup) -> PrototypeManifest:
    path = prototype_root / "prototype.yaml"
    raw = _read_manifest(path)
    unknown_fields = sorted(set(raw) - ALLOWED_TOP_LEVEL)
    if unknown_fields:
        raise _configuration_error(
            f"Unknown top-level manifest fields: {', '.join(unknown_fields)}",
            {"fields": unknown_fields},
        )

    try:
        manifest = PrototypeManifest.model_validate(raw)
    except ValidationError as exc:
        raise _configuration_error(
            _validation_message(exc),
            {"path": str(path), "errors": _safe_validation_errors(exc)},
        ) from exc

    if manifest.name != prototype_root.name:
        raise _configuration_error("manifest name must match prototype directory", {"name": manifest.name})
    if manifest.environment != "dev":
        raise _configuration_error("environment must be dev", {"environment": manifest.environment})
    if manifest.risk_level not in {"low", "medium", "high"}:
        raise _configuration_error(
            "risk_level must be low, medium, or high",
            {"risk_level": manifest.risk_level},
        )
    if manifest.promotion.target not in {"local_only", "team_hardening_candidate", "ready_for_uat_spec"}:
        raise _configuration_error(
            "promotion.target is not allowed",
            {"target": manifest.promotion.target},
        )
    if manifest.evaluation.minimum_cases < 5:
        raise _configuration_error(
            "evaluation.minimum_cases must be at least 5",
            {"minimum_cases": manifest.evaluation.minimum_cases},
        )
    if not lookup.owner_exists(manifest.owner):
        raise _configuration_error("owner does not exist in local identities", {"owner": manifest.owner})
    if not lookup.model_alias_enabled(manifest.model_alias):
        raise _configuration_error("model_alias is unknown or disabled", {"model_alias": manifest.model_alias})

    for tool in manifest.tools:
        if tool.mode == "write":
            raise _configuration_error("raw write mode is not allowed", {"tool": tool.name})
        if tool.mode not in {"read", "proposed_write", "local_custom_event"}:
            raise _configuration_error("tool mode is not allowed", {"tool": tool.name, "mode": tool.mode})
        if not lookup.connector_enabled(tool.connector_name):
            raise _configuration_error("connector is unknown or disabled", {"connector": tool.connector_name})

    return manifest
