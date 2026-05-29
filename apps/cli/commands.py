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
