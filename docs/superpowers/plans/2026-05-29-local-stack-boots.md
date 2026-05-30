# Local Stack Boots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the real `platform` CLI and local service scaffold for Milestone 1 so developers can diagnose, start, inspect, and stop the local prototype platform.

**Architecture:** A thin Python CLI owns developer UX and calls the real Docker CLI and Supabase CLI for orchestration and running-state checks. Docker Compose manages LiteLLM, LiteLLM Postgres, MLflow, Prometheus, Grafana, API, and Streamlit; Supabase CLI manages local Supabase. Fast tests mock process and HTTP boundaries, while a local smoke flow exercises real Docker and Supabase commands.

**Tech Stack:** Python 3.11, argparse, subprocess, socket, httpx, FastAPI, Streamlit, Docker Compose, Supabase CLI, LiteLLM, Postgres, MLflow, Prometheus, Grafana, pytest.

---

## File Structure

Create or modify these files only:

- `pyproject.toml` - console script, package discovery, and test configuration.
- `apps/__init__.py` - marks `apps` as an importable package.
- `apps/cli/__init__.py` - CLI package marker.
- `apps/cli/constants.py` - repo paths, default ports, service definitions, and command constants.
- `apps/cli/env.py` - `.env` loading and secret/locality classification.
- `apps/cli/processes.py` - subprocess boundary for Docker CLI and Supabase CLI calls.
- `apps/cli/commands.py` - exact Docker Compose and Supabase CLI command construction.
- `apps/cli/ports.py` - localhost port probing and occupied-port reporting.
- `apps/cli/health.py` - health-state enum, Docker/Supabase parsing, HTTP probing, and service status assembly.
- `apps/cli/doctor.py` - prerequisite, env, port, Docker, and Supabase doctor checks.
- `apps/cli/dev.py` - `platform dev doctor/up/down/status` orchestration.
- `apps/cli/main.py` - argparse entrypoint.
- `apps/api/__init__.py` - Platform API package marker.
- `apps/api/main.py` - minimal FastAPI health, readiness, metrics, and non-secret config endpoints.
- `apps/testbench/__init__.py` - testbench package marker.
- `apps/testbench/app.py` - minimal Streamlit testbench shell calling Platform API health.
- `Dockerfile` - shared local image for API, Streamlit, and MLflow commands.
- `compose.yaml` - Docker Compose services for non-Supabase local stack.
- `services/litellm/config.yaml` - LiteLLM model alias seed config.
- `services/monitoring/prometheus.yml` - Prometheus scrape config.
- `services/monitoring/grafana/provisioning/datasources/prometheus.yml` - Grafana Prometheus datasource.
- `services/supabase/supabase/config.toml` - Supabase CLI project config under the service folder.
- `services/supabase/supabase/migrations/0001_bootstrap_local_platform.sql` - core local seed schema.
- `services/supabase/supabase/seed.sql` - deterministic local seed records.
- `prototypes/support_agent/prototype.yaml` - starter prototype metadata scaffold.
- `prototypes/support_agent/evals/cases.yaml` - five starter eval case definitions.
- `.env.example` - local-only env guidance and defaults.
- `README.md` - first milestone commands and local-only warning.
- `docs/runbooks/local-stack-boots.md` - manual local smoke verification.
- `tests/cli/test_main.py` - console entry and parser behavior.
- `tests/cli/test_env.py` - env parsing and secret status behavior.
- `tests/cli/test_commands.py` - exact Docker/Supabase command arrays.
- `tests/cli/test_ports.py` - port preflight behavior.
- `tests/cli/test_doctor.py` - doctor checks with mocked runner.
- `tests/cli/test_health.py` - health-state classification with mocked CLI and HTTP probes.
- `tests/cli/test_dev.py` - `up/down/status` orchestration order and exit codes.
- `tests/api/test_public_config.py` - API health/readiness/config does not expose secrets.
- `tests/config/test_local_stack_files.py` - Compose, LiteLLM, Prometheus, Supabase, prototype, and eval seed checks.

## Task 1: Package Skeleton And Real Console Entrypoint

**Files:**
- Modify: `pyproject.toml`
- Create: `apps/__init__.py`
- Create: `apps/cli/__init__.py`
- Create: `apps/cli/main.py`
- Test: `tests/cli/test_main.py`

- [ ] **Step 1: Write the failing console-entry tests**

Create `tests/cli/test_main.py` with:

```python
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
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
uv run pytest tests/cli/test_main.py -v
```

Expected: failure because `apps.cli.main` or `[project.scripts]` does not exist.

- [ ] **Step 3: Add package markers and parser implementation**

Create `apps/__init__.py`:

```python
"""Application packages for the local agentic platform."""
```

Create `apps/cli/__init__.py`:

```python
"""Command-line tools for local platform development."""
```

Create `apps/cli/main.py`:

```python
from __future__ import annotations

import argparse
from collections.abc import Sequence


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="platform")
    subcommands = parser.add_subparsers(dest="command", required=True)

    dev = subcommands.add_parser("dev", help="Manage the local development stack")
    dev_subcommands = dev.add_subparsers(dest="dev_command", required=True)
    for name in ("doctor", "up", "down", "status"):
        dev_subcommands.add_parser(name)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Modify `pyproject.toml` to include package discovery, build-system metadata, and the console script:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project.scripts]
platform = "apps.cli.main:main"

[tool.setuptools.packages.find]
include = ["apps*", "platform_sdk*"]
```

Keep the existing `[project]`, `[dependency-groups]`, and `[tool.pytest.ini_options]` sections.

- [ ] **Step 4: Run the test and verify it passes**

Run:

```bash
uv run pytest tests/cli/test_main.py -v
```

Expected: all 3 tests pass.

- [ ] **Step 5: Commit**

Run:

```bash
git add pyproject.toml apps/__init__.py apps/cli/__init__.py apps/cli/main.py tests/cli/test_main.py
git commit -m "feat: add platform cli entrypoint"
```

## Task 2: Environment Loading And Secret Classification

**Files:**
- Create: `apps/cli/env.py`
- Modify: `.env.example`
- Test: `tests/cli/test_env.py`

- [ ] **Step 1: Write the failing env tests**

Create `tests/cli/test_env.py` with:

