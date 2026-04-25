"""Config + stats tools."""

from __future__ import annotations

import asyncio
from typing import Any

from pob_mcp.bridge.lua_bridge import LuaBridge


class ConfigStatsTools:
    def __init__(self, bridge: LuaBridge):
        self.bridge = bridge

    # --- stats ---
    async def stats_get(self, fields: list[str] | None = None) -> dict[str, Any]:
        """Calculated stats from the build's main output. Optionally filter by field."""
        params = {"fields": fields} if fields else None
        return await asyncio.to_thread(self.bridge.call, "get_stats", params)

    async def stats_calc_with(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run a calc_with scenario (e.g. specific skill, item, or override)."""
        return await asyncio.to_thread(self.bridge.call, "calc_with", params)

    async def set_character_level(self, level: int) -> dict[str, Any]:
        """Set the character level (1-100) and recalculate stats."""
        return await asyncio.to_thread(self.bridge.call, "set_level", {"level": level})

    # --- config ---
    async def config_get(self) -> dict[str, Any]:
        """Read bandit/pantheon/enemy/buff configuration."""
        return await asyncio.to_thread(self.bridge.call, "get_config")

    async def config_set(self, settings: dict[str, Any]) -> dict[str, Any]:
        """Write a batch of config keys (e.g. usePowerCharges=true, enemyIsBoss=true)."""
        return await asyncio.to_thread(self.bridge.call, "set_config", settings)
