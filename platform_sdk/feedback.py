from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from platform_sdk.runtime import require_deps, require_runtime


def record_feedback(
    feedback: Mapping[str, Any],
    *,
    ctx: object | None = None,
) -> dict[str, object]:
    deps = require_deps(ctx)
    return require_runtime().record_feedback(feedback, deps)
