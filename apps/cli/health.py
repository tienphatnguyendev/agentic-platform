from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import json
import re

import httpx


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
