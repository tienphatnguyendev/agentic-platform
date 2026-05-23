import unittest

from agentic_platform.contracts import enums
from agentic_platform.contracts.access import AccessTuple
from agentic_platform.contracts.audit import canonical_action_for, validate_audit_event
from agentic_platform.contracts.namespace import validate_namespace
from agentic_platform.contracts.state_machines import (
    transition_evaluation_marker,
    transition_processing_state,
    transition_review_status,
)


class ContractTests(unittest.TestCase):
    def test_namespace_requires_three_lowercase_segments(self) -> None:
        self.assertEqual(
            validate_namespace("fund_ops.investor_onboarding.document_review_app"),
            "fund_ops.investor_onboarding.document_review_app",
        )

        with self.assertRaises(ValueError):
            validate_namespace("FundOps.investor_onboarding")

    def test_enums_capture_canonical_control_values(self) -> None:
        self.assertEqual([item.value for item in enums.Environment], ["dev", "staging_uat", "internal_production"])
        self.assertIn("Use App", [item.value for item in enums.Permission])
        self.assertIn("approved_for_production", [item.value for item in enums.AssetLifecycleState])

    def test_state_machines_allow_specified_paths_and_reject_invalid_paths(self) -> None:
        self.assertEqual(
            transition_processing_state(enums.ProcessingState.UPLOADED, enums.ProcessingState.TEXT_EXTRACTED),
            enums.ProcessingState.TEXT_EXTRACTED,
        )
        self.assertEqual(
            transition_review_status(enums.ReviewStatus.PENDING_HUMAN_REVIEW, enums.ReviewStatus.APPROVED),
            enums.ReviewStatus.APPROVED,
        )
        self.assertEqual(
            transition_evaluation_marker(enums.EvaluationMarker.NOT_MARKED, enums.EvaluationMarker.CANDIDATE),
            enums.EvaluationMarker.CANDIDATE,
        )

        with self.assertRaises(ValueError):
            transition_review_status(enums.ReviewStatus.APPROVED, enums.ReviewStatus.REJECTED)

    def test_audit_events_store_canonical_type_and_metadata_action(self) -> None:
        event_type, action = canonical_action_for("document.uploaded")
        self.assertEqual(event_type, "document.updated")
        self.assertEqual(action, "uploaded")

        validate_audit_event(
            {
                "event_id": "evt_1",
                "event_type": "document.updated",
                "actor_id": "user_1",
                "environment": "dev",
                "asset_namespace": "fund_ops.investor_onboarding.document_review_app",
                "action": "uploaded",
                "outcome": "success",
                "metadata": {"action": "uploaded"},
            }
        )

    def test_access_tuple_contains_policy_decision_inputs(self) -> None:
        access = AccessTuple(
            actor_id="user_1",
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=enums.Environment.STAGING_UAT,
            asset_namespace="fund_ops.investor_onboarding.claude_route",
            action="Use Model Route",
            risk_level=enums.RiskLevel.MEDIUM,
            policy_version="policy_v1",
        )

        self.assertEqual(access.key(), "user_1|fund_ops.investor_onboarding.document_review_app|staging_uat|fund_ops.investor_onboarding.claude_route|Use Model Route|medium|policy_v1")


if __name__ == "__main__":
    unittest.main()
