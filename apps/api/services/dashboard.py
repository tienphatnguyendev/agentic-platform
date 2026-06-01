from __future__ import annotations

from collections import Counter
from datetime import datetime
from statistics import median
from typing import Any

from apps.api.storage.supabase_store import SupabasePlatformStore


class DashboardService:
    def __init__(self, store: SupabasePlatformStore) -> None:
        self.store = store

    def summary(self, prototype_name: str | None = None) -> dict[str, Any]:
        runs = self.store.all_runs_for_dashboard(prototype_name=prototype_name)
        evaluations = self.store.list_evaluation_runs(prototype_name=prototype_name, limit=1)
        statuses = Counter(str(run.get("status")) for run in runs)
        errors = Counter(str(run.get("error_code")) for run in runs if run.get("error_code"))
        latencies = [self._latency_ms(run) for run in runs]
        latencies = [value for value in latencies if value is not None]
        latest_eval = evaluations[0] if evaluations else {}
        return {
            "usage": {
                "run_count": len(runs),
                "succeeded_count": statuses.get("succeeded", 0),
                "failed_count": statuses.get("failed", 0),
            },
            "latency": {
                "p50_ms": self._percentile(latencies, 0.50),
                "p95_ms": self._percentile(latencies, 0.95),
            },
            "errors": dict(errors),
            "auth_denials": {"count": errors.get("AUTH_DENIED", 0) + errors.get("AUTH_REQUIRED", 0)},
            "proposed_actions": {"proposed": 0, "confirmed_local_only": 0, "rejected": 0},
            "action_decisions": {"count": 0},
            "feedback": {"thumbs_up": 0, "thumbs_down": 0, "neutral": 0, "eval_candidates": 0},
            "evaluations": {
                "latest_status": latest_eval.get("status"),
                "latest_pass_rate": latest_eval.get("pass_rate"),
                "latest_evaluation_run_id": latest_eval.get("evaluation_run_id"),
            },
        }

    def recent_runs(self, prototype_name: str | None = None, limit: int = 25) -> list[dict[str, Any]]:
        return self.store.recent_runs(prototype_name=prototype_name, limit=limit)

    def errors(self, prototype_name: str | None = None) -> list[dict[str, Any]]:
        rows = self.store.error_rows_for_dashboard(prototype_name=prototype_name)
        counts = Counter(str(row["error_code"]) for row in rows)
        return [{"error_code": error_code, "count": count} for error_code, count in sorted(counts.items())]

    def _latency_ms(self, run: dict[str, Any]) -> int | None:
        started_at = run.get("started_at")
        completed_at = run.get("completed_at")
        if not started_at or not completed_at:
            return None
        start = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(completed_at).replace("Z", "+00:00"))
        return int((end - start).total_seconds() * 1000)

    def _percentile(self, values: list[int], fraction: float) -> int | None:
        if not values:
            return None
        if fraction == 0.50:
            return int(median(values))
        ordered = sorted(values)
        index = min(len(ordered) - 1, int(round((len(ordered) - 1) * fraction)))
        return ordered[index]
