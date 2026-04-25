"""Lifecycle MCP tools: start/stop the bridge and basic build CRUD."""

from __future__ import annotations

import asyncio
from typing import Any

from pob_mcp.bridge.lua_bridge import LuaBridge


class LifecycleTools:
    """Holds the singleton LuaBridge instance for the server's lifetime."""

    def __init__(self, bridge: LuaBridge):
        self.bridge = bridge

    async def pob_start(self) -> dict[str, Any]:
        """Start the LuaJIT subprocess. Returns the ready banner."""
        return await asyncio.to_thread(self.bridge.start)

    async def pob_stop(self) -> dict[str, str]:
        """Stop the LuaJIT subprocess."""
        await asyncio.to_thread(self.bridge.stop)
        return {"status": "stopped"}

    async def pob_ping(self) -> dict[str, Any]:
        """Health check; does not require PoB to be loaded."""
        return await asyncio.to_thread(self.bridge.call, "ping")

    async def pob_new_build(
        self, class_name: str = "Scion", ascendancy: str = "None"
    ) -> dict[str, Any]:
        """Create a new in-memory build."""
        return await asyncio.to_thread(
            self.bridge.call,
            "build.new",
            {"class_name": class_name, "ascendancy": ascendancy},
        )

    async def pob_load_build(self, path: str) -> dict[str, Any]:
        """Load a build XML from disk."""
        return await asyncio.to_thread(self.bridge.call, "build.load", {"path": path})

    async def pob_save_build(self, path: str) -> dict[str, Any]:
        """Save the current in-memory build to a path."""
        return await asyncio.to_thread(self.bridge.call, "build.save", {"path": path})

    async def pob_build_info(self) -> dict[str, Any]:
        """Class/ascendancy/level of the currently loaded build."""
        return await asyncio.to_thread(self.bridge.call, "build.info")
