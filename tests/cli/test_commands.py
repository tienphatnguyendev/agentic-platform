import subprocess

from apps.cli.commands import (
    docker_compose_command,
    docker_info_command,
    supabase_command,
    supabase_version_command,
)
from apps.cli.constants import COMPOSE_FILE, COMPOSE_PROJECT, SUPABASE_WORKDIR
from apps.cli.processes import CommandRunner


def test_docker_info_command_uses_real_docker_cli() -> None:
    assert docker_info_command() == ["docker", "info"]


def test_docker_compose_command_uses_project_and_compose_file() -> None:
    assert docker_compose_command("up", "-d") == [
        "docker",
        "compose",
        "-f",
        str(COMPOSE_FILE),
        "--project-name",
        COMPOSE_PROJECT,
        "up",
        "-d",
    ]


def test_supabase_commands_use_real_supabase_cli_and_workdir() -> None:
    assert supabase_version_command() == ["supabase", "--version"]
    assert supabase_command("status") == ["supabase", "--workdir", str(SUPABASE_WORKDIR), "status"]
    assert supabase_command("start") == ["supabase", "--workdir", str(SUPABASE_WORKDIR), "start"]


def test_command_runner_returns_structured_result_for_missing_binary(monkeypatch) -> None:
    def raise_missing(*args, **kwargs):
        raise FileNotFoundError("no docker")

    monkeypatch.setattr(subprocess, "run", raise_missing)

    result = CommandRunner().run(["docker", "info"])

    assert result.returncode == 127
    assert not result.ok
    assert "no docker" in result.stderr


def test_command_runner_returns_structured_result_for_timeout(monkeypatch) -> None:
    def raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=["docker", "info"], timeout=1)

    monkeypatch.setattr(subprocess, "run", raise_timeout)

    result = CommandRunner().run(["docker", "info"], timeout=1)

    assert result.returncode == 124
    assert not result.ok
    assert "timed out" in result.stderr


def test_command_runner_decodes_timeout_output(monkeypatch) -> None:
    def raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=["docker", "info"],
            timeout=1,
            output=b"partial stdout",
            stderr=b"partial stderr",
        )

    monkeypatch.setattr(subprocess, "run", raise_timeout)

    result = CommandRunner().run(["docker", "info"], timeout=1)

    assert result.returncode == 124
    assert result.stdout == "partial stdout"
    assert result.stderr == "partial stderr"
