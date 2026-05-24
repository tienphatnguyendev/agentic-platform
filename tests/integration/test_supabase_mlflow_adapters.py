import unittest

from agentic_platform.contracts.enums import Environment, ProcessingState, ReviewStatus, RiskLevel, WriteActionState
from agentic_platform.observability.mlflow_adapter import NoOpTraceRecorder
from agentic_platform.storage.models import OutputEvidenceLink
from agentic_platform.storage.supabase_store import SupabasePlatformStore


class _FakeSupabaseResult:
    def __init__(self, data=None) -> None:
        self.data = data or []


class _FakeSupabaseTable:
    def __init__(self, table_name, sink, op_log) -> None:
        self.table_name = table_name
        self.sink = sink
        self.op_log = op_log
        self.mode = "select"
        self.payload = None
        self.filters = []
        self.selected_columns = None
        self.limit_size = None
        self.upsert_kwargs = {}

    def insert(self, payload):
        self.mode = "insert"
        self.payload = payload
        self.op_log.setdefault(self.table_name, []).append("insert")
        return self

    def upsert(self, payload, **kwargs):
        self.mode = "upsert"
        self.payload = payload
        self.upsert_kwargs = kwargs
        self.op_log.setdefault(self.table_name, []).append("upsert")
        return self

    def update(self, payload):
        self.mode = "update"
        self.payload = payload
        self.op_log.setdefault(self.table_name, []).append("update")
        return self

    def select(self, columns):
        self.selected_columns = columns
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def limit(self, size):
        self.limit_size = size
        return self

    def execute(self):
        rows = self.sink.setdefault(self.table_name, [])
        if self.mode == "insert":
            rows.append(self.payload)
            return _FakeSupabaseResult([self.payload])
        if self.mode == "upsert":
            conflict_key = self.upsert_kwargs.get("on_conflict")
            if conflict_key:
                conflict_value = self.payload.get(conflict_key)
                for index, row in enumerate(rows):
                    if row.get(conflict_key) == conflict_value:
                        rows[index] = self.payload
                        return _FakeSupabaseResult([self.payload])
            rows.append(self.payload)
            return _FakeSupabaseResult([self.payload])
        if self.mode == "update":
            if not self.filters:
                return _FakeSupabaseResult([])
            column, value = self.filters[-1]
            updated = []
            for index, row in enumerate(rows):
                if row.get(column) == value:
                    merged = dict(row)
                    merged.update(self.payload)
                    rows[index] = merged
                    updated.append(merged)
            if self.selected_columns:
                columns = [c.strip() for c in self.selected_columns.split(",")]
                if columns == ["*"]:
                    projected = updated
                else:
                    projected = [{k: row[k] for k in columns if k in row} for row in updated]
                return _FakeSupabaseResult(projected)
            return _FakeSupabaseResult(updated)

        # select path
        result_rows = rows
        for column, value in self.filters:
            result_rows = [row for row in result_rows if row.get(column) == value]
        if self.limit_size is not None:
            result_rows = result_rows[: self.limit_size]
        if self.selected_columns:
            columns = [c.strip() for c in self.selected_columns.split(",")]
            if columns != ["*"]:
                result_rows = [{k: row[k] for k in columns if k in row} for row in result_rows]
        return _FakeSupabaseResult(result_rows)


class _FakeSupabaseClient:
    def __init__(self) -> None:
        self.sink = {}
        self.op_log = {}

    def table(self, table_name):
        return _FakeSupabaseTable(table_name, self.sink, self.op_log)


