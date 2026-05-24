from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol


@dataclass(frozen=True)
class ModelProviderResult:
    status: str
    metadata: Mapping[str, object]


class ModelProvider(Protocol):
    mode: str

    def generate(self, *, prompt_ref: str, input_ref: str, trace_id: str) -> ModelProviderResult:
        ...


class MockModelProvider:
    mode = "mock"

    def generate(self, *, prompt_ref: str, input_ref: str, trace_id: str) -> ModelProviderResult:
        del prompt_ref, input_ref, trace_id
        return ModelProviderResult(
            status="mock_completed",
            metadata={"latency_ms": 25, "input_tokens": 0, "output_tokens": 0, "cost_estimate": None},
        )


class RealModeModelProvider:
    mode = "real"

    def generate(self, *, prompt_ref: str, input_ref: str, trace_id: str) -> ModelProviderResult:
        del prompt_ref, input_ref, trace_id
        # Real Claude API calls are deferred for staged smoke tests.
        return ModelProviderResult(
            status="real_mode_dry_run",
            metadata={"latency_ms": 25, "input_tokens": 0, "output_tokens": 0, "cost_estimate": None},
        )
