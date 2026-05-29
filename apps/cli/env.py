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
    if value is None:
        return SecretStatus.MISSING

    normalized = value.strip()
    if normalized == "":
        return SecretStatus.MISSING

    if normalized.lower() in SAMPLE_VALUES:
        return SecretStatus.SAMPLE

    if key.endswith(("_URL", "_URI")) and normalized.startswith("http"):
        if not normalized.startswith(LOCAL_PREFIXES):
            return SecretStatus.NON_LOCAL_LOOKING

    return SecretStatus.SET


def public_env_summary(values: dict[str, str]) -> dict[str, str]:
    return {key: classify_value(key, value).value for key, value in values.items()}
