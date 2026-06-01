from __future__ import annotations

import importlib.util
import inspect
import os
from pathlib import Path
import sys
import threading
from types import ModuleType
from uuid import uuid4

from platform_sdk.errors import PlatformError


_DRY_RUN_IMPORT_LOCK = threading.Lock()


def _configuration_error(message: str, prototype_root: Path) -> PlatformError:
    return PlatformError(
        error_code="CONFIGURATION_ERROR",
        message=message,
        component="prototype_loader",
        retryable=False,
        details={"prototype_root": str(prototype_root)},
    )


def _import_module(prototype_root: Path) -> ModuleType:
    path = prototype_root / "prototype.py"
    if not path.exists():
        raise _configuration_error("prototype.py is required", prototype_root)
    module_name = f"platform_prototype_{prototype_root.name}_{uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise _configuration_error("prototype.py could not be imported", prototype_root)
    module = importlib.util.module_from_spec(spec)
    previous_module = sys.modules.get(module_name)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        if previous_module is None:
            sys.modules.pop(module_name, None)
        else:
            sys.modules[module_name] = previous_module
        raise _configuration_error("prototype.py could not be imported", prototype_root) from exc
    return module


def _entrypoint(module: ModuleType, prototype_root: Path):
    run_chat = getattr(module, "run_chat", None)
    if run_chat is None or not inspect.iscoroutinefunction(run_chat):
        raise _configuration_error("prototype.py must define async run_chat(message, deps)", prototype_root)
    parameters = list(inspect.signature(run_chat).parameters.values())
    expected_names = ["message", "deps"]
    allowed_kinds = {inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.POSITIONAL_ONLY}
    if [parameter.name for parameter in parameters] != expected_names or any(
        parameter.kind not in allowed_kinds for parameter in parameters
    ):
        raise _configuration_error("prototype.py must define async run_chat(message, deps)", prototype_root)
    return run_chat


def dry_run_import(prototype_root: Path) -> ModuleType:
    with _DRY_RUN_IMPORT_LOCK:
        previous = os.environ.get("PLATFORM_REGISTRATION_DRY_RUN")
        os.environ["PLATFORM_REGISTRATION_DRY_RUN"] = "1"
        try:
            module = _import_module(prototype_root)
            _entrypoint(module, prototype_root)
            return module
        finally:
            if previous is None:
                os.environ.pop("PLATFORM_REGISTRATION_DRY_RUN", None)
            else:
                os.environ["PLATFORM_REGISTRATION_DRY_RUN"] = previous


def load_runtime_entrypoint(prototype_root: Path):
    module = _import_module(prototype_root)
    return _entrypoint(module, prototype_root)
