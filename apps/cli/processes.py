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
        try:
            completed = subprocess.run(
                args,
                cwd=cwd,
                timeout=timeout,
                text=True,
                capture_output=True,
                check=False,
            )
        except FileNotFoundError as exc:
            return CommandResult(tuple(args), 127, "", str(exc))
        except subprocess.TimeoutExpired as exc:
            return CommandResult(
                tuple(args),
                124,
                exc.stdout or "",
                f"Command timed out after {exc.timeout} seconds",
            )
        except OSError as exc:
            return CommandResult(tuple(args), 1, "", str(exc))

        return CommandResult(
            args=tuple(args),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
