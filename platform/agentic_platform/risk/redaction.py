from enum import Enum
from typing import Any, Optional


class RedactionStrategy(str, Enum):
    REDACT_TO_MARKER = "redact_to_marker"
    REFERENCE_ONLY = "reference_only"
    DROP = "drop"


def redact_sensitive_data(value: Any, strategy: RedactionStrategy, *, marker: str = "[redacted]", reference_id: Optional[str] = None) -> Any:
    del value
    if strategy == RedactionStrategy.REDACT_TO_MARKER:
        return marker
    if strategy == RedactionStrategy.REFERENCE_ONLY:
        if not reference_id:
            raise ValueError("reference_id is required for reference_only redaction")
        return {"reference_id": reference_id}
    if strategy == RedactionStrategy.DROP:
        return None
    raise ValueError(f"Unsupported redaction strategy: {strategy}")