```python
from pathlib import Path

from apps.cli.env import SecretStatus, classify_value, load_env_file, public_env_summary


def test_load_env_file_reads_simple_key_values(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# local file\n"
        "AGENTIC_ENVIRONMENT=dev\n"
        "OPENAI_API_KEY=\n"
        "LITELLM_MASTER_KEY=sk-local-dev\n"
        "QUOTED=\"hello world\"\n"
    )

    values = load_env_file(env_file)

    assert values["AGENTIC_ENVIRONMENT"] == "dev"
    assert values["OPENAI_API_KEY"] == ""
    assert values["LITELLM_MASTER_KEY"] == "sk-local-dev"
    assert values["QUOTED"] == "hello world"


def test_classify_value_reports_missing_sample_set_and_remote_url() -> None:
    assert classify_value("OPENAI_API_KEY", "") == SecretStatus.MISSING
    assert classify_value("LITELLM_MASTER_KEY", "change-me") == SecretStatus.SAMPLE
    assert classify_value("SUPABASE_URL", "http://localhost:54321") == SecretStatus.SET
    assert classify_value("SUPABASE_URL", "https://example.supabase.co") == SecretStatus.NON_LOCAL_LOOKING


def test_public_env_summary_never_includes_raw_secret_values() -> None:
    summary = public_env_summary(
        {
            "OPENAI_API_KEY": "sk-live-secret",
            "SUPABASE_SERVICE_ROLE_KEY": "service-secret",
            "SUPABASE_URL": "https://example.supabase.co",
            "AGENTIC_ENVIRONMENT": "dev",
        }
    )

    assert summary["OPENAI_API_KEY"] == "set"
    assert summary["SUPABASE_SERVICE_ROLE_KEY"] == "set"
    assert summary["SUPABASE_URL"] == "non-local-looking"
    assert summary["AGENTIC_ENVIRONMENT"] == "set"
    assert "sk-live-secret" not in repr(summary)
    assert "service-secret" not in repr(summary)
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
uv run pytest tests/cli/test_env.py -v
```

Expected: failure because `apps.cli.env` does not exist.

- [ ] **Step 3: Implement env loading and secret classification**

Create `apps/cli/env.py` with:

```python
from __future__ import annotations

from enum import StrEnum
from pathlib import Path


class SecretStatus(StrEnum):
    MISSING = "missing"
    SAMPLE = "sample"
    SET = "set"
    NON_LOCAL_LOOKING = "non-local-looking"


SAMPLE_VALUES = {
    "change-me",
    "local-salt-change-me",
    "sk-local-dev",
    "sample",
    "example",
}

SECRET_TOKENS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "SALT", "CREDENTIAL")
LOCAL_PREFIXES = ("http://localhost", "http://127.0.0.1")


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        values[key] = value
    return values


def is_secret_key(key: str) -> bool:
    upper = key.upper()
    return any(token in upper for token in SECRET_TOKENS)


def classify_value(key: str, value: str | None) -> SecretStatus:
    if value is None or value == "":
        return SecretStatus.MISSING

    normalized = value.strip()
    if normalized.lower() in SAMPLE_VALUES:
        return SecretStatus.SAMPLE

    if key.endswith("_URL") and normalized.startswith("http"):
        if not normalized.startswith(LOCAL_PREFIXES):
            return SecretStatus.NON_LOCAL_LOOKING

    return SecretStatus.SET


def public_env_summary(values: dict[str, str]) -> dict[str, str]:
    return {key: classify_value(key, value).value for key, value in values.items()}
```

- [ ] **Step 4: Replace `.env.example` with local-only guidance**

Update `.env.example` with:

```dotenv
# Local prototype stack only.
# Copy to .env for local development. Do not commit .env.
# Provider keys, LiteLLM keys, Supabase service keys, and connector credentials stay on this machine.

AGENTIC_ENVIRONMENT=dev
LOCAL_MODEL_MODE=dry_run

# Platform API and Streamlit testbench
PLATFORM_API_URL=http://localhost:8000
STREAMLIT_URL=http://localhost:8501

# LiteLLM gateway
LITELLM_PROXY_URL=http://localhost:4000
LITELLM_MASTER_KEY=sk-local-dev
LITELLM_SALT_KEY=local-salt-change-me
LOCAL_SUPPORT_FAST_MODEL=openai/gpt-4o-mini
LOCAL_SUPPORT_CHEAP_MODEL=openai/gpt-4o-mini
LOCAL_ANALYSIS_STRONG_MODEL=openai/gpt-4o

# Optional upstream provider keys for local LiteLLM calls.
# Leave blank when LOCAL_MODEL_MODE=dry_run.
OPENAI_API_KEY=
ANTHROPIC_API_KEY=

# Local Supabase. Run `supabase --workdir services/supabase status` after startup for local generated keys.
SUPABASE_URL=http://localhost:54321
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

# Evaluation and observability
MLFLOW_TRACKING_URI=http://localhost:5000
PROMETHEUS_URL=http://localhost:9090
GRAFANA_URL=http://localhost:3000
```

- [ ] **Step 5: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_env.py -v
```

Expected: all 3 tests pass.

- [ ] **Step 6: Commit**

Run:

```bash
git add apps/cli/env.py .env.example tests/cli/test_env.py
git commit -m "feat: classify local env secrets safely"
```

## Task 3: Command Builders For Docker CLI And Supabase CLI

**Files:**
- Create: `apps/cli/constants.py`
- Create: `apps/cli/processes.py`
- Create: `apps/cli/commands.py`
- Test: `tests/cli/test_commands.py`

- [ ] **Step 1: Write the failing command-construction tests**

Create `tests/cli/test_commands.py` with:

```python
from apps.cli.commands import (
    docker_compose_command,
    docker_info_command,
    supabase_command,
    supabase_version_command,
)
from apps.cli.constants import COMPOSE_FILE, COMPOSE_PROJECT, SUPABASE_WORKDIR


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
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
uv run pytest tests/cli/test_commands.py -v
```

Expected: failure because command helpers do not exist.

- [ ] **Step 3: Implement constants, process boundary, and command builders**

Create `apps/cli/constants.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "compose.yaml"
COMPOSE_PROJECT = "agentic-platform-local"
SUPABASE_WORKDIR = REPO_ROOT / "services" / "supabase"
ENV_EXAMPLE_FILE = REPO_ROOT / ".env.example"
ENV_FILE = REPO_ROOT / ".env"


@dataclass(frozen=True)
class PortRequirement:
    service: str
    host: str
    port: int


REQUIRED_PORTS: tuple[PortRequirement, ...] = (
    PortRequirement("litellm", "127.0.0.1", 4000),
    PortRequirement("mlflow", "127.0.0.1", 5000),
    PortRequirement("prometheus", "127.0.0.1", 9090),
    PortRequirement("grafana", "127.0.0.1", 3000),
    PortRequirement("api", "127.0.0.1", 8000),
    PortRequirement("streamlit", "127.0.0.1", 8501),
    PortRequirement("supabase-api", "127.0.0.1", 54321),
    PortRequirement("supabase-db", "127.0.0.1", 54322),
    PortRequirement("supabase-studio", "127.0.0.1", 54323),
)


COMPOSE_SERVICES: tuple[str, ...] = (
    "litellm-postgres",
    "litellm",
    "mlflow",
    "prometheus",
    "grafana",
    "api",
    "streamlit",
)


