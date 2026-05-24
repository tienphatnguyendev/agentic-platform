from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Optional

from agentic_platform.contracts.enums import Environment


class StoreBackend(str, Enum):
    MEMORY = "memory"
    SUPABASE = "supabase"


class GatewayModelMode(str, Enum):
    MOCK = "mock"
    REAL = "real"


def _parse_environment(value: str) -> Environment:
    try:
        return Environment(value)
    except ValueError as exc:
        raise ValueError(f"Unsupported AGENTIC_ENVIRONMENT: {value}") from exc


def _parse_store_backend(value: str) -> StoreBackend:
    try:
        return StoreBackend(value)
    except ValueError as exc:
        raise ValueError(f"Unsupported PLATFORM_STORE_BACKEND: {value}") from exc


def _parse_gateway_model_mode(value: str) -> GatewayModelMode:
    try:
        return GatewayModelMode(value)
    except ValueError as exc:
        raise ValueError(f"Unsupported GATEWAY_MODEL_MODE: {value}") from exc


@dataclass(frozen=True)
class RuntimeConfig:
    environment: Environment
    store_backend: StoreBackend
    supabase_url: Optional[str]
    supabase_service_role_key: Optional[str]
    mlflow_tracking_uri: Optional[str]
    gateway_model_mode: GatewayModelMode
    policy_version: str

    @property
    def source_of_truth(self) -> str:
        return "supabase"

    @property
    def evidence_layer(self) -> str:
        return "mlflow"

    def validate(self) -> None:
        if not self.policy_version:
            raise ValueError("POLICY_VERSION must be set")
        if self.store_backend == StoreBackend.SUPABASE:
            if not self.supabase_url:
                raise ValueError("SUPABASE_URL is required when PLATFORM_STORE_BACKEND=supabase")
            if not self.supabase_service_role_key:
                raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required when PLATFORM_STORE_BACKEND=supabase")


def load_runtime_config(environ: Optional[Mapping[str, str]] = None) -> RuntimeConfig:
    values = dict(os.environ if environ is None else environ)
    config = RuntimeConfig(
        environment=_parse_environment(values.get("AGENTIC_ENVIRONMENT", Environment.DEV.value)),
        store_backend=_parse_store_backend(values.get("PLATFORM_STORE_BACKEND", StoreBackend.MEMORY.value)),
        supabase_url=values.get("SUPABASE_URL") or None,
        supabase_service_role_key=values.get("SUPABASE_SERVICE_ROLE_KEY") or None,
        mlflow_tracking_uri=values.get("MLFLOW_TRACKING_URI") or None,
        gateway_model_mode=_parse_gateway_model_mode(values.get("GATEWAY_MODEL_MODE", GatewayModelMode.MOCK.value)),
        policy_version=values.get("POLICY_VERSION", "policy_v1"),
    )
    config.validate()
    return config
