import unittest

from agentic_platform.contracts.enums import Environment, RiskLevel
from agentic_platform.gateway.service import GatewayService, ModelCallRequest, PolicyDecision
from agentic_platform.storage.memory import InMemoryPlatformStore


class StorageAndGatewayTests(unittest.TestCase):
    def test_workflow_truth_uses_typed_records_and_json_snapshots(self) -> None:
        store = InMemoryPlatformStore()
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
            snapshots={"profile": {"schema_version": "profile_v1"}, "risk": {"schema_version": "risk_v1"}},
        )

        self.assertEqual(run.processing_state.value, "uploaded")
        self.assertEqual(run.review_status.value, "pending_human_review")
        self.assertEqual(run.snapshots["profile"]["schema_version"], "profile_v1")
        self.assertEqual(store.workflow_runs[run.workflow_run_id].environment, Environment.DEV)

    def test_gateway_denies_missing_policy_without_fallback_and_emits_audit(self) -> None:
        store = InMemoryPlatformStore()
        gateway = GatewayService(store=store)
        request = ModelCallRequest(
            actor_id="user_1",
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.INTERNAL_PRODUCTION,
            workflow_run_id="run_missing",
            trace_id="trace_missing",
            prompt_version_namespace="fund_ops.investor_onboarding.subscription_doc_prompt_v1",
            model_route_namespace="fund_ops.investor_onboarding.claude_route",
            risk_level=RiskLevel.MEDIUM,
            input_ref="supabase://workflow_inputs/input_1",
            output_schema_ref="schema://document_review_output_v1",
        )

        response = gateway.call_model(request)

        self.assertEqual(response.decision, PolicyDecision.DENY)
        self.assertEqual(response.reason_code, "POLICY_NOT_APPROVED")
        self.assertEqual(len(store.audit_events), 1)
        self.assertEqual(store.audit_events[0].event_type, "policy.updated")
        self.assertIsNone(response.model_response_ref)


if __name__ == "__main__":
    unittest.main()
