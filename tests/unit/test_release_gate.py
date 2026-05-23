import unittest

from agentic_platform.release.gates import ProductionGateEvidence, evaluate_production_gate


class ReleaseGateTests(unittest.TestCase):
    def test_production_gate_fails_closed_when_required_evidence_is_missing(self) -> None:
        result = evaluate_production_gate(ProductionGateEvidence())

        self.assertFalse(result.allowed)
        self.assertIn("approved_ai_app_contract", result.missing)
        self.assertIn("rollback_rehearsal", result.missing)

    def test_production_gate_allows_complete_evidence(self) -> None:
        result = evaluate_production_gate(
            ProductionGateEvidence(
                approved_ai_app_contract=True,
                approved_risk_card=True,
                immutable_release_record=True,
                release_manifest=True,
                sso_rbac_evidence=True,
                hard_gates_pass=True,
                audit_coverage=1.0,
                rollback_rehearsal=True,
                owner_approvals=True,
            )
        )

        self.assertTrue(result.allowed)
        self.assertEqual(result.missing, [])


if __name__ == "__main__":
    unittest.main()
