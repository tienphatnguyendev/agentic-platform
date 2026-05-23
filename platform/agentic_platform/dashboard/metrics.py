from dataclasses import dataclass

from agentic_platform.contracts.enums import Environment, ReviewStatus


@dataclass(frozen=True)
class DashboardMetrics:
    workflow_runs: int
    approval_rate: float
    rejection_rate: float
    correction_rate: float
    trace_coverage: float
    error_rate: float
    audit_coverage: float
    estimated_time_saved_minutes: float


def compute_dashboard_metrics(store, environment: Environment) -> DashboardMetrics:
    runs = [run for run in store.workflow_runs.values() if run.environment == environment]
    completed_reviews = [run for run in runs if run.review_status in {ReviewStatus.APPROVED, ReviewStatus.REJECTED, ReviewStatus.CORRECTED}]
    denominator = len(completed_reviews) or 1
    approval_rate = len([run for run in completed_reviews if run.review_status == ReviewStatus.APPROVED]) / denominator
    rejection_rate = len([run for run in completed_reviews if run.review_status == ReviewStatus.REJECTED]) / denominator
    correction_rate = len([run for run in completed_reviews if run.review_status == ReviewStatus.CORRECTED]) / denominator
    ai_processed = [run for run in runs if run.processing_state.value == "ai_review_completed"]
    trace_coverage = len([run for run in ai_processed if run.trace_id]) / (len(ai_processed) or 1)
    error_rate = len([run for run in runs if run.processing_state.value.endswith("failed")]) / (len(runs) or 1)
    audit_coverage = 1.0 if store.audit_events else 0.0
    estimated = float(len(completed_reviews) * 20)
    return DashboardMetrics(len(runs), approval_rate, rejection_rate, correction_rate, trace_coverage, error_rate, audit_coverage, estimated)
