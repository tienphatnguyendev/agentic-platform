import unittest

from agentic_platform.contracts.enums import Environment, RiskLevel
from agentic_platform.observability.mlflow_adapter import NoOpTraceRecorder
from agentic_platform.storage.models import OutputEvidenceLink
from agentic_platform.storage.supabase_store import SupabasePlatformStore


class _FakeSupabaseResult:
    def __init__(self, data=None) -> None:
        self.data = data or []


class _FakeSupabaseTable:
    def __init__(self, table_name, sink) -> None:
        self.table_name = table_name
        self.sink = sink
        self.payload = None

    def insert(self, payload):
        self.payload = payload
        return self

    def execute(self):
        self.sink.setdefault(self.table_name, []).append(self.payload)
        return _FakeSupabaseResult([self.payload])


class _FakeSupabaseClient:
    def __init__(self) -> None:
        self.sink = {}

    def table(self, table_name):
        return _FakeSupabaseTable(table_name, self.sink)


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
