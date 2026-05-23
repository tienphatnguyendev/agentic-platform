import unittest

from agentic_platform.contracts.enums import Environment, Permission, WriteActionState
from agentic_platform.document_review.service import DocumentReviewService
from agentic_platform.gateway.service import GatewayService
from agentic_platform.governance.permissions import PermissionAssignment
from agentic_platform.review.service import HumanReviewService, StaleReviewSubmissionError
from agentic_platform.storage.memory import InMemoryPlatformStore


APP_NAMESPACE = "fund_ops.investor_onboarding.document_review_app"
TOOL_NAMESPACE = "fund_ops.investor_onboarding.kyc_policy_search_tool"


class HumanReviewWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryPlatformStore()
        gateway = GatewayService(store=self.store)
        self.document_review = DocumentReviewService(store=self.store, gateway=gateway)
        self.result = self.document_review.run_review(
            actor_id="submitter_1",
            app_namespace=APP_NAMESPACE,
            environment=Environment.DEV,
            profile_id="subscription_document_checking",
            filename="subscription.txt",
            content_type="txt",
            content=b"Entity: Demo\nSignature: missing",
        )
        self.review_service = HumanReviewService(
            store=self.store,
            permission_assignments=(
                PermissionAssignment(
                    actor_id="reviewer_1",
                    app_namespace=APP_NAMESPACE,
                    environment=Environment.DEV,
                    permissions=(Permission.REVIEW_OUTPUT, Permission.CONFIRM_WRITE_ACTION),
                ),
                PermissionAssignment(
                    actor_id="submitter_1",
                    app_namespace=APP_NAMESPACE,
                    environment=Environment.DEV,
                    permissions=(Permission.USE_APP, Permission.EXECUTE_TOOL),
                ),
            ),
        )

    def test_queue_is_visible_only_to_authorized_reviewer(self) -> None:
        visible = self.review_service.list_output_queue("reviewer_1")
        hidden = self.review_service.list_output_queue("user_without_permission")

        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0].workflow_run_id, self.result.workflow_run_id)
        self.assertEqual(hidden, [])

    def test_stale_submission_is_rejected(self) -> None:
        token = self.review_service.get_review_token(self.result.workflow_run_id)
        self.review_service.approve_output(
            self.result.workflow_run_id,
            "reviewer_1",
            expected_token=token,
            comment="approved",
        )

        with self.assertRaises(StaleReviewSubmissionError):
            self.review_service.reject_output(
                self.result.workflow_run_id,
                "reviewer_1",
                expected_token=token,
                reason="too late",
            )

    def test_rejection_requires_reason(self) -> None:
        token = self.review_service.get_review_token(self.result.workflow_run_id)
        with self.assertRaises(ValueError):
            self.review_service.reject_output(
                self.result.workflow_run_id,
                "reviewer_1",
                expected_token=token,
                reason="",
            )

    def test_write_action_requires_confirmation_permission_and_confirmed_state_before_execution(self) -> None:
        proposal = self.review_service.propose_write_action(
            workflow_run_id=self.result.workflow_run_id,
            proposer_actor_id="submitter_1",
            app_namespace=APP_NAMESPACE,
            tool_namespace=TOOL_NAMESPACE,
            target_system="crm",
            payload_reference="supabase://tool_inputs/input_1",
            expected_effect="update case status",
        )
        self.assertEqual(proposal.state, WriteActionState.PROPOSED)

        token = self.review_service.get_write_action_token(proposal.write_action_id)
        self.review_service.require_write_action_confirmation(
            proposal.write_action_id,
            actor_id="submitter_1",
            expected_token=token,
        )

        token = self.review_service.get_write_action_token(proposal.write_action_id)
        with self.assertRaises(PermissionError):
            self.review_service.confirm_write_action(
                proposal.write_action_id,
                reviewer_id="user_without_permission",
                expected_token=token,
                comment="nope",
            )

        self.review_service.confirm_write_action(
            proposal.write_action_id,
            reviewer_id="reviewer_1",
            expected_token=token,
            comment="approved write action",
        )

        token = self.review_service.get_write_action_token(proposal.write_action_id)
        self.review_service.execute_confirmed_write_action(
            proposal.write_action_id,
            actor_id="submitter_1",
            expected_token=token,
        )

        self.assertEqual(
            self.store.write_action_records[proposal.write_action_id].state,
            WriteActionState.EXECUTED,
        )
        write_action_audits = [
            event
            for event in self.store.audit_events
            if event.event_type == "write_action.updated"
        ]
        self.assertEqual(
            [event.action for event in write_action_audits],
            ["proposed", "confirmation_required", "confirmed", "executed"],
        )


if __name__ == "__main__":
    unittest.main()
