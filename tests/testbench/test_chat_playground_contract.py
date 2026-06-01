from __future__ import annotations

from pathlib import Path


def test_testbench_contains_chat_playground_controls() -> None:
    source = Path("apps/testbench/app.py").read_text()

    assert "Agentic Platform Chat Playground" in source
    assert "st.chat_input" in source
    assert "/prototypes" in source
    assert "/runs" in source
    assert "/feedback" in source
    assert "/eval-candidates" in source
    assert "/service-actions/" in source
