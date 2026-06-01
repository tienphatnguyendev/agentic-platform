import tomllib
from pathlib import Path

import pytest

import apps.cli.dev
import apps.cli.prototype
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


def test_parser_accepts_prototype_subcommands() -> None:
    parser = build_parser()

    register = parser.parse_args(["prototype", "register", "support_agent"])
    listing = parser.parse_args(["prototype", "list"])

    assert register.command == "prototype"
    assert register.prototype_command == "register"
    assert register.name == "support_agent"
    assert listing.command == "prototype"
    assert listing.prototype_command == "list"


def test_main_rejects_unknown_command(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["dev", "wat"])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "invalid choice" in captured.err


def test_main_dispatches_dev_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def command(name: str):
        def _inner() -> int:
            calls.append(name)
            return 0

        return _inner

    monkeypatch.setattr(apps.cli.dev, "dev_doctor", command("doctor"))
    monkeypatch.setattr(apps.cli.dev, "dev_up", command("up"))
    monkeypatch.setattr(apps.cli.dev, "dev_down", command("down"))
    monkeypatch.setattr(apps.cli.dev, "dev_status", command("status"))

    for dev_command in ("doctor", "up", "down", "status"):
        assert main(["dev", dev_command]) == 0

    assert calls == ["doctor", "up", "down", "status"]


def test_main_dispatches_prototype_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str | None]] = []

    def list_command() -> int:
        calls.append(("list", None))
        return 0

    def register_command(name: str) -> int:
        calls.append(("register", name))
        return 0

    monkeypatch.setattr(apps.cli.prototype, "prototype_list", list_command)
    monkeypatch.setattr(apps.cli.prototype, "prototype_register", register_command)

    assert main(["prototype", "list"]) == 0
    assert main(["prototype", "register", "support_agent"]) == 0

    assert calls == [("list", None), ("register", "support_agent")]
