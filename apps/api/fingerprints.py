from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path

from platform_sdk.errors import PlatformError


@dataclass(frozen=True)
class PrototypeFingerprint:
    fingerprint: str
    source_snapshot: dict[str, object]


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        digest.update(path.read_bytes())
    except FileNotFoundError as exc:
        raise PlatformError(
            error_code="CONFIGURATION_ERROR",
            message=f"prototype source file is required: {path.as_posix()}",
            component="fingerprints",
            retryable=False,
            details={"path": path.as_posix()},
        ) from exc
    return digest.hexdigest()


def fingerprint_prototype(prototype_root: Path) -> PrototypeFingerprint:
    relative_paths = [
        Path("prototype.yaml"),
        Path("prototype.py"),
        Path("evals/cases.yaml"),
    ]
    files: list[dict[str, str]] = []
    overall = hashlib.sha256()
    for relative_path in relative_paths:
        absolute = prototype_root / relative_path
        file_digest = _digest_file(absolute)
        path_text = relative_path.as_posix()
        files.append({"path": path_text, "sha256": file_digest})
        overall.update(path_text.encode("utf-8"))
        overall.update(file_digest.encode("utf-8"))
    return PrototypeFingerprint(
        fingerprint=overall.hexdigest(),
        source_snapshot={"schema_version": "1", "files": files},
    )
