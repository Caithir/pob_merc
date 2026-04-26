"""Shared fixtures + skip guard for integration tests.

All integration tests require ``POB_INTEGRATION=1`` and ``POB_FORK_PATH`` to be
set. Any test in this directory uses the ``bridge`` fixture (function-scoped so
each test gets a clean LuaJIT subprocess).
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from pob_mcp.bridge.lua_bridge import LuaBridge
from pob_mcp.config import Settings


@pytest.fixture(scope="session", autouse=True)
def _require_integration_env() -> None:
    if os.environ.get("POB_INTEGRATION") != "1" or not os.environ.get("POB_FORK_PATH"):
        pytest.skip(
            "set POB_INTEGRATION=1 and POB_FORK_PATH to run integration tests",
            allow_module_level=False,
        )


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    luajit = shutil.which(os.environ.get("POB_CMD", "luajit"))
    if not luajit:
        pytest.skip("luajit not on PATH")
    return Settings(
        pob_fork_path=Path(os.environ["POB_FORK_PATH"]),
        pob_cmd=luajit,
        pob_directory=tmp_path,
        pob_exe_path=None,
        timeout_ms=30000,
    )


@pytest.fixture
def bridge(settings: Settings) -> Iterator[LuaBridge]:
    b = LuaBridge(settings)
    b.start()
    try:
        yield b
    finally:
        b.stop()
