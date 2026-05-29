import tomllib
from pathlib import Path

import pytest

from apps.cli.main import build_parser, main


ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_exposes_platform_console_script() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert data["project"]["scripts"]["platform"] == "apps.cli.main:main"


def test_parser_accepts_dev_subcommands() -> None:
    parser = build_parser()
    for command in ("doctor", "up", "down", "status"):
        parsed = parser.parse_args(["dev", command])
        assert parsed.command == "dev"
        assert parsed.dev_command == command


def test_main_rejects_unknown_command(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["dev", "wat"])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "invalid choice" in captured.err
