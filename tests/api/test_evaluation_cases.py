from __future__ import annotations

from pathlib import Path

import pytest

from apps.api.evaluation.cases import EvalCase, filter_eval_cases, load_eval_cases
from platform_sdk.errors import PlatformError


def test_load_support_agent_eval_cases() -> None:
    cases = load_eval_cases(Path("prototypes/support_agent"))

    assert [case.case_id for case in cases] == [
        "support_agent_case_001",
        "support_agent_case_002",
        "support_agent_case_003",
        "support_agent_case_004",
        "support_agent_case_005",
    ]
    assert {case.case_type for case in cases} == {
        "happy_path",
        "retrieval",
        "missing_auth",
        "proposed_write",
        "structured_error",
    }
    assert all(case.actor_id for case in cases)
    assert all(case.hard_failure for case in cases)
    assert all("platform_contract" in case.scorers for case in cases)


def test_filter_eval_cases_by_id() -> None:
    cases = [
        EvalCase(
            case_id="case_1",
            name="one",
            input="hello",
            case_type="happy_path",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=True,
            expectations={"expected_facts": ["hello"]},
            scorers=["correctness", "platform_contract"],
        ),
        EvalCase(
            case_id="case_2",
            name="two",
            input="open ticket",
            case_type="proposed_write",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=False,
            expectations={"expected_action_status": "proposed"},
            scorers=["tool_call_correctness", "platform_contract"],
        ),
    ]

    filtered = filter_eval_cases(cases, ["case_2"])

    assert [case.case_id for case in filtered] == ["case_2"]


def test_filter_eval_cases_rejects_unknown_id() -> None:
    cases = [
        EvalCase(
            case_id="case_1",
            name="one",
            input="hello",
            case_type="happy_path",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=True,
            expectations={"expected_facts": ["hello"]},
            scorers=["platform_contract"],
        )
    ]

    with pytest.raises(PlatformError) as exc:
        filter_eval_cases(cases, ["case_missing"])

    assert exc.value.error_code == "EVALUATION_CASE_INVALID"
    assert exc.value.details["missing_case_ids"] == ["case_missing"]


def test_invalid_eval_case_schema_raises_platform_error(tmp_path: Path) -> None:
    prototype_root = tmp_path / "support_agent"
    evals_root = prototype_root / "evals"
    evals_root.mkdir(parents=True)
    (evals_root / "cases.yaml").write_text(
        """
cases:
  - id: bad_case
    name: missing input
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
""",
        encoding="utf-8",
    )

    with pytest.raises(PlatformError) as exc:
        load_eval_cases(prototype_root)

    assert exc.value.error_code == "EVALUATION_CASE_INVALID"
    assert exc.value.component == "evaluation_cases"


def test_duplicate_eval_case_ids_raise_platform_error(tmp_path: Path) -> None:
    prototype_root = tmp_path / "support_agent"
    evals_root = prototype_root / "evals"
    evals_root.mkdir(parents=True)
    (evals_root / "cases.yaml").write_text(
        """
cases:
  - id: duplicate_case
    name: one
    input: hello
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
  - id: duplicate_case
    name: two
    input: hello again
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
  - id: case_3
    name: three
    input: hello
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
  - id: case_4
    name: four
    input: hello
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
  - id: case_5
    name: five
    input: hello
    case_type: happy_path
    actor_id: local_builder
    hard_failure: true
    allow_nondeterminism: true
    expectations: {}
    scorers:
      - platform_contract
""",
        encoding="utf-8",
    )

    with pytest.raises(PlatformError) as exc:
        load_eval_cases(prototype_root)

    assert exc.value.error_code == "EVALUATION_CASE_INVALID"
    assert exc.value.details["duplicate_case_ids"] == ["duplicate_case"]


@pytest.mark.parametrize(
    ("expectations", "scorers"),
    [
        (
            {"expected_tool_calls": "support-kb.search"},
            ["platform_contract"],
        ),
        (
            {"max_latency_ms": "fast"},
            ["platform_contract"],
        ),
        (
            {},
            ["retrieval_groundednes", "platform_contract"],
        ),
    ],
)
def test_eval_case_contract_rejects_malformed_expectations_and_scorers(
    expectations: dict[str, object],
    scorers: list[str],
) -> None:
    with pytest.raises(ValueError):
        EvalCase(
            id="case_123",
            name="bad",
            input="hello",
            case_type="retrieval",
            actor_id="local_builder",
            hard_failure=True,
            allow_nondeterminism=True,
            expectations=expectations,
            scorers=scorers,
        )