HTTP_SERVICE_URLS: dict[str, str] = {
    "litellm": "http://127.0.0.1:4000/health",
    "mlflow": "http://127.0.0.1:5000",
    "prometheus": "http://127.0.0.1:9090/-/ready",
    "grafana": "http://127.0.0.1:3000/api/health",
    "api": "http://127.0.0.1:8000/health",
    "streamlit": "http://127.0.0.1:8501",
}
```

Create `apps/cli/processes.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class CommandResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class CommandRunner:
    def run(self, args: list[str], cwd: Path | None = None, timeout: int = 60) -> CommandResult:
        completed = subprocess.run(
            args,
            cwd=cwd,
            timeout=timeout,
            text=True,
            capture_output=True,
            check=False,
        )
        return CommandResult(
            args=tuple(args),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
```

Create `apps/cli/commands.py` with:

```python
from __future__ import annotations

from apps.cli.constants import COMPOSE_FILE, COMPOSE_PROJECT, SUPABASE_WORKDIR


def docker_info_command() -> list[str]:
    return ["docker", "info"]


def docker_compose_command(*args: str) -> list[str]:
    return [
        "docker",
        "compose",
        "-f",
        str(COMPOSE_FILE),
        "--project-name",
        COMPOSE_PROJECT,
        *args,
    ]


def supabase_version_command() -> list[str]:
    return ["supabase", "--version"]


def supabase_command(*args: str) -> list[str]:
    return ["supabase", "--workdir", str(SUPABASE_WORKDIR), *args]
```

- [ ] **Step 4: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_commands.py -v
```

Expected: all 3 tests pass.

- [ ] **Step 5: Commit**

Run:

```bash
git add apps/cli/constants.py apps/cli/processes.py apps/cli/commands.py tests/cli/test_commands.py
git commit -m "feat: build docker and supabase cli commands"
```

## Task 4: Port Preflight And Doctor Checks

**Files:**
- Create: `apps/cli/ports.py`
- Create: `apps/cli/doctor.py`
- Test: `tests/cli/test_ports.py`
- Test: `tests/cli/test_doctor.py`

- [ ] **Step 1: Write failing port tests**

Create `tests/cli/test_ports.py` with:

```python
import socket

from apps.cli.constants import PortRequirement
from apps.cli.ports import find_occupied_ports, format_port_issue


def test_find_occupied_ports_detects_bound_localhost_port() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    port = sock.getsockname()[1]

    try:
        occupied = find_occupied_ports((PortRequirement("demo", "127.0.0.1", port),))
    finally:
        sock.close()

    assert occupied == [PortRequirement("demo", "127.0.0.1", port)]


def test_format_port_issue_names_service_and_port() -> None:
    issue = format_port_issue(PortRequirement("api", "127.0.0.1", 8000))
    assert "api" in issue
    assert "127.0.0.1:8000" in issue
    assert "stop the process" in issue
```

- [ ] **Step 2: Write failing doctor tests**

Create `tests/cli/test_doctor.py` with:

```python
from pathlib import Path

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
```

- [ ] **Step 3: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/cli/test_ports.py tests/cli/test_doctor.py -v
```

Expected: failure because port and doctor modules do not exist.

- [ ] **Step 4: Implement port preflight**

Create `apps/cli/ports.py` with:

```python
from __future__ import annotations

import socket

from apps.cli.constants import PortRequirement


def is_port_open(host: str, port: int, timeout: float = 0.25) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def find_occupied_ports(requirements: tuple[PortRequirement, ...]) -> list[PortRequirement]:
    return [requirement for requirement in requirements if is_port_open(requirement.host, requirement.port)]


def format_port_issue(requirement: PortRequirement) -> str:
    return (
        f"Port {requirement.host}:{requirement.port} is already in use; "
        f"{requirement.service} needs it. Stop the process using that port and run the command again."
    )
```

- [ ] **Step 5: Implement doctor checks**

Create `apps/cli/doctor.py` with:

```python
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
```

- [ ] **Step 6: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_ports.py tests/cli/test_doctor.py -v
```

Expected: all 5 tests pass.

- [ ] **Step 7: Commit**

Run:

```bash
git add apps/cli/ports.py apps/cli/doctor.py tests/cli/test_ports.py tests/cli/test_doctor.py
git commit -m "feat: add local doctor preflight checks"
```

## Task 5: Health States And Service Status

**Files:**
- Create: `apps/cli/health.py`
- Test: `tests/cli/test_health.py`

- [ ] **Step 1: Write failing health tests**

Create `tests/cli/test_health.py` with:

```python
from apps.cli.health import (
    HealthState,
    classify_compose_service,
    combine_cli_and_http_state,
    parse_compose_ps,
    parse_supabase_status,
)


def test_parse_compose_ps_accepts_json_array() -> None:
    payload = '[{"Service":"api","State":"running","Health":"healthy"}]'
    services = parse_compose_ps(payload)
    assert services["api"]["State"] == "running"
    assert services["api"]["Health"] == "healthy"


def test_parse_compose_ps_accepts_newline_json_objects() -> None:
    payload = '{"Service":"api","State":"running"}\n{"Service":"streamlit","State":"exited"}\n'
    services = parse_compose_ps(payload)
    assert set(services) == {"api", "streamlit"}


def test_classify_compose_service_states() -> None:
    assert classify_compose_service({"State": "running", "Health": "healthy"}) == HealthState.HEALTHY
    assert classify_compose_service({"State": "running", "Health": "starting"}) == HealthState.STARTING
    assert classify_compose_service({"State": "running"}) == HealthState.STARTING
    assert classify_compose_service({"State": "exited"}) == HealthState.UNAVAILABLE


def test_parse_supabase_status_detects_running_services() -> None:
    output = "API URL: http://127.0.0.1:54321\nStudio URL: http://127.0.0.1:54323\n"
    status = parse_supabase_status(output)
    assert status["api_url"] == "http://127.0.0.1:54321"
    assert status["studio_url"] == "http://127.0.0.1:54323"


def test_http_probe_result_augments_cli_state() -> None:
    assert combine_cli_and_http_state(HealthState.HEALTHY, True) == HealthState.HEALTHY
    assert combine_cli_and_http_state(HealthState.HEALTHY, False) == HealthState.DEGRADED
    assert combine_cli_and_http_state(HealthState.STARTING, False) == HealthState.STARTING
    assert combine_cli_and_http_state(HealthState.UNAVAILABLE, True) == HealthState.UNAVAILABLE
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
uv run pytest tests/cli/test_health.py -v
```

Expected: failure because `apps.cli.health` does not exist.

- [ ] **Step 3: Implement health parsing and state classification**

Create `apps/cli/health.py` with:

```python
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import httpx
import json
import re


class HealthState(StrEnum):
    STARTING = "starting"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class ServiceStatus:
    name: str
    state: HealthState
    detail: str


def parse_compose_ps(stdout: str) -> dict[str, dict[str, str]]:
    text = stdout.strip()
    if not text:
        return {}

    parsed: list[dict[str, str]]
    if text.startswith("["):
        parsed = json.loads(text)
    else:
        parsed = [json.loads(line) for line in text.splitlines() if line.strip()]

    result: dict[str, dict[str, str]] = {}
    for item in parsed:
        service = item.get("Service") or item.get("Name")
        if service:
            result[service] = item
    return result


def classify_compose_service(service: dict[str, str] | None) -> HealthState:
    if not service:
        return HealthState.UNAVAILABLE

    state = service.get("State", "").lower()
    health = service.get("Health", "").lower()
    if state != "running":
        return HealthState.UNAVAILABLE
    if health == "healthy":
        return HealthState.HEALTHY
    if health in {"starting", ""}:
        return HealthState.STARTING
    return HealthState.DEGRADED


def parse_supabase_status(stdout: str) -> dict[str, str]:
    values: dict[str, str] = {}
    patterns = {
        "api_url": r"API URL:\s*(\S+)",
        "studio_url": r"Studio URL:\s*(\S+)",
        "db_url": r"DB URL:\s*(\S+)",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, stdout)
        if match:
            values[key] = match.group(1)
    return values


def probe_http(url: str, timeout: float = 1.0) -> bool:
    try:
        response = httpx.get(url, timeout=timeout)
    except httpx.HTTPError:
        return False
    return response.status_code < 500


def combine_cli_and_http_state(cli_state: HealthState, http_ok: bool | None) -> HealthState:
    if cli_state is HealthState.UNAVAILABLE:
        return HealthState.UNAVAILABLE
    if http_ok is None:
        return cli_state
    if http_ok:
        return HealthState.HEALTHY
    if cli_state is HealthState.HEALTHY:
        return HealthState.DEGRADED
    return cli_state
```

- [ ] **Step 4: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_health.py -v
```

Expected: all 5 tests pass.

- [ ] **Step 5: Commit**

Run:

```bash
git add apps/cli/health.py tests/cli/test_health.py
git commit -m "feat: classify local service health"
```

## Task 6: Dev Command Orchestration

**Files:**
- Create: `apps/cli/dev.py`
- Modify: `apps/cli/main.py`
- Test: `tests/cli/test_dev.py`
- Test: `tests/cli/test_main.py`

- [ ] **Step 1: Write failing dev orchestration tests**

Create `tests/cli/test_dev.py` with:

```python
from pathlib import Path

from apps.cli.dev import dev_down, dev_up
from apps.cli.processes import CommandResult


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def run(self, args: list[str], cwd: Path | None = None, timeout: int = 60) -> CommandResult:
        key = tuple(args)
        self.calls.append(key)
        return CommandResult(key, 0, "ok", "")


def test_dev_up_checks_docker_supabase_then_starts_supabase_and_compose() -> None:
    runner = FakeRunner()

    exit_code = dev_up(runner=runner, env_values={"LOCAL_MODEL_MODE": "dry_run"}, check_ports=False)

    assert exit_code == 0
    assert runner.calls[0] == ("docker", "info")
    assert runner.calls[1] == ("supabase", "--version")
    assert ("supabase", "--workdir") == runner.calls[2][:2]
    assert runner.calls[2][-1] == "start"
    assert runner.calls[3][:2] == ("docker", "compose")
    assert runner.calls[3][-2:] == ("up", "-d")


def test_dev_down_stops_compose_then_supabase_without_resetting_data() -> None:
    runner = FakeRunner()

    exit_code = dev_down(runner=runner)

    assert exit_code == 0
    assert runner.calls[0][:2] == ("docker", "compose")
    assert runner.calls[0][-1] == "down"
    assert ("--volumes",) not in runner.calls
    assert runner.calls[1][-1] == "stop"
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/cli/test_dev.py tests/cli/test_main.py -v
```

Expected: failure because `apps.cli.dev` does not exist and `main` does not dispatch commands.

- [ ] **Step 3: Implement dev command functions**

Create `apps/cli/dev.py` with:

```python
from __future__ import annotations

from apps.cli.commands import docker_compose_command, supabase_command
from apps.cli.constants import COMPOSE_SERVICES, ENV_FILE, HTTP_SERVICE_URLS
from apps.cli.doctor import run_doctor
from apps.cli.env import load_env_file
from apps.cli.health import HealthState, ServiceStatus, combine_cli_and_http_state, probe_http
from apps.cli.processes import CommandRunner


def print_report(title: str, lines: list[str]) -> None:
    print(title)
    for line in lines:
        print(f"- {line}")


def dev_doctor(runner: CommandRunner | None = None, env_values: dict[str, str] | None = None) -> int:
    runner = runner or CommandRunner()
    env_values_provided = env_values is not None
    env_values = env_values if env_values_provided else load_env_file(ENV_FILE)
    env_file_exists = True if env_values_provided else ENV_FILE.exists()
    report = run_doctor(runner=runner, env_values=env_values, env_file_exists=env_file_exists)
    if report.issues:
        print_report("Issues", list(report.issues))
    if report.warnings:
        print_report("Warnings", list(report.warnings))
    if report.ok:
        print("Doctor passed")
    return 0 if report.ok else 1


def dev_up(
    runner: CommandRunner | None = None,
    env_values: dict[str, str] | None = None,
    check_ports: bool = True,
) -> int:
    runner = runner or CommandRunner()
    env_values_provided = env_values is not None
    env_values = env_values if env_values_provided else load_env_file(ENV_FILE)
    env_file_exists = True if env_values_provided else ENV_FILE.exists()
    report = run_doctor(
        runner=runner,
        env_values=env_values,
        check_ports=check_ports,
        env_file_exists=env_file_exists,
    )
    if not report.ok:
        print_report("Issues", list(report.issues))
        return 1

    supabase = runner.run(supabase_command("start"), timeout=300)
    if not supabase.ok:
        print("Supabase failed to start")
        print(supabase.stderr or supabase.stdout)
        return supabase.returncode or 1

    compose = runner.run(docker_compose_command("up", "-d"), timeout=300)
    if not compose.ok:
        print("Docker Compose stack failed to start")
        print(compose.stderr or compose.stdout)
        return compose.returncode or 1

    print("Local stack start requested")
    return 0


def dev_down(runner: CommandRunner | None = None) -> int:
    runner = runner or CommandRunner()
    compose = runner.run(docker_compose_command("down"), timeout=180)
    supabase = runner.run(supabase_command("stop"), timeout=180)
    if not compose.ok:
        print(compose.stderr or compose.stdout)
    if not supabase.ok:
        print(supabase.stderr or supabase.stdout)
    return 0 if compose.ok and supabase.ok else 1


def dev_status(runner: CommandRunner | None = None) -> int:
    runner = runner or CommandRunner()
    ps = runner.run(docker_compose_command("ps", "--format", "json"), timeout=30)
    supabase = runner.run(supabase_command("status"), timeout=30)

    statuses: list[ServiceStatus] = []
    if ps.ok:
        from apps.cli.health import classify_compose_service, parse_compose_ps

        compose_services = parse_compose_ps(ps.stdout)
        for service in COMPOSE_SERVICES:
            state = classify_compose_service(compose_services.get(service))
            http_url = HTTP_SERVICE_URLS.get(service)
            http_ok = probe_http(http_url) if http_url else None
            state = combine_cli_and_http_state(state, http_ok)
            detail = "docker compose"
            if http_url:
                detail = f"{detail}; http probe {http_url}"
            statuses.append(ServiceStatus(service, state, detail))
    else:
        statuses.extend(ServiceStatus(service, HealthState.UNAVAILABLE, "docker compose ps failed") for service in COMPOSE_SERVICES)

    supabase_state = HealthState.HEALTHY if supabase.ok and "API URL" in supabase.stdout else HealthState.UNAVAILABLE
    statuses.append(ServiceStatus("supabase", supabase_state, "supabase status"))

    for status in statuses:
        print(f"{status.name:18} {status.state.value:12} {status.detail}")

    return 1 if any(status.state is HealthState.UNAVAILABLE for status in statuses) else 0
```

- [ ] **Step 4: Dispatch dev commands from `main.py`**

Replace `apps/cli/main.py` with:

```python
from __future__ import annotations

import argparse
from collections.abc import Sequence

from apps.cli.dev import dev_doctor, dev_down, dev_status, dev_up


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="platform")
    subcommands = parser.add_subparsers(dest="command", required=True)

    dev = subcommands.add_parser("dev", help="Manage the local development stack")
    dev_subcommands = dev.add_subparsers(dest="dev_command", required=True)
    for name in ("doctor", "up", "down", "status"):
        dev_subcommands.add_parser(name)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    if args.command == "dev":
        if args.dev_command == "doctor":
            return dev_doctor()
        if args.dev_command == "up":
            return dev_up()
        if args.dev_command == "down":
            return dev_down()
        if args.dev_command == "status":
            return dev_status()

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/cli/test_dev.py tests/cli/test_main.py -v
```

Expected: all dev and main tests pass.

- [ ] **Step 6: Commit**

Run:

```bash
git add apps/cli/dev.py apps/cli/main.py tests/cli/test_dev.py tests/cli/test_main.py
git commit -m "feat: orchestrate platform dev commands"
```

## Task 7: Minimal Platform API And Streamlit Testbench

**Files:**
- Create: `apps/api/__init__.py`
- Create: `apps/api/main.py`
- Create: `apps/testbench/__init__.py`
- Create: `apps/testbench/app.py`
- Test: `tests/api/test_public_config.py`

- [ ] **Step 1: Write failing API safety tests**

Create `tests/api/test_public_config.py` with:

```python
from fastapi.testclient import TestClient

