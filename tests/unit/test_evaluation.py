import unittest

from agentic_platform.evaluation import (
    CandidatePromotionRequest,
    EvaluationCase,
    EvaluationPack,
    IntegrationCheck,
    OutputEvaluation,
    PromotionDecision,
    evaluate_output,
    promote_candidate,
)


class EvaluationTests(unittest.TestCase):
    def test_evaluator_blocks_release_when_any_hard_gate_fails(self) -> None:
        pack = EvaluationPack(
            pack_id="document_review_default",
            version="2026.05",
            required_fields=("decision", "summary", "evidence_chunk_ids"),
            latency_threshold_ms=2_000,
            warning_thresholds={"factuality_score_min": 0.8, "cost_usd_max": 0.25},
        )
        case = EvaluationCase(
            case_id="case_001",
            requires_evidence=True,
            available_chunk_ids=("chunk_1",),
            integration_checks=(IntegrationCheck("gateway", True), IntegrationCheck("mlflow", False)),
        )
        output = OutputEvaluation(
            payload={"decision": "approve", "evidence_chunk_ids": ["missing_chunk"]},
            latency_ms=2_750,
            factuality_score=0.72,
            cost_usd=0.31,
        )

        result = evaluate_output(pack, case, output)

        self.assertFalse(result.passed)
        self.assertEqual(
            result.failed_gates,
            [
                "schema_validity",
                "required_fields",
                "evidence_coverage",
                "integration_checks",
                "latency",
            ],
        )
        self.assertIn("summary", result.details["required_fields"].missing_fields)
        self.assertEqual(result.details["evidence_coverage"].missing_chunk_ids, ["missing_chunk"])
        self.assertEqual(result.details["integration_checks"].failed_checks, ["mlflow"])
        self.assertEqual(result.warnings, ["factuality_score", "cost_usd"])

    def test_evaluator_passes_with_complete_hard_gates_and_no_warnings(self) -> None:
        pack = EvaluationPack(
            pack_id="document_review_default",
            version="2026.05",
            required_fields=("decision", "summary", "evidence_chunk_ids"),
            latency_threshold_ms=2_000,
            warning_thresholds={"factuality_score_min": 0.8, "cost_usd_max": 0.25},
        )
        case = EvaluationCase(
            case_id="case_002",
            requires_evidence=True,
            available_chunk_ids=("chunk_1", "chunk_2"),
            integration_checks=(IntegrationCheck("gateway", True), IntegrationCheck("mlflow", True)),
        )
        output = OutputEvaluation(
            payload={"decision": "approve", "summary": "Ready.", "evidence_chunk_ids": ["chunk_1"]},
            latency_ms=1_250,
            factuality_score=0.91,
            cost_usd=0.08,
        )

        result = evaluate_output(pack, case, output)

        self.assertTrue(result.passed)
        self.assertEqual(result.failed_gates, [])
        self.assertEqual(result.warnings, [])

    def test_candidate_promotion_requires_redaction_and_dataset_owner_approval(self) -> None:
        blocked = promote_candidate(
            CandidatePromotionRequest(
                candidate_id="candidate_001",
                redaction_check_passed=False,
                dataset_owner_approved=False,
                dedupe_check_passed=True,
            )
        )

        self.assertEqual(blocked, PromotionDecision(promoted=False, missing=("redaction_check", "dataset_owner_approval")))

        promoted = promote_candidate(
            CandidatePromotionRequest(
                candidate_id="candidate_001",
                redaction_check_passed=True,
                dataset_owner_approved=True,
                dedupe_check_passed=True,
            )
        )

        self.assertEqual(promoted, PromotionDecision(promoted=True, missing=()))


if __name__ == "__main__":
    unittest.main()
