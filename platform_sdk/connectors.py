from __future__ import annotations

from typing import Any

from platform_sdk.runtime import require_deps, require_runtime


def get_database(name: str, *, ctx: object | None = None) -> Any:
    deps = require_deps(ctx)
    return require_runtime().database(name, deps)


def get_service(name: str, *, ctx: object | None = None) -> Any:
    deps = require_deps(ctx)
    return require_runtime().service(name, deps)