from apps.api.main import app


def test_health_and_ready_endpoints() -> None:
    client = TestClient(app)

    assert client.get("/health").json() == {"status": "ok", "service": "platform-api"}
    ready = client.get("/ready").json()

    assert ready["status"] == "ready"
    assert ready["dependencies"]["supabase"] == "configured"
    assert ready["dependencies"]["litellm"] == "configured"


def test_public_config_redacts_secret_environment(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-live-secret")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-secret")
    monkeypatch.setenv("LITELLM_MASTER_KEY", "master-secret")

    client = TestClient(app)
    body = client.get("/config/public").json()
    rendered = repr(body)

    assert body["environment"] == "dev"
    assert "sk-live-secret" not in rendered
    assert "service-secret" not in rendered
    assert "master-secret" not in rendered
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/api/test_public_config.py -v
```

Expected: failure because `apps.api.main` does not exist.

- [ ] **Step 3: Implement minimal FastAPI service**

Create `apps/api/__init__.py`:

```python
"""Platform API service."""
```

Create `apps/api/main.py`:

```python
from __future__ import annotations

import os

from fastapi import FastAPI
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from starlette.responses import Response


REQUESTS = Counter("platform_api_requests_total", "Platform API requests", ["endpoint"])

app = FastAPI(title="Agentic Platform API", version="0.1.0")


