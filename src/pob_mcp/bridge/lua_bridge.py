"""LuaJIT subprocess bridge.

Spawns luajit running ``lua/pob_rpc.lua`` and exchanges newline-delimited
JSON-RPC messages over stdin/stdout. Synchronous and thread-safe; MCP tools
should wrap calls in ``asyncio.to_thread``.
"""

from __future__ import annotations

import contextlib
import json
import logging
import subprocess
import threading
import time
from itertools import count
from pathlib import Path
from typing import Any

from pob_mcp.config import Settings

log = logging.getLogger(__name__)

_LUA_SCRIPT = Path(__file__).resolve().parents[2].parent / "lua" / "pob_rpc.lua"


class LuaBridgeError(RuntimeError):
    pass


class LuaRPCError(LuaBridgeError):
    def __init__(self, code: int, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message


class LuaBridge:
    """Long-lived LuaJIT subprocess speaking JSON-RPC."""

    def __init__(self, settings: Settings, script_path: Path | None = None):
        self._settings = settings
        self._script = script_path or _LUA_SCRIPT
        self._proc: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()
        self._ids = count(1)

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> dict[str, Any]:
        if self._proc and self._proc.poll() is None:
            raise LuaBridgeError("bridge already running")
        if not self._script.exists():
            raise LuaBridgeError(f"Lua RPC script not found: {self._script}")

        cwd = str(self._settings.pob_fork_path)
        cmd = [self._settings.pob_cmd, str(self._script), cwd]
        log.info("starting lua bridge: %s (cwd=%s)", cmd, cwd)
        try:
            self._proc = subprocess.Popen(
                cmd,
                cwd=cwd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
        except FileNotFoundError as e:
            raise LuaBridgeError(
                f"Could not exec {self._settings.pob_cmd!r}; install LuaJIT or set POB_CMD"
            ) from e

        banner = self._readline()
        try:
            payload = json.loads(banner)
        except json.JSONDecodeError as e:
            self._dump_stderr_and_die(f"invalid banner: {banner!r}: {e}")
        if payload.get("event") != "ready":
            self._dump_stderr_and_die(f"unexpected banner: {payload!r}")
        return payload

    def stop(self, timeout: float = 2.0) -> None:
        proc = self._proc
        self._proc = None
        if not proc:
            return
        try:
            if proc.poll() is None:
                with contextlib.suppress(OSError):
                    proc.stdin.close()  # type: ignore[union-attr]
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=timeout)
        finally:
            for stream in (proc.stdout, proc.stderr):
                if stream:
                    with contextlib.suppress(OSError):
                        stream.close()

    @property
    def running(self) -> bool:
        return bool(self._proc and self._proc.poll() is None)

    # ------------------------------------------------------------------ rpc
    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        if not self.running:
            raise LuaBridgeError("bridge not running; call start() first")
        request = {"id": next(self._ids), "method": method, "params": params or {}}
        line = (json.dumps(request) + "\n").encode("utf-8")
        with self._lock:
            assert self._proc and self._proc.stdin and self._proc.stdout
            try:
                start_time = time.monotonic()
                self._proc.stdin.write(line)
                self._proc.stdin.flush()
            except OSError as e:
                self._dump_stderr_and_die(f"failed writing to bridge: {e}")
            raw = self._readline()
            duration_ms = (time.monotonic() - start_time) * 1000
        try:
            response = json.loads(raw)
        except json.JSONDecodeError as e:
            log.debug(
                "rpc.call",
                extra={
                    "method": method,
                    "param_keys": list((params or {}).keys()),
                    "duration_ms": duration_ms,
                    "ok": False,
                    "error": f"invalid JSON response: {e}",
                },
            )
            raise LuaBridgeError(f"invalid JSON response: {raw!r}: {e}") from e
        if "error" in response:
            err = response["error"]
            log.debug(
                "rpc.call",
                extra={
                    "method": method,
                    "param_keys": list((params or {}).keys()),
                    "duration_ms": duration_ms,
                    "ok": False,
                    "error_code": err.get("code", -1),
                    "error_message": err.get("message", "unknown"),
                },
            )
            raise LuaRPCError(err.get("code", -1), err.get("message", "unknown"))
        log.debug(
            "rpc.call",
            extra={
                "method": method,
                "param_keys": list((params or {}).keys()),
                "duration_ms": duration_ms,
                "ok": True,
            },
        )
        return response.get("result")

    # ------------------------------------------------------------------ internals
    def _readline(self) -> str:
        assert self._proc and self._proc.stdout
        raw = self._proc.stdout.readline()
        if not raw:
            self._dump_stderr_and_die("bridge closed stdout unexpectedly")
        return raw.decode("utf-8", errors="replace").rstrip("\r\n")

    def _dump_stderr_and_die(self, msg: str) -> None:
        proc = self._proc
        stderr_text = ""
        if proc and proc.stderr:
            # Read first, then close — closing before read would race with the
            # Lua side still writing diagnostics and lose the very output we
            # want to surface in the exception.
            with contextlib.suppress(OSError, ValueError):
                stderr_text = (proc.stderr.read() or b"").decode("utf-8", errors="replace")
            with contextlib.suppress(OSError):
                proc.stderr.close()
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=2.0)
        self._proc = None
        raise LuaBridgeError(f"{msg}\nstderr:\n{stderr_text}" if stderr_text else msg)


def resolve_script_path() -> Path:
    """Public helper for tests."""
    return _LUA_SCRIPT
