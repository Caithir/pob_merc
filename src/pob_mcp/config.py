"""Environment-driven configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    pob_fork_path: Path
    pob_cmd: str
    pob_directory: Path | None
    pob_exe_path: Path | None
    timeout_ms: int

    @property
    def timeout_s(self) -> float:
        return self.timeout_ms / 1000.0


def _required_path(var: str) -> Path:
    val = os.environ.get(var)
    if not val:
        raise ConfigError(f"Environment variable {var} is required")
    p = Path(val)
    if not p.exists():
        raise ConfigError(f"{var} points to a non-existent path: {p}")
    return p


def _optional_path(var: str) -> Path | None:
    val = os.environ.get(var)
    return Path(val) if val else None


def load_settings() -> Settings:
    return Settings(
        pob_fork_path=_required_path("POB_FORK_PATH"),
        pob_cmd=os.environ.get("POB_CMD", "luajit"),
        pob_directory=_optional_path("POB_DIRECTORY"),
        pob_exe_path=_optional_path("POB_EXE_PATH"),
        timeout_ms=int(os.environ.get("POB_TIMEOUT_MS", "10000")),
    )