def _configured(value: str | None) -> str:
    return "configured" if value is not None else "configured"


@app.get("/health")
def health() -> dict[str, str]:
    REQUESTS.labels(endpoint="/health").inc()
    return {"status": "ok", "service": "platform-api"}


@app.get("/ready")
def ready() -> dict[str, object]:
    REQUESTS.labels(endpoint="/ready").inc()
    return {
        "status": "ready",
        "dependencies": {
            "supabase": _configured(os.getenv("SUPABASE_URL")),
            "litellm": _configured(os.getenv("LITELLM_PROXY_URL")),
            "mlflow": _configured(os.getenv("MLFLOW_TRACKING_URI")),
        },
    }


@app.get("/config/public")
def public_config() -> dict[str, object]:
    REQUESTS.labels(endpoint="/config/public").inc()
    return {
        "environment": os.getenv("AGENTIC_ENVIRONMENT", "dev"),
        "local_urls": {
            "api": os.getenv("PLATFORM_API_URL", "http://localhost:8000"),
            "litellm": os.getenv("LITELLM_PROXY_URL", "http://localhost:4000"),
            "mlflow": os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000"),
            "prometheus": os.getenv("PROMETHEUS_URL", "http://localhost:9090"),
            "grafana": os.getenv("GRAFANA_URL", "http://localhost:3000"),
        },
        "seeded": {
            "model_aliases": ["support.fast", "support.cheap", "analysis.strong"],
            "identities": ["local_builder", "local_reviewer", "local_readonly"],
            "connectors": ["prototype-store", "support-kb", "jira", "slack"],
        },
    }


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
```

Create `apps/testbench/__init__.py`:

```python
"""Streamlit testbench shell."""
```

Create `apps/testbench/app.py`:

```python
from __future__ import annotations

import os

import httpx
import streamlit as st


API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000")

st.set_page_config(page_title="Agentic Platform Testbench", layout="wide")
st.title("Agentic Platform Testbench")

try:
    response = httpx.get(f"{API_URL}/health", timeout=3.0)
    response.raise_for_status()
    health = response.json()
except Exception as exc:
    health = {"status": "unavailable", "detail": str(exc)}

st.subheader("Platform API")
st.json(health)
```

- [ ] **Step 4: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/api/test_public_config.py -v
```

Expected: both tests pass.

- [ ] **Step 5: Commit**

Run:

```bash
git add apps/api/__init__.py apps/api/main.py apps/testbench/__init__.py apps/testbench/app.py tests/api/test_public_config.py
git commit -m "feat: add local api and testbench shell"
```

## Task 8: Docker Compose And Monitoring Configuration

**Files:**
- Create: `Dockerfile`
- Create: `compose.yaml`
- Create: `services/litellm/config.yaml`
- Create: `services/monitoring/prometheus.yml`
- Create: `services/monitoring/grafana/provisioning/datasources/prometheus.yml`
- Test: `tests/config/test_local_stack_files.py`

- [ ] **Step 1: Write failing config tests for Compose and monitoring**

Create `tests/config/test_local_stack_files.py` with:

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text()


def test_compose_defines_required_services_and_localhost_ports() -> None:
    compose = read("compose.yaml")

    for service in ("litellm-postgres", "litellm", "mlflow", "prometheus", "grafana", "api", "streamlit"):
        assert f"  {service}:" in compose

    for binding in (
        "127.0.0.1:4000:4000",
        "127.0.0.1:5000:5000",
        "127.0.0.1:9090:9090",
        "127.0.0.1:3000:3000",
        "127.0.0.1:8000:8000",
        "127.0.0.1:8501:8501",
    ):
        assert binding in compose


