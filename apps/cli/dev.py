from __future__ import annotations

from collections.abc import Callable
import re

from apps.cli.commands import docker_compose_command, supabase_command
from apps.cli.constants import COMPOSE_SERVICES, ENV_FILE, HTTP_SERVICE_URLS
from apps.cli.doctor import DoctorReport, run_doctor
from apps.cli.env import load_env_file
from apps.cli.health import (
    HealthState,
    ServiceStatus,
    classify_compose_service,
    combine_cli_and_http_state,
    parse_compose_ps,
    parse_supabase_status,
    probe_http,
)
from apps.cli.processes import CommandResult, CommandRunner


HttpProbe = Callable[[str], bool]

JWT_RE = re.compile(r"\b[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{6,}\b")
SECRET_ASSIGNMENT_RE = re.compile(
    r"\b(service_role|anon_key|SUPABASE_SERVICE_ROLE_KEY)=\S+",
    re.IGNORECASE,
)


def _runner(runner: CommandRunner | None) -> CommandRunner:
    return runner if runner is not None else CommandRunner()


def _env_values(env_values: dict[str, str] | None) -> tuple[dict[str, str], bool]:
    if env_values is not None:
        return env_values, True
    return load_env_file(ENV_FILE), ENV_FILE.exists()


def _print_doctor_report(report: DoctorReport) -> None:
    for issue in report.issues:
        print(f"issue {issue}")
    for warning in report.warnings:
        print(f"warning {warning}")
    if report.ok:
        print("doctor healthy")


def _has_local_only_warning(report: DoctorReport) -> bool:
    return any("points outside localhost" in warning and "local-only" in warning for warning in report.warnings)


def _redact_detail(detail: str) -> str:
    redacted = JWT_RE.sub("[REDACTED]", detail)
    return SECRET_ASSIGNMENT_RE.sub(lambda match: f"{match.group(1)}=[REDACTED]", redacted)


def _run_preflight(
    runner: CommandRunner,
    env_values: dict[str, str] | None,
    check_ports: bool,
) -> DoctorReport:
    values, env_file_exists = _env_values(env_values)
    return run_doctor(
        runner=runner,
        env_values=values,
        check_ports=check_ports,
        env_file_exists=env_file_exists,
    )


def _print_command_failure(name: str, result: CommandResult) -> None:
    detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
    detail = _redact_detail(detail)
    print(f"issue {name} failed: {detail}")


def dev_doctor(
    runner: CommandRunner | None = None,
    env_values: dict[str, str] | None = None,
    check_ports: bool = True,
) -> int:
    command_runner = _runner(runner)
    report = _run_preflight(command_runner, env_values, check_ports)
    _print_doctor_report(report)
    return 0 if report.ok else 1


def dev_up(
    runner: CommandRunner | None = None,
    env_values: dict[str, str] | None = None,
    check_ports: bool = True,
) -> int:
    command_runner = _runner(runner)
    report = _run_preflight(command_runner, env_values, check_ports)
    _print_doctor_report(report)
    if not report.ok or _has_local_only_warning(report):
        return 1

    supabase = command_runner.run(supabase_command("start"), timeout=120)
    if not supabase.ok:
        _print_command_failure("supabase start", supabase)
        return 1

    compose = command_runner.run(docker_compose_command("up", "-d"), timeout=120)
    if not compose.ok:
        _print_command_failure("docker compose up", compose)
        return 1

    return 0


def dev_down(runner: CommandRunner | None = None) -> int:
    command_runner = _runner(runner)
    compose = command_runner.run(docker_compose_command("down"), timeout=120)
    supabase = command_runner.run(supabase_command("stop"), timeout=120)

    if not compose.ok:
        _print_command_failure("docker compose down", compose)
    if not supabase.ok:
        _print_command_failure("supabase stop", supabase)

    return 0 if compose.ok and supabase.ok else 1


def _compose_detail(service: dict[str, str] | None) -> str:
    if not service:
        return "missing"

    state = service.get("State", "unknown")
    health = service.get("Health", "")
    return f"{state}/{health}" if health else state


def _compose_statuses(compose: CommandResult, http_probe: HttpProbe) -> list[ServiceStatus]:
    services = parse_compose_ps(compose.stdout) if compose.ok else {}
    statuses: list[ServiceStatus] = []
    for name in COMPOSE_SERVICES:
        service = services.get(name)
        cli_state = classify_compose_service(service)
        url = HTTP_SERVICE_URLS.get(name)
        http_ok = http_probe(url) if url and cli_state is not HealthState.UNAVAILABLE else None
        state = combine_cli_and_http_state(cli_state, http_ok)
        statuses.append(ServiceStatus(name=name, state=state, detail=_compose_detail(service)))
    return statuses


def _supabase_status(result: CommandResult) -> ServiceStatus:
    if not result.ok:
        detail = result.stderr.strip() or result.stdout.strip() or "status command failed"
        detail = _redact_detail(detail)
        return ServiceStatus("supabase", HealthState.UNAVAILABLE, detail)

    values = parse_supabase_status(result.stdout)
    if "api_url" in values:
        return ServiceStatus("supabase", HealthState.HEALTHY, values["api_url"])
    return ServiceStatus("supabase", HealthState.STARTING, "API URL not ready")


def _print_status_table(statuses: list[ServiceStatus]) -> None:
    print("name state detail")
    for status in statuses:
        print(f"{status.name} {status.state.value} {status.detail}")


def dev_status(
    runner: CommandRunner | None = None,
    http_probe: HttpProbe = probe_http,
) -> int:
    command_runner = _runner(runner)
    compose = command_runner.run(docker_compose_command("ps", "--format", "json"), timeout=60)
    supabase = command_runner.run(supabase_command("status"), timeout=60)

    statuses = [*_compose_statuses(compose, http_probe), _supabase_status(supabase)]
    _print_status_table(statuses)
    return 1 if any(status.state is HealthState.UNAVAILABLE for status in statuses) else 0
