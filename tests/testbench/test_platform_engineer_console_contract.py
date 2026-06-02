from __future__ import annotations

from pathlib import Path


def test_platform_engineer_console_has_required_tabs_and_endpoints() -> None:
    source = Path("apps/testbench/app.py").read_text(encoding="utf-8")

    for tab_name in ("Chat", "Runs", "Evaluations", "Dashboard", "Evidence"):
        assert tab_name in source

    for endpoint in (
        "/prototypes",
        "/runs",
        "/evaluations/",
        "/dashboard/summary",
        "/dashboard/runs",
        "/dashboard/errors",
    ):
        assert endpoint in source

    forbidden = (
        "SUPABASE_SERVICE_ROLE_KEY",
        "LITELLM_MASTER_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
    )
    for token in forbidden:
        assert token not in source

    assert ".rstrip(\"/\")" in source
    assert "safe_api_get" in source
    assert "safe_api_post" in source
