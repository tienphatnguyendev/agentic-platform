from __future__ import annotations

import os
import unittest

from agentic_platform.contracts.enums import (
    Environment,
    ProcessingState,
    ReviewStatus,
    RiskLevel,
    WriteActionState,
)
from agentic_platform.runtime.bootstrap import build_platform_store
from agentic_platform.runtime.config import load_runtime_config


def _skip_if_not_supabase(test_self):
    if os.environ.get("PLATFORM_STORE_BACKEND") != "supabase":
        test_self.skipTest("requires PLATFORM_STORE_BACKEND=supabase")


class SupabaseLiveTests(unittest.TestCase):
    def setUp(self):
        _skip_if_not_supabase(self)
        config = load_runtime_config()
        self.store = build_platform_store(config)
        self._run_ids = []

    def tearDown(self):
        # FKs are NO ACTION so child rows must be deleted before the parent.
        child_tables = [
            "workflow_state_transitions",
            "review_records",
            "evaluation_candidates",
            "write_action_records",
            "audit_events",
            "output_evidence_links",
            "ai_outputs",
            "model_calls",
            "document_chunks",
            "documents",
        ]
        for run_id in self._run_ids:
            try:
                c = self.store.client
                for table in child_tables:
                    c.table(table).delete().eq("workflow_run_id", run_id).execute()
                c.table("workflow_runs").delete().eq("workflow_run_id", run_id).execute()
            except Exception:
                pass

    def _create_run(self):
        run = self.store.create_workflow_run(
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            profile_version="v1",
            prompt_version="prompt_v1",
            risk_level=RiskLevel.MEDIUM,
            policy_version="policy_v1",
            uploader_id="live_test_user",
            business_owner="live_owner",
            technical_owner="live_tech",
        )
        self._run_ids.append(run.workflow_run_id)
        return run

    def test_create_workflow_run(self):
        run = self._create_run()
        result = self.store.client.table("workflow_runs").select("workflow_run_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["workflow_run_id"], run.workflow_run_id)

    def test_update_processing_state(self):
        run = self._create_run()
        self.store.update_processing_state(run.workflow_run_id, "live_test_user", ProcessingState.TEXT_EXTRACTED)
        result = self.store.client.table("workflow_runs").select("processing_state").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["processing_state"], "text_extracted")

    def test_update_review_status(self):
        run = self._create_run()
        self.store.update_review_status(run.workflow_run_id, "live_reviewer", ReviewStatus.APPROVED, "approved in live test")
        wf_result = self.store.client.table("workflow_runs").select("review_status").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(wf_result.data[0]["review_status"], "approved")
        rr_result = self.store.client.table("review_records").select("review_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertGreaterEqual(len(rr_result.data), 1)

    def test_mark_evaluation_candidate(self):
        run = self._create_run()
        self.store.mark_evaluation_candidate(run.workflow_run_id, "live_reviewer", "output_live_001")
        wf_result = self.store.client.table("workflow_runs").select("evaluation_marker").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertEqual(wf_result.data[0]["evaluation_marker"], "candidate")
        ec_result = self.store.client.table("evaluation_candidates").select("candidate_id").eq("workflow_run_id", run.workflow_run_id).execute()
        self.assertGreaterEqual(len(ec_result.data), 1)

    def test_transition_write_action(self):
        run = self._create_run()
        wa = self.store.create_write_action(
            workflow_run_id=run.workflow_run_id,
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            tool_namespace="fund_ops.investor_onboarding.crm_write",
            target_system="crm",
            payload_reference="s3://test-bucket/live-payload.json",
            expected_effect="update_crm_record",
            proposer_actor_id="live_test_user",
        )
        self.store.transition_write_action(
            write_action_id=wa.write_action_id,
            actor_id="live_reviewer",
            next_state=WriteActionState.CONFIRMATION_REQUIRED,
        )
        result = self.store.client.table("write_action_records").select("state").eq("write_action_id", wa.write_action_id).execute()
        self.assertEqual(len(result.data), 1)
        self.assertEqual(result.data[0]["state"], "write_action_confirmation_required")


if __name__ == "__main__":
    unittest.main()