class SupabaseUpdatePathTests(unittest.TestCase):
    def _make_store_and_run(self):
        client = _FakeSupabaseClient()
        store = SupabasePlatformStore(client=client)
        run = store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="user_1",
            business_owner="owner_1",
            technical_owner="tech_1",
        )
        return client, store, run

    def test_update_processing_state_uses_update(self):
        client, store, run = self._make_store_and_run()
        store.update_processing_state(run.workflow_run_id, "user_1", ProcessingState.TEXT_EXTRACTED)
        self.assertIn("update", client.op_log.get("workflow_runs", []))

    def test_update_review_status_uses_update_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.update_review_status(run.workflow_run_id, "reviewer_1", ReviewStatus.APPROVED)
        self.assertIn("update", client.op_log.get("workflow_runs", []))

    def test_comment_on_review_uses_update_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.comment_on_review(run.workflow_run_id, "reviewer_1", "Looks fine")
        self.assertIn("update", client.op_log.get("workflow_runs", []))

    def test_mark_evaluation_candidate_uses_update_for_workflow_run(self):
        client, store, run = self._make_store_and_run()
        store.mark_evaluation_candidate(run.workflow_run_id, "reviewer_1", "output_001")
        self.assertIn("update", client.op_log.get("workflow_runs", []))

    def test_transition_write_action_uses_update(self):
        client, store, run = self._make_store_and_run()
        wa = store.create_write_action(
            workflow_run_id=run.workflow_run_id,
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            tool_namespace="fund_ops.investor_onboarding.crm_write",
            target_system="crm",
            payload_reference="s3://bucket/payload.json",
            expected_effect="update_crm_record",
            proposer_actor_id="user_1",
        )
        store.transition_write_action(
            write_action_id=wa.write_action_id,
            actor_id="reviewer_1",
            next_state=WriteActionState.CONFIRMATION_REQUIRED,
        )
        self.assertIn("update", client.op_log.get("write_action_records", []))

    def test_review_records_and_evaluation_candidates_still_use_insert(self):
        """review_records and evaluation_candidates are always new rows — must NOT use update."""
        client, store, run = self._make_store_and_run()
        store.update_review_status(run.workflow_run_id, "reviewer_1", ReviewStatus.APPROVED)
        store.mark_evaluation_candidate(run.workflow_run_id, "reviewer_1", "output_001")
        self.assertNotIn("update", client.op_log.get("review_records", []))
        self.assertNotIn("update", client.op_log.get("evaluation_candidates", []))

    def test_create_workflow_run_uses_upsert_with_explicit_conflict_target(self):
        client = _FakeSupabaseClient()
        store = SupabasePlatformStore(client=client)
        store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="user_1",
            business_owner="owner_1",
            technical_owner="tech_1",
        )
        self.assertIn("upsert", client.op_log.get("workflow_runs", []))


class SupabaseMlflowAdapterTests(unittest.TestCase):
    def test_supabase_store_persists_core_records(self) -> None:
        client = _FakeSupabaseClient()
        store = SupabasePlatformStore(client=client)
        run = store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="user_1",
            business_owner="owner_1",
            technical_owner="tech_1",
            snapshots={"profile": {"version": "v1"}},
        )

        store.record_evidence_link(
            OutputEvidenceLink(
                output_id="output_1",
                workflow_run_id=run.workflow_run_id,
                section="summary",
                item_id="summary",
                chunk_id="chunk_1",
            )
        )

        store.emit_audit(
            domain_action="model.called",
            actor_id="user_1",
            environment=Environment.DEV,
            app_namespace=run.app_namespace,
            asset_namespace="fund_ops.investor_onboarding.claude_route",
            workflow_run_id=run.workflow_run_id,
            trace_id=run.trace_id,
            risk_level=run.risk_level,
            policy_version=run.policy_version,
            outcome="success",
            metadata={"model_call_id": "model_call_1"},
        )

        self.assertIn("workflow_runs", client.sink)
        self.assertIn("output_evidence_links", client.sink)
        self.assertIn("audit_events", client.sink)
        self.assertEqual(client.sink["workflow_runs"][0]["workflow_run_id"], run.workflow_run_id)

    def test_noop_trace_recorder_returns_stable_trace_reference(self) -> None:
        recorder = NoOpTraceRecorder()
        trace_ref = recorder.record_model_call(
            trace_id="trace_001",
            prompt_version_namespace="fund_ops.investor_onboarding.subscription_doc_prompt_v1",
            model_route_namespace="fund_ops.investor_onboarding.claude_route",
            metadata={"latency_ms": 25},
        )

        self.assertEqual(trace_ref, "mlflow://traces/trace_001")


if __name__ == "__main__":
    unittest.main()
