from __future__ import annotations

from typing import Any
import os

from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.openai import OpenAIProvider

from platform_sdk.context import PlatformDeps, current_deps, registration_dry_run_enabled
from platform_sdk.errors import PlatformError


def _proxy_base_url() -> str:
    raw = os.getenv("LITELLM_PROXY_URL")
    if not raw:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="LITELLM_PROXY_URL is required for platform_model",
            component="platform_sdk",
            retryable=True,
        )
    normalized = raw.rstrip("/")
    if normalized.endswith("/v1"):
        return normalized
    return f"{normalized}/v1"


def _env_name_from_ref(ref: str) -> str:
    prefix = "env:"
    if not ref.startswith(prefix):
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="LiteLLM virtual-key reference must use env:NAME syntax in local mode",
            component="platform_sdk",
            retryable=False,
            details={"litellm_virtual_key_ref": ref},
        )
    env_name = ref[len(prefix) :]
    if not env_name:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="LiteLLM virtual-key reference must include an env var name",
            component="platform_sdk",
            retryable=False,
            details={"litellm_virtual_key_ref": ref},
        )
    return env_name


def _virtual_key(deps: PlatformDeps) -> str:
    env_name = _env_name_from_ref(deps.litellm_virtual_key_ref)
    value = os.getenv(env_name)
    if not value:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message=f"{env_name} is required for the prototype LiteLLM route",
            component="platform_sdk",
            retryable=True,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"litellm_virtual_key_ref": deps.litellm_virtual_key_ref},
        )
    return value


def platform_model(alias: str) -> Any:
    if registration_dry_run_enabled():
        return TestModel(custom_output_text="registration dry run")

    deps = current_deps()
    if deps is None:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message="PlatformDeps context is required for platform_model",
            component="platform_sdk",
            retryable=False,
            details={"model_alias": alias},
        )
    if alias != deps.model_alias:
        raise PlatformError(
            error_code="POLICY_DENIED",
            message="Requested model alias is not allowed for this prototype run",
            component="platform_sdk",
            retryable=False,
            prototype_namespace=deps.prototype_namespace,
            prototype_run_id=deps.prototype_run_id,
            trace_id=deps.trace_id,
            details={"requested_alias": alias, "allowed_alias": deps.model_alias},
        )

    provider = OpenAIProvider(base_url=_proxy_base_url(), api_key=_virtual_key(deps))
    return OpenAIModel(alias, provider=provider)
