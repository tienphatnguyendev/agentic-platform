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