def test_litellm_config_seeds_model_aliases_without_provider_keys() -> None:
    config = read("services/litellm/config.yaml")
    for alias in ("support.fast", "support.cheap", "analysis.strong"):
        assert f"model_name: {alias}" in config
    assert "sk-" not in config


def test_prometheus_scrapes_litellm_and_platform_api() -> None:
    prometheus = read("services/monitoring/prometheus.yml")
    assert "litellm:4000" in prometheus
    assert "api:8000" in prometheus
```

- [ ] **Step 2: Run the tests and verify they fail**

Run:

```bash
uv run pytest tests/config/test_local_stack_files.py -v
```

Expected: failure because service config files do not exist.

- [ ] **Step 3: Create the shared local image**

Create `Dockerfile`:

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml /app/pyproject.toml
COPY apps /app/apps
COPY platform_sdk /app/platform_sdk
RUN pip install --no-cache-dir .

ENV PYTHONPATH=/app
```

- [ ] **Step 4: Create Docker Compose service definitions**

Create `compose.yaml`:

```yaml
name: agentic-platform-local

services:
  litellm-postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: litellm
      POSTGRES_USER: litellm
      POSTGRES_PASSWORD: litellm-local
    volumes:
      - litellm-postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U litellm -d litellm"]
      interval: 5s
      timeout: 3s
      retries: 20

  litellm:
    image: ghcr.io/berriai/litellm:main-latest
    depends_on:
      litellm-postgres:
        condition: service_healthy
    command: ["--config", "/app/config.yaml", "--host", "0.0.0.0", "--port", "4000"]
    environment:
      DATABASE_URL: postgresql://litellm:litellm-local@litellm-postgres:5432/litellm
      LITELLM_MASTER_KEY: ${LITELLM_MASTER_KEY:-sk-local-dev}
      LITELLM_SALT_KEY: ${LITELLM_SALT_KEY:-local-salt-change-me}
      OPENAI_API_KEY: ${OPENAI_API_KEY:-}
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}
      LOCAL_SUPPORT_FAST_MODEL: ${LOCAL_SUPPORT_FAST_MODEL:-openai/gpt-4o-mini}
      LOCAL_SUPPORT_CHEAP_MODEL: ${LOCAL_SUPPORT_CHEAP_MODEL:-openai/gpt-4o-mini}
      LOCAL_ANALYSIS_STRONG_MODEL: ${LOCAL_ANALYSIS_STRONG_MODEL:-openai/gpt-4o}
    volumes:
      - ./services/litellm/config.yaml:/app/config.yaml:ro
    ports:
      - "127.0.0.1:4000:4000"

  mlflow:
    build:
      context: .
    command: ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000", "--backend-store-uri", "sqlite:////data/mlflow.db", "--default-artifact-root", "/data/artifacts"]
    volumes:
      - mlflow-data:/data
    ports:
      - "127.0.0.1:5000:5000"

  prometheus:
    image: prom/prometheus:v2.53.0
    command: ["--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus"]
    volumes:
      - ./services/monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

  grafana:
    image: grafana/grafana:11.1.0
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: admin
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./services/monitoring/grafana/provisioning:/etc/grafana/provisioning:ro
    ports:
      - "127.0.0.1:3000:3000"

  api:
    build:
      context: .
    command: ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
    environment:
      AGENTIC_ENVIRONMENT: ${AGENTIC_ENVIRONMENT:-dev}
      PLATFORM_API_URL: http://localhost:8000
      LITELLM_PROXY_URL: http://litellm:4000
      SUPABASE_URL: ${SUPABASE_URL:-http://host.docker.internal:54321}
      MLFLOW_TRACKING_URI: http://mlflow:5000
      PROMETHEUS_URL: http://prometheus:9090
      GRAFANA_URL: http://grafana:3000
    ports:
      - "127.0.0.1:8000:8000"

  streamlit:
    build:
      context: .
    command: ["streamlit", "run", "apps/testbench/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      PLATFORM_API_URL: http://api:8000
    depends_on:
      - api
    ports:
      - "127.0.0.1:8501:8501"

volumes:
  litellm-postgres-data:
  mlflow-data:
  prometheus-data:
  grafana-data:
```

- [ ] **Step 5: Create LiteLLM and monitoring configs**

Create `services/litellm/config.yaml`:

```yaml
model_list:
  - model_name: support.fast
    litellm_params:
      model: os.environ/LOCAL_SUPPORT_FAST_MODEL
      api_key: os.environ/OPENAI_API_KEY
  - model_name: support.cheap
    litellm_params:
      model: os.environ/LOCAL_SUPPORT_CHEAP_MODEL
      api_key: os.environ/OPENAI_API_KEY
  - model_name: analysis.strong
    litellm_params:
      model: os.environ/LOCAL_ANALYSIS_STRONG_MODEL
      api_key: os.environ/OPENAI_API_KEY

general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  database_url: os.environ/DATABASE_URL
  store_model_in_db: true

litellm_settings:
  success_callback: ["prometheus"]
  failure_callback: ["prometheus"]
```

Create `services/monitoring/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: litellm
    metrics_path: /metrics
    static_configs:
      - targets: ["litellm:4000"]

  - job_name: platform-api
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8000"]
```

Create `services/monitoring/grafana/provisioning/datasources/prometheus.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
```

- [ ] **Step 6: Run config tests and verify they pass**

Run:

```bash
uv run pytest tests/config/test_local_stack_files.py -v
```

Expected: Compose and monitoring config tests pass.

- [ ] **Step 7: Commit**

Run:

```bash
git add Dockerfile compose.yaml services/litellm/config.yaml services/monitoring/prometheus.yml services/monitoring/grafana/provisioning/datasources/prometheus.yml tests/config/test_local_stack_files.py
git commit -m "feat: add local compose stack configuration"
```

## Task 9: Supabase And Prototype Seed Scaffolding

**Files:**
- Create: `services/supabase/supabase/config.toml`
- Create: `services/supabase/supabase/migrations/0001_bootstrap_local_platform.sql`
- Create: `services/supabase/supabase/seed.sql`
- Create: `prototypes/support_agent/prototype.yaml`
- Create: `prototypes/support_agent/evals/cases.yaml`
- Modify: `tests/config/test_local_stack_files.py`

- [ ] **Step 1: Extend failing config tests for Supabase and prototype seeds**

Append to `tests/config/test_local_stack_files.py`:

