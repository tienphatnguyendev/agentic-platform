from pathlib import Path

from apps.cli.constants import REQUIRED_PORTS
from apps.cli.doctor import DoctorReport, run_doctor
from apps.cli.processes import CommandResult


class FakeRunner:
    def __init__(self, results: dict[tuple[str, ...], CommandResult]) -> None:
        self.results = results
        self.calls: list[tuple[str, ...]] = []

    def run(self, args: list[str], cwd: Path | None = None, timeout: int = 60) -> CommandResult:
        key = tuple(args)
        self.calls.append(key)
        return self.results.get(key, CommandResult(key, 127, "", "missing"))


def test_doctor_uses_docker_and_supabase_cli() -> None:
    runner = FakeRunner(
        {
            ("docker", "info"): CommandResult(("docker", "info"), 0, "ok", ""),
            ("supabase", "--version"): CommandResult(("supabase", "--version"), 0, "1.0.0", ""),
        }
    )

    report = run_doctor(runner=runner, env_values={"LOCAL_MODEL_MODE": "dry_run"}, check_ports=False)

    assert report.ok
    assert ("docker", "info") in runner.calls
    assert ("supabase", "--version") in runner.calls


def test_doctor_reports_missing_docker_with_remediation() -> None:
    runner = FakeRunner(
        {
            ("docker", "info"): CommandResult(("docker", "info"), 1, "", "Cannot connect"),
            ("supabase", "--version"): CommandResult(("supabase", "--version"), 0, "1.0.0", ""),
        }
    )

    report = run_doctor(runner=runner, env_values={"LOCAL_MODEL_MODE": "dry_run"}, check_ports=False)

    assert isinstance(report, DoctorReport)
    assert not report.ok
    assert any("Docker CLI is not ready" in issue for issue in report.issues)
    assert any("Start Docker Desktop" in issue for issue in report.issues)


def test_doctor_reports_missing_env_file() -> None:
    runner = FakeRunner(
        {
            ("docker", "info"): CommandResult(("docker", "info"), 0, "ok", ""),
            ("supabase", "--version"): CommandResult(("supabase", "--version"), 0, "1.0.0", ""),
        }
    )

    report = run_doctor(
        runner=runner,
        env_values={"LOCAL_MODEL_MODE": "dry_run"},
        check_ports=False,
        env_file_exists=False,
    )

    assert not report.ok
    assert any("Copy .env.example to .env" in issue for issue in report.issues)


def test_doctor_warns_on_remote_mlflow_tracking_uri() -> None:
    runner = FakeRunner(
        {
            ("docker", "info"): CommandResult(("docker", "info"), 0, "ok", ""),
            ("supabase", "--version"): CommandResult(("supabase", "--version"), 0, "1.0.0", ""),
        }
    )

    report = run_doctor(
        runner=runner,
        env_values={
            "LOCAL_MODEL_MODE": "dry_run",
            "MLFLOW_TRACKING_URI": "https://mlflow.example.com",
        },
        check_ports=False,
    )

    assert report.ok
    assert any("MLFLOW_TRACKING_URI points outside localhost" in warning for warning in report.warnings)


def test_required_ports_include_supabase_inbucket() -> None:
    assert any(
        requirement.service == "supabase-inbucket"
        and requirement.host == "127.0.0.1"
        and requirement.port == 54324
        for requirement in REQUIRED_PORTS
    )
