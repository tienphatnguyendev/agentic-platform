from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from platform_sdk.errors import PlatformError, redact_sensitive_text


CaseType = Literal["happy_path", "retrieval", "missing_auth", "proposed_write", "structured_error"]


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    case_id: str = Field(alias="id", min_length=1)
    name: str = Field(min_length=1)
    input: str = Field(min_length=1)
    case_type: CaseType
    actor_id: str = Field(min_length=1)
    hard_failure: bool
    allow_nondeterminism: bool
    expectations: dict[str, Any]
    scorers: list[str] = Field(min_length=1)

    @field_validator("scorers")
    @classmethod
    def require_platform_contract(cls, value: list[str]) -> list[str]:
        if "platform_contract" not in value:
            raise ValueError("platform_contract scorer is required")
        return value

    def redacted_input(self) -> str:
        return redact_sensitive_text(self.input)

    def mlflow_record(self) -> dict[str, Any]:
        return {
            "inputs": {"message": self.redacted_input(), "case_type": self.case_type},
            "expectations": self.expectations,
            "tags": {
                "case_id": self.case_id,
                "case_name": self.name,
                "actor_id": self.actor_id,
                "hard_failure": str(self.hard_failure).lower(),
            },
        }


def _invalid_case(message: str, details: dict[str, Any]) -> PlatformError:
    return PlatformError(
        error_code="EVALUATION_CASE_INVALID",
        message=message,
        component="evaluation_cases",
        retryable=False,
        details=details,
    )


def load_eval_cases(prototype_root: Path) -> list[EvalCase]:
    path = prototype_root / "evals" / "cases.yaml"
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise _invalid_case("Evaluation cases file is required", {"path": str(path)}) from exc
    except yaml.YAMLError as exc:
        raise _invalid_case("Evaluation cases YAML is invalid", {"path": str(path)}) from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("cases"), list):
        raise _invalid_case("Evaluation cases file must contain a cases list", {"path": str(path)})

    cases: list[EvalCase] = []
    errors: list[dict[str, Any]] = []
    for index, item in enumerate(raw["cases"]):
        try:
            cases.append(EvalCase.model_validate(item))
        except ValidationError as exc:
            errors.append(
                {
                    "index": index,
                    "errors": [
                        {
                            "loc": [str(part) for part in error.get("loc", ())],
                            "msg": str(error.get("msg", "validation error")),
                            "type": str(error.get("type", "validation_error")),
                        }
                        for error in exc.errors(include_input=False)
                    ],
                }
            )

    if errors:
        raise _invalid_case("Evaluation cases failed validation", {"path": str(path), "errors": errors})
    if len(cases) < 5:
        raise _invalid_case("At least five evaluation cases are required", {"path": str(path), "case_count": len(cases)})
    return cases


def filter_eval_cases(cases: list[EvalCase], case_ids: list[str] | None) -> list[EvalCase]:
    if not case_ids:
        return cases
    cases_by_id = {case.case_id: case for case in cases}
    missing = [case_id for case_id in case_ids if case_id not in cases_by_id]
    if missing:
        raise _invalid_case("Requested evaluation cases were not found", {"missing_case_ids": missing})
    return [cases_by_id[case_id] for case_id in case_ids]
