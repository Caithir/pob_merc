"""End-to-end integration tests against real LuaJIT + Path of Building source.

Skipped unless ``POB_INTEGRATION=1`` and ``POB_FORK_PATH`` are both set.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from pob_mcp.bridge.lua_bridge import LuaBridge, LuaRPCError
from pob_mcp.config import Settings

pytestmark = pytest.mark.skipif(
    os.environ.get("POB_INTEGRATION") != "1" or not os.environ.get("POB_FORK_PATH"),
    reason="set POB_INTEGRATION=1 and POB_FORK_PATH to run",
)


@pytest.fixture
def settings() -> Settings:
    luajit = shutil.which(os.environ.get("POB_CMD", "luajit"))
    if not luajit:
        pytest.skip("luajit not on PATH")
    return Settings(
        pob_fork_path=Path(os.environ["POB_FORK_PATH"]),
        pob_cmd=luajit,
        pob_directory=None,
        pob_exe_path=None,
        timeout_ms=30000,
    )


@pytest.fixture
def bridge(settings: Settings) -> LuaBridge:
    b = LuaBridge(settings)
    yield b
    b.stop()


def test_bridge_starts_and_pings(bridge: LuaBridge):
    banner = bridge.start()
    assert banner["event"] == "ready"
    pong = bridge.call("ping")
    assert pong["pong"] is True
    assert pong["pob_loaded"] is False


def test_pob_load_then_info(bridge: LuaBridge):
    bridge.start()
    bridge.call("pob.load")
    pong = bridge.call("ping")
    assert pong["pob_loaded"] is True
    info = bridge.call("build.info")
    # Upstream get_build_info returns different fields than our minimal stub.
    assert isinstance(info, dict)
    assert "level" in info


def test_unknown_method_returns_error(bridge: LuaBridge):
    bridge.start()
    with pytest.raises(LuaRPCError) as exc:
        bridge.call("does.not.exist")
    assert exc.value.code == -32601
