from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prototype_name: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    session_id: str | None = Field(default=None, min_length=1)
    prototype_version_id: str | None = Field(default=None, min_length=1)


class ExecuteMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1)


class ActionDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_actor_id: str = Field(min_length=1)
    decision: str = Field(pattern="^(confirm_local_only|reject)$")
    reason: str | None = None


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    message_id: str | None = Field(default=None, min_length=1)
    rating: str = Field(pattern="^(thumbs_up|thumbs_down|neutral)$")
    comment: str | None = None
    is_eval_candidate: bool = False


class EvalCandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    message_id: str | None = Field(default=None, min_length=1)
    feedback_event_id: str | None = Field(default=None, min_length=1)
    reason: str | None = None


class StartEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = Field(min_length=1)
    case_ids: list[str] | None = None
    include_eval_candidates: bool = False
    judge_mode: str = Field(default="auto", pattern="^(enabled|disabled|auto)$")
