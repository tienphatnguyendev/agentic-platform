from __future__ import annotations

from pathlib import Path
import re
from typing import Protocol

from apps.api.services.registration import RegistrationService
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


PROTOTYPE_NAME_RE = re.compile(r"^[a-z0-9_]+$")


class RegistrationServiceProtocol(Protocol):
    def list_prototypes(self) -> list[dict[str, object]]:
        raise NotImplementedError

    def register(self, name: str) -> dict[str, object]:
        raise NotImplementedError


def _default_service() -> RegistrationService:
    root = Path(__file__).resolve().parents[2]
    return RegistrationService(
        store=SupabasePlatformStore.from_env(),
        prototypes_root=root / "prototypes",
    )


def _print_error(error: PlatformError) -> None:
    body = error.to_dict()["error"]
    print(f"issue {body['error_code']}: {body['message']}")


def _safe_ref(value: object) -> object:
    text = str(value)
    if text.startswith("env:"):
        return text
    return "[REDACTED]"


def _validate_name(name: str) -> None:
    if not PROTOTYPE_NAME_RE.match(name):
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="Prototype name must use lowercase letters, numbers, and underscores",
            component="prototype_cli",
            retryable=False,
            details={"name": name},
        )


def prototype_list(service: RegistrationServiceProtocol | None = None) -> int:
    try:
        selected = service or _default_service()
        prototypes = selected.list_prototypes()
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print("name namespace model_alias active_version_id")
    for prototype in prototypes:
        print(
            f"{prototype['name']} {prototype['namespace']} "
            f"{prototype['model_alias']} {prototype.get('active_version_id')}"
        )
    return 0


def prototype_register(name: str, service: RegistrationServiceProtocol | None = None) -> int:
    try:
        _validate_name(name)
        selected = service or _default_service()
        result = selected.register(name)
    except PlatformError as exc:
        _print_error(exc)
        return 1

    print(f"registered {result['name']}")
    print(f"namespace {result['namespace']}")
    print(f"prototype_version_id {result['prototype_version_id']}")
    print(f"fingerprint {result['fingerprint']}")
    print(f"idempotent {result['idempotent']}")
    print(f"model_alias {result['model_alias']}")
    print(f"litellm_virtual_key_ref {_safe_ref(result['litellm_virtual_key_ref'])}")
    print(f"audit_event_id {result['audit_event_id']}")
    return 0
