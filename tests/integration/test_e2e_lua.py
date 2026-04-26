"""End-to-end integration tests against real LuaJIT + Path of Building source."""

from __future__ import annotations

import pytest

from pob_mcp.bridge.lua_bridge import LuaBridge, LuaRPCError


def test_bridge_starts_and_pings(bridge: LuaBridge):
    pong = bridge.call("ping")
    assert pong["pong"] is True
    assert pong["pob_loaded"] is False
    assert pong["upstream_loaded"] is False


def test_pob_load_then_info(bridge: LuaBridge):
    bridge.call("pob.load")
    pong = bridge.call("ping")
    assert pong["pob_loaded"] is True
    assert pong["upstream_loaded"] is True
    info = bridge.call("build.info")
    # Upstream get_build_info returns different fields than our minimal stub.
    assert isinstance(info, dict)
    assert "level" in info


def test_unknown_method_returns_error(bridge: LuaBridge):
    with pytest.raises(LuaRPCError) as exc:
        bridge.call("does.not.exist")
    assert exc.value.code == -32601