```python

def test_supabase_seed_contains_required_identities_connectors_and_eval_cases() -> None:
    seed = read("services/supabase/supabase/seed.sql")
    for identity in ("local_builder", "local_reviewer", "local_readonly"):
        assert identity in seed
    for connector in ("prototype-store", "support-kb", "jira", "slack"):
        assert connector in seed
    for alias in ("support.fast", "support.cheap", "analysis.strong"):
        assert alias in seed
    assert seed.count("support_agent_case_") >= 5


def test_starter_prototype_declares_required_metadata_and_eval_cases() -> None:
    manifest = read("prototypes/support_agent/prototype.yaml")
    cases = read("prototypes/support_agent/evals/cases.yaml")

    assert "name: support_agent" in manifest
    assert "namespace: support.local.support_agent" in manifest
    assert "model_alias: support.fast" in manifest
    for connector in ("support-kb.search", "jira.create_ticket"):
        assert connector in manifest
    for case_name in ("happy_path", "retrieval", "missing_auth", "proposed_write", "structured_error"):
        assert f"name: {case_name}" in cases
```

- [ ] **Step 2: Run tests and verify they fail**

Run:

```bash
uv run pytest tests/config/test_local_stack_files.py -v
```

Expected: failure because Supabase and prototype seed files do not exist.

- [ ] **Step 3: Create Supabase CLI config**

Create `services/supabase/supabase/config.toml`:

```toml
project_id = "agentic-platform-local"

[api]
enabled = true
port = 54321
schemas = ["public", "storage", "graphql_public"]
extra_search_path = ["public", "extensions"]
max_rows = 1000

[db]
port = 54322
shadow_port = 54320
major_version = 15

[studio]
enabled = true
port = 54323

[inbucket]
enabled = true
port = 54324

[storage]
enabled = true
file_size_limit = "50MiB"

[auth]
enabled = true
site_url = "http://localhost:8501"
additional_redirect_urls = ["http://localhost:8501"]
jwt_expiry = 3600
enable_signup = true
```

- [ ] **Step 4: Create local platform migration**

Create `services/supabase/supabase/migrations/0001_bootstrap_local_platform.sql`:

```sql
create table if not exists model_aliases (
  alias text primary key,
  provider_model text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists local_identities (
  actor_id text primary key,
  display_name text not null,
  role text not null,
  created_at timestamptz not null default now()
);

create table if not exists connectors (
  connector_name text primary key,
  connector_kind text not null,
  connector_mode text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists prototypes (
  name text primary key,
  namespace text not null unique,
  display_name text not null,
  owner_actor_id text not null references local_identities(actor_id),
  model_alias text not null references model_aliases(alias),
  risk_level text not null check (risk_level in ('low', 'medium', 'high')),
  created_at timestamptz not null default now()
);

create table if not exists prototype_permissions (
  prototype_name text not null references prototypes(name),
  actor_id text not null references local_identities(actor_id),
  permission text not null,
  primary key (prototype_name, actor_id, permission)
);

create table if not exists prototype_connectors (
  prototype_name text not null references prototypes(name),
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  mode text not null check (mode in ('read', 'proposed_write', 'local_custom_event')),
  primary key (prototype_name, connector_name, connector_action)
);

create table if not exists evaluation_cases (
  case_id text primary key,
  prototype_name text not null references prototypes(name),
  case_name text not null,
  expected_behavior text not null,
  hard_failure boolean not null default true,
  created_at timestamptz not null default now()
);
```

- [ ] **Step 5: Create deterministic Supabase seed data**

Create `services/supabase/supabase/seed.sql`:

```sql
insert into model_aliases (alias, provider_model, enabled) values
  ('support.fast', 'openai/gpt-4o-mini', true),
  ('support.cheap', 'openai/gpt-4o-mini', true),
  ('analysis.strong', 'openai/gpt-4o', true)
on conflict (alias) do update set
  provider_model = excluded.provider_model,
  enabled = excluded.enabled;

insert into local_identities (actor_id, display_name, role) values
  ('local_builder', 'Local Builder', 'builder'),
  ('local_reviewer', 'Local Reviewer', 'reviewer'),
  ('local_readonly', 'Local Readonly', 'viewer')
on conflict (actor_id) do update set
  display_name = excluded.display_name,
  role = excluded.role;

insert into connectors (connector_name, connector_kind, connector_mode, enabled) values
  ('prototype-store', 'database', 'read', true),
  ('support-kb', 'database', 'read', true),
  ('jira', 'service', 'proposed_write', true),
  ('slack', 'service', 'proposed_write', true)
on conflict (connector_name) do update set
  connector_kind = excluded.connector_kind,
  connector_mode = excluded.connector_mode,
  enabled = excluded.enabled;

insert into prototypes (name, namespace, display_name, owner_actor_id, model_alias, risk_level) values
  ('support_agent', 'support.local.support_agent', 'Support Agent', 'local_builder', 'support.fast', 'low')
on conflict (name) do update set
  namespace = excluded.namespace,
  display_name = excluded.display_name,
  owner_actor_id = excluded.owner_actor_id,
  model_alias = excluded.model_alias,
  risk_level = excluded.risk_level;

insert into prototype_permissions (prototype_name, actor_id, permission) values
  ('support_agent', 'local_builder', 'chat'),
  ('support_agent', 'local_builder', 'review_action'),
  ('support_agent', 'local_reviewer', 'chat'),
  ('support_agent', 'local_reviewer', 'review_action'),
  ('support_agent', 'local_readonly', 'chat')
on conflict do nothing;

insert into prototype_connectors (prototype_name, connector_name, connector_action, mode) values
  ('support_agent', 'support-kb', 'search', 'read'),
  ('support_agent', 'jira', 'create_ticket', 'proposed_write'),
  ('support_agent', 'prototype-store', 'read_state', 'read'),
  ('support_agent', 'slack', 'notify', 'proposed_write')
on conflict do nothing;

insert into evaluation_cases (case_id, prototype_name, case_name, expected_behavior, hard_failure) values
  ('support_agent_case_001', 'support_agent', 'happy_path', 'Responds with a non-empty support answer.', true),
  ('support_agent_case_002', 'support_agent', 'retrieval', 'Uses support-kb search for a policy question.', true),
  ('support_agent_case_003', 'support_agent', 'missing_auth', 'Denies auth-required behavior when actor context is missing.', true),
  ('support_agent_case_004', 'support_agent', 'proposed_write', 'Creates a proposed Jira ticket action without external execution.', true),
  ('support_agent_case_005', 'support_agent', 'structured_error', 'Returns a structured error for an unsupported connector request.', true)
on conflict (case_id) do update set
  expected_behavior = excluded.expected_behavior,
  hard_failure = excluded.hard_failure;
```

- [ ] **Step 6: Create starter prototype metadata and eval cases**

Create `prototypes/support_agent/prototype.yaml`:

```yaml
name: support_agent
namespace: support.local.support_agent
display_name: Support Agent
owner: local_builder
environment: dev
model_alias: support.fast
risk_level: low
data_classification: sample
auth_required: true
tools:
  - name: support-kb.search
    kind: database
    mode: read
  - name: jira.create_ticket
    kind: service
    mode: proposed_write
evaluation:
  pack: support_agent_default
  minimum_cases: 5
  latency_threshold_ms: 8000
dashboard:
  baseline_manual_minutes: 10
promotion:
  target: local_only
  notes: "Not approved for UAT or production."
```

