import json
from pathlib import Path

from apps.cli.commands import (
    docker_compose_command,
    docker_info_command,
    supabase_command,
    supabase_version_command,
)
from apps.cli.constants import COMPOSE_SERVICES
from apps.cli.dev import dev_down, dev_status, dev_up
from apps.cli.processes import CommandResult


class FakeRunner:
    def __init__(self, results: dict[tuple[str, ...], CommandResult] | None = None) -> None:
        self.results = results or {}
        self.calls: list[tuple[str, ...]] = []

    def run(self, args: list[str], cwd: Path | None = None, timeout: int = 60) -> CommandResult:
        key = tuple(args)
        self.calls.append(key)
        return self.results.get(key, CommandResult(key, 0, "", ""))


def test_dev_up_runs_preflight_then_starts_supabase_then_compose() -> None:
    runner = FakeRunner()

    exit_code = dev_up(
        runner=runner,
        env_values={"LOCAL_MODEL_MODE": "dry_run"},
        check_ports=False,
    )

    assert exit_code == 0
    assert runner.calls == [
        tuple(docker_info_command()),
        tuple(supabase_version_command()),
        tuple(supabase_command("start")),
        tuple(docker_compose_command("up", "-d")),
    ]


def test_dev_up_treats_injected_env_values_as_env_source(monkeypatch, tmp_path) -> None:
    runner = FakeRunner()
    missing_env_file = tmp_path / "missing.env"
    monkeypatch.setattr("apps.cli.dev.ENV_FILE", missing_env_file)

    exit_code = dev_up(
        runner=runner,
        env_values={"LOCAL_MODEL_MODE": "dry_run"},
        check_ports=False,
    )

    assert exit_code == 0
    assert runner.calls == [
        tuple(docker_info_command()),
        tuple(supabase_version_command()),
        tuple(supabase_command("start")),
        tuple(docker_compose_command("up", "-d")),
    ]


def test_dev_up_blocks_remote_local_stack_urls_before_starting_services() -> None:
    runner = FakeRunner()

    exit_code = dev_up(
        runner=runner,
        env_values={
            "LOCAL_MODEL_MODE": "dry_run",
            "SUPABASE_URL": "https://example.supabase.co",
        },
        check_ports=False,
    )

    assert exit_code == 1
    assert runner.calls == [
        tuple(docker_info_command()),
        tuple(supabase_version_command()),
    ]


def test_dev_down_stops_compose_before_supabase_without_deleting_volumes() -> None:
    runner = FakeRunner()

    exit_code = dev_down(runner=runner)

    assert exit_code == 0
    assert runner.calls == [
        tuple(docker_compose_command("down")),
        tuple(supabase_command("stop")),
    ]
    assert "--volumes" not in runner.calls[0]


def test_dev_status_reports_healthy_services(capsys) -> None:
    compose_stdout = json.dumps(
        [
            {"Service": service, "State": "running", "Health": "healthy"}
            for service in COMPOSE_SERVICES
        ]
    )
    runner = FakeRunner(
        {
            tuple(docker_compose_command("ps", "--format", "json")): CommandResult(
                tuple(docker_compose_command("ps", "--format", "json")),
                0,
                compose_stdout,
                "",
            ),
            tuple(supabase_command("status")): CommandResult(
                tuple(supabase_command("status")),
                0,
                "API URL: http://127.0.0.1:54321\n",
                "",
            ),
        }
    )

    exit_code = dev_status(runner=runner, http_probe=lambda url: True)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert runner.calls == [
        tuple(docker_compose_command("ps", "--format", "json")),
        tuple(supabase_command("status")),
    ]
    assert "supabase" in captured.out
    assert "healthy" in captured.out


def test_dev_down_redacts_secrets_from_command_failures(capsys) -> None:
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signature"
    secret = "service_role=super-secret"
    runner = FakeRunner(
        {
            tuple(docker_compose_command("down")): CommandResult(
                tuple(docker_compose_command("down")),
                1,
                "",
                f"failed with {fake_jwt} {secret}",
            )
        }
    )

    exit_code = dev_down(runner=runner)
    captured = capsys.readouterr()

    assert exit_code == 1
    assert fake_jwt not in captured.out
    assert "super-secret" not in captured.out
    assert "[REDACTED]" in captured.out


def test_dev_status_redacts_secrets_from_failed_supabase_status(capsys) -> None:
    fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.signature"
    secret = "SUPABASE_SERVICE_ROLE_KEY=service-secret"
    runner = FakeRunner(
        {
            tuple(docker_compose_command("ps", "--format", "json")): CommandResult(
                tuple(docker_compose_command("ps", "--format", "json")),
                0,
                "[]",
                "",
            ),
            tuple(supabase_command("status")): CommandResult(
                tuple(supabase_command("status")),
                1,
                f"stdout leaked {fake_jwt}",
                f"stderr leaked {secret}",
            ),
        }
    )

    exit_code = dev_status(runner=runner, http_probe=lambda url: True)
    captured = capsys.readouterr()

    assert exit_code == 1
    assert fake_jwt not in captured.out
    assert "service-secret" not in captured.out
    assert "[REDACTED]" in captured.out
