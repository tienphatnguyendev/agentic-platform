from typing import Dict, Iterable, List


def validate_document_review_output(output: Dict[str, object], existing_chunk_ids: Iterable[str]) -> List[str]:
    errors: List[str] = []
    required = ["output_id", "schema_version", "workflow_run_id", "trace_id", "model_call_id", "summary", "recommendation", "confidence", "evidence_chunk_ids", "review_status"]
    for field in required:
        if field not in output:
            errors.append(f"missing:{field}")

    confidence = output.get("confidence")
    if not isinstance(confidence, (int, float)) or not 0.0 <= confidence <= 1.0:
        errors.append("confidence_out_of_range")

    existing = set(existing_chunk_ids)
    for chunk_id in output.get("evidence_chunk_ids", []) or []:
        if chunk_id not in existing:
            errors.append(f"missing_evidence:{chunk_id}")

    for section_name in ("extracted_fields", "findings", "risk_flags"):
        for item in output.get(section_name, []) or []:
            for chunk_id in item.get("evidence_chunk_ids", []) or []:
                if chunk_id not in existing:
                    errors.append(f"missing_evidence:{section_name}:{chunk_id}")

    recommendation = output.get("recommendation", {}) or {}
    for chunk_id in recommendation.get("evidence_chunk_ids", []) or []:
        if chunk_id not in existing:
            errors.append(f"missing_evidence:recommendation:{chunk_id}")
    return errors
