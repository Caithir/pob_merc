"""Shared base for tool classes that wrap the LuaBridge."""

from __future__ import annotations

import asyncio
from typing import Any

from pob_mcp.bridge.lua_bridge import LuaBridge


class BridgeToolBase:
    """Base for any tool group that talks to the LuaBridge.

    Subclasses gain :meth:`_call`, an awaitable wrapper that off-loads the
    blocking ``bridge.call`` onto a worker thread.
    """

    MCP_TOOLS: tuple[str, ...] = ()

    def __init__(self, bridge: LuaBridge):
        self.bridge = bridge

    async def _call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        return await asyncio.to_thread(self.bridge.call, method, params)
