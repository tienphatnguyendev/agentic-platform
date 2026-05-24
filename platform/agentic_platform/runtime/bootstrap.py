from __future__ import annotations

from typing import Union

from agentic_platform.gateway.providers import MockModelProvider, RealModeModelProvider
from agentic_platform.gateway.service import GatewayService
from agentic_platform.observability.mlflow_adapter import MlflowTraceRecorder, NoOpTraceRecorder, TraceRecorder
from agentic_platform.runtime.config import GatewayModelMode, RuntimeConfig, StoreBackend
from agentic_platform.storage.memory import InMemoryPlatformStore
from agentic_platform.storage.supabase_store import SupabasePlatformStore


PlatformStore = Union[InMemoryPlatformStore, SupabasePlatformStore]


def build_platform_store(config: RuntimeConfig) -> PlatformStore:
    if config.store_backend == StoreBackend.MEMORY:
        return InMemoryPlatformStore()
    return SupabasePlatformStore.from_credentials(
        url=config.supabase_url or "",
        service_role_key=config.supabase_service_role_key or "",
    )


def build_trace_recorder(config: RuntimeConfig) -> TraceRecorder:
    if config.mlflow_tracking_uri:
        return MlflowTraceRecorder(config.mlflow_tracking_uri)
    return NoOpTraceRecorder()


def build_gateway_service(config: RuntimeConfig, store: PlatformStore) -> GatewayService:
    model_provider = MockModelProvider() if config.gateway_model_mode == GatewayModelMode.MOCK else RealModeModelProvider()
    trace_recorder = build_trace_recorder(config)
    return GatewayService(store=store, model_provider=model_provider, trace_recorder=trace_recorder)
