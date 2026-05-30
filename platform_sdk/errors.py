from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


_SENSITIVE_KEY_PARTS = ("secret", "key", "token", "password", "credential")
_REDACTED = "[REDACTED]"


def _is_sensitive_key(key: object) -> bool:
    return isinstance(key, str) and any(part in key.lower() for part in _SENSITIVE_KEY_PARTS)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _REDACTED if _is_sensitive_key(key) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact(item) for item in value)
    return value


@dataclass
class PlatformError(Exception):
    error_code: str
    message: str
    component: str
    retryable: bool = False
    prototype_namespace: str | None = None
    prototype_run_id: str | None = None
    trace_id: str | None = None
    audit_event_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "error_code": self.error_code,
                "message": self.message,
                "component": self.component,
                "retryable": self.retryable,
                "prototype_namespace": self.prototype_namespace,
                "prototype_run_id": self.prototype_run_id,
                "trace_id": self.trace_id,
                "audit_event_id": self.audit_event_id,
                "details": _redact(self.details),
            }
        }
