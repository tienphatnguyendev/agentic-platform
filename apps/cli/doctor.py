from __future__ import annotations

from dataclasses import dataclass

from apps.cli.commands import docker_info_command, supabase_version_command
from apps.cli.constants import REQUIRED_PORTS
from apps.cli.env import SecretStatus, classify_value
from apps.cli.ports import find_occupied_ports, format_port_issue
from apps.cli.processes import CommandRunner


@dataclass(frozen=True)
class DoctorReport:
    ok: bool
    issues: tuple[str, ...]
    warnings: tuple[str, ...]


def run_doctor(
    runner: CommandRunner,
    env_values: dict[str, str],
    check_ports: bool = True,
    env_file_exists: bool = True,
) -> DoctorReport:
    issues: list[str] = []
    warnings: list[str] = []

    if not env_file_exists:
        issues.append(".env is missing. Copy .env.example to .env before starting the local stack.")

    docker = runner.run(docker_info_command(), timeout=30)
    if not docker.ok:
        issues.append("Docker CLI is not ready. Start Docker Desktop or another Docker-compatible runtime.")

    supabase = runner.run(supabase_version_command(), timeout=30)
    if not supabase.ok:
        issues.append("Supabase CLI is not installed or not on PATH. Install Supabase CLI before starting the stack.")

    if check_ports:
        for occupied in find_occupied_ports(REQUIRED_PORTS):
            issues.append(format_port_issue(occupied))

    local_model_mode = env_values.get("LOCAL_MODEL_MODE", "")
    if local_model_mode != "dry_run":
        openai = classify_value("OPENAI_API_KEY", env_values.get("OPENAI_API_KEY"))
        anthropic = classify_value("ANTHROPIC_API_KEY", env_values.get("ANTHROPIC_API_KEY"))
        if openai is SecretStatus.MISSING and anthropic is SecretStatus.MISSING:
            issues.append("No provider key is set and LOCAL_MODEL_MODE is not dry_run.")

    for key, value in env_values.items():
        if classify_value(key, value) is SecretStatus.NON_LOCAL_LOOKING:
            warnings.append(f"{key} points outside localhost while Milestone 1 is local-only.")

    return DoctorReport(ok=not issues, issues=tuple(issues), warnings=tuple(warnings))
