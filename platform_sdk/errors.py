from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any


SECRET_KEYS = ("secret", "key", "token", "password", "credential")
_EXTRA_SENSITIVE_KEYS = ("authorization", "cookie")
_REDACTED = "[REDACTED]"
_AUTH_VALUE_PATTERN = re.compile(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
_SECRET_VALUE_PATTERN = re.compile(r"\bsk-[A-Za-z0-9][A-Za-z0-9._-]*")


def _is_sensitive_key(key: object) -> bool:
    if not isinstance(key, str):
        return False
    normalized = key.lower()
    return any(part in normalized for part in SECRET_KEYS) or any(
        part in normalized for part in _EXTRA_SENSITIVE_KEYS
    )


def _redact_string(value: str) -> str:
    redacted = _AUTH_VALUE_PATTERN.sub(lambda match: f"{match.group(1)} {_REDACTED}", value)
    return _SECRET_VALUE_PATTERN.sub(_REDACTED, redacted)


def redact_sensitive_text(value: str) -> str:
    return _redact_string(value)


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
    if isinstance(value, str):
        return _redact_string(value)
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
        self.message = _redact_string(self.message)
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
