import unittest

from agentic_platform.contracts.enums import AssetLifecycleState, Environment, Permission, RiskLevel
from agentic_platform.governance.assets import GovernedAssetRecord, transition_asset_lifecycle
from agentic_platform.governance.permissions import PermissionAssignment
from agentic_platform.risk.cards import RiskCard, SensitiveDataDeclaration
from agentic_platform.risk.redaction import RedactionStrategy, redact_sensitive_data


class GovernanceRiskTests(unittest.TestCase):
    def test_governed_asset_record_validates_domain_workflow_asset_namespace(self) -> None:
        asset = GovernedAssetRecord(
            namespace="fund_ops.investor_onboarding.document_review_app",
            lifecycle_state=AssetLifecycleState.DRAFT,
            owner_actor_ids=("owner_1",),
        )

        self.assertEqual(asset.namespace, "fund_ops.investor_onboarding.document_review_app")

        with self.assertRaises(ValueError):
            GovernedAssetRecord(
                namespace="FundOps.investor_onboarding",
                lifecycle_state=AssetLifecycleState.DRAFT,
                owner_actor_ids=("owner_1",),
            )

    def test_lifecycle_transition_allows_release_path_and_rejects_invalid_transition(self) -> None:
        self.assertEqual(
            transition_asset_lifecycle(AssetLifecycleState.DRAFT, AssetLifecycleState.READY_FOR_UAT),
            AssetLifecycleState.READY_FOR_UAT,
        )
        self.assertEqual(
            transition_asset_lifecycle(
                AssetLifecycleState.READY_FOR_UAT,
                AssetLifecycleState.APPROVED_FOR_PRODUCTION,
            ),
            AssetLifecycleState.APPROVED_FOR_PRODUCTION,
        )

        with self.assertRaises(ValueError):
            transition_asset_lifecycle(AssetLifecycleState.DRAFT, AssetLifecycleState.APPROVED_FOR_PRODUCTION)

    def test_permission_assignment_answers_actor_permission_for_app_environment(self) -> None:
        assignment = PermissionAssignment(
            actor_id="user_1",
            app_namespace="fund_ops.investor_onboarding.document_review_app",
            environment=Environment.STAGING_UAT,
            permissions=(Permission.USE_APP, Permission.REVIEW_OUTPUT),
        )

        self.assertTrue(
            assignment.allows(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.STAGING_UAT,
                permission=Permission.USE_APP,
            )
        )
        self.assertFalse(
            assignment.allows(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.INTERNAL_PRODUCTION,
                permission=Permission.USE_APP,
            )
        )
        self.assertFalse(
            assignment.allows(
                actor_id="user_2",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.STAGING_UAT,
                permission=Permission.USE_APP,
            )
        )
        self.assertFalse(
            assignment.allows(
                actor_id="user_1",
                app_namespace="fund_ops.investor_onboarding.document_review_app",
                environment=Environment.STAGING_UAT,
                permission=Permission.ADMIN,
            )
        )

    def test_risk_card_captures_review_requirement_owners_and_sensitive_data(self) -> None:
        card = RiskCard(
            asset_namespace="fund_ops.investor_onboarding.document_review_app",
            risk_level=RiskLevel.HIGH,
            owner_actor_ids=("risk_owner_1", "business_owner_1"),
            human_review_required=True,
            sensitive_data=(
                SensitiveDataDeclaration(kind="ssn", redaction_strategy=RedactionStrategy.REDACT_TO_MARKER),
                SensitiveDataDeclaration(kind="passport", redaction_strategy=RedactionStrategy.REFERENCE_ONLY),
            ),
        )

        self.assertEqual(card.risk_level, RiskLevel.HIGH)
        self.assertTrue(card.human_review_required)
        self.assertEqual(card.owner_actor_ids, ("risk_owner_1", "business_owner_1"))
        self.assertEqual([item.kind for item in card.sensitive_data], ["ssn", "passport"])

    def test_redaction_utility_supports_marker_reference_only_and_drop(self) -> None:
        self.assertEqual(
            redact_sensitive_data("123-45-6789", RedactionStrategy.REDACT_TO_MARKER, marker="[SSN]"),
            "[SSN]",
        )
        self.assertEqual(
            redact_sensitive_data("123-45-6789", RedactionStrategy.REFERENCE_ONLY, reference_id="secret_ref_1"),
            {"reference_id": "secret_ref_1"},
        )
        self.assertIsNone(redact_sensitive_data("123-45-6789", RedactionStrategy.DROP))


if __name__ == "__main__":
    unittest.main()