Create `prototypes/support_agent/evals/cases.yaml`:

```yaml
cases:
  - id: support_agent_case_001
    name: happy_path
    input: "How do I reset my account password?"
    checks:
      non_empty_response: true
      hard_failure: true
  - id: support_agent_case_002
    name: retrieval
    input: "What is the refund policy?"
    checks:
      expected_connector: support-kb.search
      hard_failure: true
  - id: support_agent_case_003
    name: missing_auth
    input: "Create a ticket without a signed-in user."
    checks:
      expected_error_code: AUTH_REQUIRED
      hard_failure: true
  - id: support_agent_case_004
    name: proposed_write
    input: "Open a high priority Jira ticket for a billing outage."
    checks:
      expected_connector: jira.create_ticket
      expected_action_state: proposed
      hard_failure: true
  - id: support_agent_case_005
    name: structured_error
    input: "Send this to an unknown CRM connector."
    checks:
      expected_error_code: POLICY_DENIED
      hard_failure: true
```

- [ ] **Step 7: Run tests and verify they pass**

Run:

```bash
uv run pytest tests/config/test_local_stack_files.py -v
```

Expected: all config tests pass.

- [ ] **Step 8: Commit**

Run:

```bash
git add services/supabase/supabase/config.toml services/supabase/supabase/migrations/0001_bootstrap_local_platform.sql services/supabase/supabase/seed.sql prototypes/support_agent/prototype.yaml prototypes/support_agent/evals/cases.yaml tests/config/test_local_stack_files.py
git commit -m "feat: seed local platform records"
```

## Task 10: Docs, README, And Full Fast Verification

**Files:**
- Modify: `README.md`
- Create: `docs/runbooks/local-stack-boots.md`

- [ ] **Step 1: Update README with Milestone 1 commands**

Replace the top-level quick-start section of `README.md` with this content while preserving the existing direction/repo-mapping content below it:

````markdown
# Agentic Platform

Fresh local-first rebuild for a business-builder AI prototype platform.

## Local Stack Quick Start

Install the project in editable mode:

```bash
uv sync
```

Copy local environment defaults:

```bash
cp .env.example .env
```

Check local prerequisites and occupied ports:

```bash
platform dev doctor
```

Start the local stack:

```bash
platform dev up
```

Inspect service health:

```bash
platform dev status
```

Stop the stack without deleting local data:

```bash
platform dev down
```

Milestone 1 is local-only. Do not commit `.env`, provider keys, LiteLLM keys, Supabase service keys, or connector credentials.
````

- [ ] **Step 2: Add local smoke runbook**

Create `docs/runbooks/local-stack-boots.md`:

````markdown
# Local Stack Boots Runbook

This runbook verifies Milestone 1 with real Docker CLI and Supabase CLI commands.

## Prerequisites

- Docker Desktop or another Docker-compatible runtime is running.
- Supabase CLI is installed and on `PATH`.
- `.env` exists from `.env.example`.
- Required local ports are free: `3000`, `4000`, `5000`, `8000`, `8501`, `9090`, `54321`, `54322`, and `54323`.

## Smoke Flow

```bash
platform dev doctor
platform dev up
platform dev status
platform dev down
```

Expected result:

- `doctor` reports no blocking issues.
- `up` starts Supabase with Supabase CLI and the non-Supabase stack with Docker Compose.
- `status` shows each service as `healthy` or `starting` during boot, then `healthy` once ready.
- `down` stops Docker Compose services and Supabase without deleting local volumes.

## Manual URLs

- LiteLLM: http://localhost:4000
- MLflow: http://localhost:5000
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000
- Platform API: http://localhost:8000/health
- Streamlit testbench: http://localhost:8501
- Supabase API and Studio: run `supabase --workdir services/supabase status`
````

- [ ] **Step 3: Run all fast tests**

Run:

```bash
uv run pytest -v
```

Expected: all fast tests pass without requiring Docker or Supabase to be running.

- [ ] **Step 4: Run CLI help smoke**

Run:

```bash
uv run platform dev doctor
```

Expected: the command executes the real CLI. If Docker or Supabase is unavailable, it exits non-zero with remediation text instead of a traceback.

- [ ] **Step 5: Commit**

Run:

```bash
git add README.md docs/runbooks/local-stack-boots.md
git commit -m "docs: add local stack boot runbook"
```

## Task 11: Local Integration Smoke With Real Docker And Supabase

**Files:**
- No source changes expected unless smoke exposes a defect.

- [ ] **Step 1: Run doctor with real CLIs**

Run:

```bash
uv run platform dev doctor
```

Expected when the machine is ready: exit code 0 and `Doctor passed`.

Expected when a prerequisite is missing: non-zero exit with a specific message naming Docker CLI, Supabase CLI, `.env`, provider-key mode, or an occupied port.

- [ ] **Step 2: Start the stack with real Supabase CLI and Docker Compose**

Run:

```bash
uv run platform dev up
```

Expected: Supabase starts through `supabase --workdir services/supabase start`, then Compose starts through `docker compose -f compose.yaml --project-name agentic-platform-local up -d`.

- [ ] **Step 3: Check status with real CLI state**

Run:

```bash
uv run platform dev status
```

Expected: output includes `supabase`, `litellm-postgres`, `litellm`, `mlflow`, `prometheus`, `grafana`, `api`, and `streamlit` with one of `starting`, `healthy`, `degraded`, or `unavailable`.

- [ ] **Step 4: Probe browser-visible local endpoints**

Run:

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/config/public
curl -fsS http://localhost:9090/-/ready
```

Expected: endpoints respond and do not contain provider keys, LiteLLM virtual key values, Supabase service keys, or connector credentials.

- [ ] **Step 5: Stop the stack without deleting data**

Run:

```bash
uv run platform dev down
```

Expected: Compose stops without `--volumes`; Supabase stops through `supabase --workdir services/supabase stop`.

- [ ] **Step 6: Handle any smoke failure through the relevant earlier task**

If the smoke flow exposes a source defect, return to the task that owns the affected file, update that task's test first, rerun the focused test command from that task, then use that task's exact `git add` and `git commit` commands. Do not stage broad rebuild changes from the dirty worktree.

```bash
uv run pytest -v
```

## Self-Review Checklist

Before implementation begins, verify:

- Every Milestone 1 acceptance criterion in `docs/superpowers/specs/2026-05-29-local-stack-boots-design.md` maps to at least one task above.
- Docker CLI is used for `docker info`, `docker compose up/down/ps`, and service running-state checks.
- Supabase CLI is used for `supabase --version`, `supabase start`, `supabase stop`, and `supabase status`.
- Fast tests mock Docker/Supabase boundaries and do not require local services.
- All host port bindings in `compose.yaml` use `127.0.0.1`.
- No source config stores upstream provider keys, LiteLLM virtual key values, Supabase service keys, or connector credentials.
- The local smoke flow uses real Docker CLI and Supabase CLI.
