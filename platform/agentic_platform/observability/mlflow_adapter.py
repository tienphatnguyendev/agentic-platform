from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Protocol


class TraceRecorder(Protocol):
    def record_model_call(
        self,
        *,
        trace_id: str,
        prompt_version_namespace: str,
        model_route_namespace: str,
        metadata: Mapping[str, object],
    ) -> str:
        ...


class NoOpTraceRecorder:
    def record_model_call(
        self,
        *,
        trace_id: str,
        prompt_version_namespace: str,
        model_route_namespace: str,
        metadata: Mapping[str, object],
    ) -> str:
        del prompt_version_namespace, model_route_namespace, metadata
        return f"mlflow://traces/{trace_id}"


@dataclass(frozen=True)
class MlflowTraceRecorder:
    tracking_uri: str

    def record_model_call(
        self,
        *,
        trace_id: str,
        prompt_version_namespace: str,
        model_route_namespace: str,
        metadata: Mapping[str, object],
    ) -> str:
        try:
            import mlflow
        except ModuleNotFoundError as exc:
            raise RuntimeError("mlflow is required to use MlflowTraceRecorder") from exc

        mlflow.set_tracking_uri(self.tracking_uri)
        with mlflow.start_run(run_name=trace_id, nested=True) as run:
            mlflow.set_tag("trace_id", trace_id)
            mlflow.set_tag("prompt_version_namespace", prompt_version_namespace)
            mlflow.set_tag("model_route_namespace", model_route_namespace)
            for key, value in metadata.items():
                if isinstance(value, str):
                    mlflow.log_param(key, value)
                elif isinstance(value, (int, float)):
                    mlflow.log_metric(key, float(value))
            return f"mlflow://runs/{run.info.run_id}"
