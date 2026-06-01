from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar
import os
from types import MappingProxyType
from typing import Iterator

from pydantic import BaseModel, ConfigDict, field_serializer, field_validator


class PlatformDeps(BaseModel):
    model_config = ConfigDict(frozen=True)

    prototype_run_id: str
    trace_id: str
    prototype_namespace: str
    prototype_version_id: str
    environment: str
    actor_id: str
    session_id: str
    model_alias: str
    permission_snapshot_id: str
    litellm_virtual_key_ref: str
    mlflow_run_id: str | None = None
    mlflow_trace_id: str | None = None
    request_timeout_ms: int | None = None
    redaction_policy_snapshot: Mapping[str, str] | None = None

    @field_validator("redaction_policy_snapshot", mode="after")
    @classmethod
    def _freeze_redaction_policy_snapshot(
        cls,
        value: Mapping[str, str] | None,
    ) -> Mapping[str, str] | None:
        if value is None:
            return None
        return MappingProxyType(dict(value))

    @field_serializer("redaction_policy_snapshot")
    def _serialize_redaction_policy_snapshot(
        self,
        value: Mapping[str, str] | None,
    ) -> dict[str, str] | None:
        if value is None:
            return None
        return dict(value)


_current_deps: ContextVar[PlatformDeps | None] = ContextVar("platform_deps", default=None)


def current_deps() -> PlatformDeps | None:
    return _current_deps.get()


@contextmanager
def platform_context(deps: PlatformDeps) -> Iterator[PlatformDeps]:
    token = _current_deps.set(deps)
    try:
        yield deps
    finally:
        _current_deps.reset(token)


def registration_dry_run_enabled() -> bool:
    return os.getenv("PLATFORM_REGISTRATION_DRY_RUN") == "1"
