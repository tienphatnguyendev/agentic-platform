import unittest

from agentic_platform.contracts.enums import Environment
from agentic_platform.document_review.service import DocumentReviewService
from agentic_platform.document_review.profiles import SAMPLE_PROFILES
from agentic_platform.gateway.service import GatewayService
from agentic_platform.storage.memory import InMemoryPlatformStore


class DocumentReviewFlowTests(unittest.TestCase):
    def test_sample_profile_runs_through_mock_gateway_review_and_dashboard(self) -> None:
        store = InMemoryPlatformStore()
        gateway = GatewayService(store=store)
        service = DocumentReviewService(store=store, gateway=gateway)

        result = service.run_review(
            actor_id="user_1",
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            filename="subscription.txt",
            content_type="txt",
            content=b"Subscriber: Example Fund\nSignature: missing\nAmount: 1000",
        )
        service.approve_output(result.workflow_run_id, reviewer_id="reviewer_1", comment="Looks good for demo")
        service.mark_evaluation_candidate(result.workflow_run_id, reviewer_id="reviewer_1")
        dashboard = service.dashboard_metrics(Environment.DEV)

        self.assertEqual(result.processing_state.value, "ai_review_completed")
        self.assertEqual(store.workflow_runs[result.workflow_run_id].review_status.value, "approved")
        self.assertEqual(store.workflow_runs[result.workflow_run_id].evaluation_marker.value, "candidate")
        self.assertGreaterEqual(len(store.document_chunks), 1)
        self.assertGreaterEqual(len(store.output_evidence_links), 1)
        self.assertEqual(dashboard.workflow_runs, 1)
        self.assertEqual(dashboard.approval_rate, 1.0)

    def test_invalid_profile_and_file_type_fail_before_model_call(self) -> None:
        store = InMemoryPlatformStore()
        service = DocumentReviewService(store=store, gateway=GatewayService(store=store))

        with self.assertRaises(ValueError):
            service.run_review(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.DEV,
                profile_id="unknown",
                filename="subscription.txt",
                content_type="txt",
                content=b"hello",
            )

        with self.assertRaises(ValueError):
            service.run_review(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.DEV,
                profile_id="subscription_document_checking",
                filename="subscription.exe",
                content_type="exe",
                content=b"hello",
            )

        self.assertEqual(len(store.model_calls), 0)

    def test_all_three_sample_profiles_can_create_demo_runs(self) -> None:
        store = InMemoryPlatformStore()
        service = DocumentReviewService(store=store, gateway=GatewayService(store=store))

        for profile_id in SAMPLE_PROFILES:
            service.run_review(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.DEV,
                profile_id=profile_id,
                filename=f"{profile_id}.txt",
                content_type="txt",
                content=b"Entity: Demo\nAmount: 1000\nSignature: missing",
            )

        self.assertEqual(len(store.workflow_runs), 3)
        self.assertEqual(len(store.model_calls), 3)

    def test_oversized_file_fails_before_model_call(self) -> None:
        store = InMemoryPlatformStore()
        service = DocumentReviewService(store=store, gateway=GatewayService(store=store))

        with self.assertRaises(ValueError):
            service.run_review(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.DEV,
                profile_id="subscription_document_checking",
                filename="too-large.txt",
                content_type="txt",
                content=b"0" * (50 * 1024 * 1024 + 1),
            )

        self.assertEqual(len(store.model_calls), 0)

    def test_review_actions_include_reject_request_correct_comment_and_evaluation_marker(self) -> None:
        store = InMemoryPlatformStore()
        service = DocumentReviewService(store=store, gateway=GatewayService(store=store))
        result = service.run_review(
            actor_id="user_1",
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            filename="subscription.txt",
            content_type="txt",
            content=b"Entity: Demo\nSignature: missing",
        )

        service.request_correction(result.workflow_run_id, reviewer_id="reviewer_1", comment="Fix signature field")
        service.submit_correction(result.workflow_run_id, reviewer_id="reviewer_1", comment="Signature marked missing")
        service.reject_output(result.workflow_run_id, reviewer_id="reviewer_1", reason="Still incomplete")
        service.comment_on_output(result.workflow_run_id, reviewer_id="reviewer_1", comment="Saved for evaluation")
        service.mark_evaluation_candidate(result.workflow_run_id, reviewer_id="reviewer_1")

        self.assertEqual(store.workflow_runs[result.workflow_run_id].review_status.value, "rejected")
        self.assertEqual(store.workflow_runs[result.workflow_run_id].evaluation_marker.value, "candidate")
        self.assertEqual([record.decision for record in store.review_records], ["correction_requested", "corrected", "rejected", "commented"])


if __name__ == "__main__":
    unittest.main()
