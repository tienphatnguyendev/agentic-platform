from __future__ import annotations

from pathlib import Path


def test_testbench_contains_platform_engineer_console_controls() -> None:
    source = Path("apps/testbench/app.py").read_text()

    assert "Platform Engineer Console" in source
    assert "st.chat_input" in source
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
    assert ".rstrip(\"/\")" in source
    assert "safe_api_get" in source
    assert "safe_api_post" in source
