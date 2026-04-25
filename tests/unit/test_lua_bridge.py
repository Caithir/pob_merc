"""Unit tests for LuaBridge using a fake `python` subprocess as the RPC peer.

These don't require LuaJIT or PoB. We point the bridge at a tiny Python script
that implements the same JSON-over-stdio protocol as `lua/pob_rpc.lua`.
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pytest

from pob_mcp.bridge.lua_bridge import LuaBridge, LuaRPCError
from pob_mcp.config import Settings


@pytest.fixture
def fake_rpc_script(tmp_path: Path) -> Path:
    p = tmp_path / "fake_rpc.py"
    p.write_text(
        textwrap.dedent(
            """
            import json, sys
            sys.stdout.write(json.dumps({"event": "ready", "protocol": 1}) + "\\n")
            sys.stdout.flush()
            for line in sys.stdin:
                line = line.strip()
                if not line:
                    continue
                req = json.loads(line)
                rid = req.get("id")
                method = req.get("method")
                if method == "ping":
                    resp = {"id": rid, "result": {"pong": True}}
                elif method == "echo":
                    resp = {"id": rid, "result": req.get("params")}
                elif method == "boom":
                    resp = {"id": rid, "error": {"code": -32000, "message": "kaboom"}}
                else:
                    resp = {"id": rid, "error": {"code": -32601, "message": "no"}}
                sys.stdout.write(json.dumps(resp) + "\\n")
                sys.stdout.flush()
            """
        ).strip()
    )
    return p


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # pob_fork_path just needs to exist; it's used as cwd for the subprocess.
    return Settings(
        pob_fork_path=tmp_path,
        pob_cmd=sys.executable,
        pob_directory=None,
        pob_exe_path=None,
        timeout_ms=5000,
    )


@pytest.fixture
def bridge(settings: Settings, fake_rpc_script: Path) -> LuaBridge:
    b = LuaBridge(settings, script_path=fake_rpc_script)
    yield b
    b.stop()


def test_start_returns_ready_banner(bridge: LuaBridge):
    banner = bridge.start()
    assert banner == {"event": "ready", "protocol": 1}
    assert bridge.running


def test_ping_roundtrip(bridge: LuaBridge):
    bridge.start()
    assert bridge.call("ping") == {"pong": True}


def test_echo_params(bridge: LuaBridge):
    bridge.start()
    assert bridge.call("echo", {"hello": "world"}) == {"hello": "world"}


def test_rpc_error_raises(bridge: LuaBridge):
    bridge.start()
    with pytest.raises(LuaRPCError) as exc:
        bridge.call("boom")
    assert exc.value.code == -32000
    assert "kaboom" in exc.value.message


def test_unknown_method(bridge: LuaBridge):
    bridge.start()
    with pytest.raises(LuaRPCError) as exc:
        bridge.call("nope")
    assert exc.value.code == -32601


def test_stop_is_idempotent(bridge: LuaBridge):
    bridge.start()
    bridge.stop()
    bridge.stop()
    assert not bridge.running
