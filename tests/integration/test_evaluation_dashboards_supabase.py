from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from supabase import create_client

from apps.api.storage.supabase_store import SupabasePlatformStore


MIGRATION = Path("services/supabase/supabase/migrations/0004_evaluation_dashboards.sql")

REQUIRED_TABLES = {
    "evaluation_runs": (
        "evaluation_run_id",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "actor_id",
        "environment",
        "status",
        "case_count",
        "pass_count",
        "fail_count",
        "error_count",
        "pass_rate",
        "reason_code_counts",
        "mlflow_experiment_id",
        "mlflow_run_id",
        "mlflow_dataset_id",
        "summary_snapshot",
        "error_code",
        "started_at",
        "completed_at",
    ),
    "evaluation_items": (
        "evaluation_item_id",
        "evaluation_run_id",
        "case_id",
        "case_name",
        "case_type",
        "prototype_run_id",
        "trace_id",
        "mlflow_run_id",
        "mlflow_trace_id",
        "status",
        "hard_failure",
        "latency_ms",
        "reason_codes",
        "score_summary",
        "expectations_snapshot",
        "output_snapshot",
    ),
    "evaluation_scores": (
        "evaluation_score_id",
        "evaluation_item_id",
        "scorer_name",
        "scorer_kind",
        "score_value",
        "passed",
        "rationale_redacted",
        "metadata_snapshot",
    ),
    "dashboard_metric_snapshots": (
        "dashboard_metric_snapshot_id",
        "prototype_name",
        "prototype_namespace",
        "prototype_version_id",
        "environment",
        "window_start",
        "window_end",
        "metric_name",
        "metric_value",
        "metric_unit",
        "dimensions",
        "source",
    ),
}


def test_migration_defines_evaluation_dashboard_tables() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    for table, columns in REQUIRED_TABLES.items():
        assert f"create table if not exists {table}" in sql
        for column in columns:
            assert column in sql

    assert "check (status in ('pending', 'running', 'passed', 'failed', 'error'))" in sql
    assert "check (scorer_kind in ('mlflow_builtin', 'mlflow_custom', 'platform_contract'))" in sql
    assert "enable row level security" in sql
    assert "idx_evaluation_runs_prototype_status" in sql
    assert "idx_dashboard_metric_snapshots_lookup" in sql


def test_migration_defines_evaluation_dashboard_integrity_constraints() -> None:
    sql = MIGRATION.read_text(encoding="utf-8")

    for constraint in (
        "check (case_count >= 0)",
        "check (pass_count >= 0)",
        "check (fail_count >= 0)",
        "check (error_count >= 0)",
        "check (pass_rate >= 0 and pass_rate <= 1)",
        "check (latency_ms is null or latency_ms >= 0)",
        "unique (evaluation_item_id, scorer_name)",
        "check (score_value is null or (score_value >= 0 and score_value <= 1))",
        "check (window_end >= window_start)",
        "check (metric_value >= 0)",
    ):
        assert constraint in sql

    assert "ensure_evaluation_item_run_matches" in sql
    assert "evaluation item prototype_run_id must match evaluation run prototype/version/environment" in sql


def _client() -> Any:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        pytest.skip("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for live Supabase tests")
    return create_client(url, key)


@pytest.mark.supabase_live
def test_evaluation_dashboard_tables_exist_live() -> None:
    client = _client()
    for table in REQUIRED_TABLES:
        response = client.table(table).select("*").limit(1).execute()
        assert response.data == [] or isinstance(response.data, list)


class FakeResponse:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class FakeQuery:
    def __init__(self, client: "FakeClient", table: str, operation: str) -> None:
        self.client = client
        self.table = table
        self.operation = operation
        self.payload: dict[str, Any] | None = None
        self.filters: dict[str, Any] = {}

    def insert(self, payload: dict[str, Any]) -> "FakeQuery":
        self.payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> "FakeQuery":
        self.payload = payload
        return self

    def select(self, _columns: str) -> "FakeQuery":
        return self

    def eq(self, column: str, value: Any) -> "FakeQuery":
        self.filters[column] = value
        return self

    def order(self, _column: str, desc: bool = False) -> "FakeQuery":
        return self

    def limit(self, _count: int) -> "FakeQuery":
        return self

    def execute(self) -> FakeResponse:
        if self.operation == "insert":
            assert self.payload is not None
            self.client.rows.setdefault(self.table, []).append(self.payload)
            return FakeResponse([self.payload])
        if self.operation == "update":
            assert self.payload is not None
            key = next(iter(self.filters.items()))
            for row in self.client.rows.setdefault(self.table, []):
                if row.get(key[0]) == key[1]:
                    row.update(self.payload)
            return FakeResponse([])
        rows = list(self.client.rows.get(self.table, []))
        for column, value in self.filters.items():
            rows = [row for row in rows if row.get(column) == value]
        return FakeResponse(rows)


class FakeTable:
    def __init__(self, client: "FakeClient", name: str) -> None:
        self.client = client
        self.name = name

    def insert(self, payload: dict[str, Any]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "insert").insert(payload)

    def update(self, payload: dict[str, Any]) -> FakeQuery:
        return FakeQuery(self.client, self.name, "update").update(payload)

    def select(self, columns: str) -> FakeQuery:
        return FakeQuery(self.client, self.name, "select").select(columns)


class FakeClient:
    def __init__(self) -> None:
        self.rows: dict[str, list[dict[str, Any]]] = {}

    def table(self, name: str) -> FakeTable:
        return FakeTable(self, name)


def test_store_persists_evaluation_records() -> None:
    fake_client = FakeClient()
    store = SupabasePlatformStore(fake_client)  # type: ignore[arg-type]

    evaluation_run_id = store.insert_evaluation_run(
        {
            "prototype_name": "support_agent",
            "prototype_namespace": "support.local.support_agent",
            "prototype_version_id": "version_123",
            "actor_id": "local_builder",
            "environment": "dev",
            "status": "running",
            "case_count": 1,
        }
    )
    item_id = store.insert_evaluation_item(
        {
            "evaluation_run_id": evaluation_run_id,
            "case_id": "support_agent_case_001",
            "case_name": "happy_path",
            "case_type": "happy_path",
            "status": "passed",
            "hard_failure": True,
            "reason_codes": [],
            "score_summary": {"platform_contract": True},
            "expectations_snapshot": {"schema_version": "1"},
            "output_snapshot": {"schema_version": "1"},
        }
    )
    score_id = store.insert_evaluation_score(
        {
            "evaluation_item_id": item_id,
            "scorer_name": "platform_contract",
            "scorer_kind": "platform_contract",
            "score_value": 1,
            "passed": True,
            "rationale_redacted": "All platform checks passed",
            "metadata_snapshot": {"schema_version": "1"},
        }
    )

    store.update_evaluation_run(
        evaluation_run_id,
        {
            "status": "passed",
            "pass_count": 1,
            "fail_count": 0,
            "error_count": 0,
            "pass_rate": 1,
        },
    )

    assert evaluation_run_id.startswith("eval_run_")
    assert item_id.startswith("eval_item_")
    assert score_id.startswith("eval_score_")
    assert store.evaluation_run_by_id(evaluation_run_id)["status"] == "passed"
    assert store.evaluation_items_for_run(evaluation_run_id)[0]["case_id"] == "support_agent_case_001"
    assert store.evaluation_scores_for_item(item_id)[0]["evaluation_score_id"] == score_id
