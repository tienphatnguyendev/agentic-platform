from dataclasses import dataclass, field
from typing import Dict, List

from agentic_platform.contracts.enums import Environment, RiskLevel


@dataclass(frozen=True)
class ReviewProfile:
    profile_id: str
    profile_version: str
    display_name: str
    allowed_environments: List[Environment]
    allowed_file_types: List[str]
    required_fields: List[str]
    risk_default: RiskLevel = RiskLevel.MEDIUM
    reviewer_group: str = "business_reviewer"
    config_snapshot: Dict[str, object] = field(default_factory=dict)


SAMPLE_PROFILES: Dict[str, ReviewProfile] = {
    "subscription_document_checking": ReviewProfile(
        profile_id="subscription_document_checking",
        profile_version="v1",
        display_name="Subscription Document Checking",
        allowed_environments=[Environment.DEV, Environment.STAGING_UAT],
        allowed_file_types=["pdf", "docx", "txt"],
        required_fields=["subscriber_or_entity_name", "subscription_amount", "signature_status"],
        config_snapshot={"schema_version": "review_profile_v1", "finding_categories": ["missing_signature", "inconsistent_entity_name"]},
    ),
    "onboarding_checklist_support": ReviewProfile(
        profile_id="onboarding_checklist_support",
        profile_version="v1",
        display_name="Onboarding Checklist Support",
        allowed_environments=[Environment.DEV, Environment.STAGING_UAT],
        allowed_file_types=["pdf", "docx", "txt"],
        required_fields=["applicant_or_entity_name", "submitted_document_list", "missing_required_document_list"],
        config_snapshot={"schema_version": "review_profile_v1", "finding_categories": ["required_document_missing", "expired_document"]},
    ),
    "compliance_style_review_assistance": ReviewProfile(
        profile_id="compliance_style_review_assistance",
        profile_version="v1",
        display_name="Compliance-Style Review Assistance",
        allowed_environments=[Environment.DEV, Environment.STAGING_UAT],
        allowed_file_types=["pdf", "docx", "txt"],
        required_fields=["policy_or_requirement_reference", "reviewed_party", "risk_indicator"],
        config_snapshot={"schema_version": "review_profile_v1", "finding_categories": ["disclosure_missing", "policy_exception"]},
    ),
}
