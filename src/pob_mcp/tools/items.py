"""Item tools."""

from __future__ import annotations

import asyncio
from typing import Any

from pob_mcp.bridge.lua_bridge import LuaBridge


class ItemTools:
    def __init__(self, bridge: LuaBridge):
        self.bridge = bridge

    async def items_list(self) -> list[dict[str, Any]]:
        """List all items (equipped and unequipped) in the build."""
        return await asyncio.to_thread(self.bridge.call, "get_items")

    async def items_add_from_text(
        self, text: str, slot_name: str | None = None, no_auto_equip: bool = False
    ) -> dict[str, Any]:
        """Add an item from PoE clipboard text. Optionally equip into a named slot.

        Slot names: ``Weapon 1``, ``Weapon 2``, ``Helmet``, ``Body Armour``,
        ``Gloves``, ``Boots``, ``Amulet``, ``Ring 1``, ``Ring 2``, ``Belt``,
        ``Flask 1``..``Flask 5``.
        """
        params: dict[str, Any] = {"text": text, "noAutoEquip": no_auto_equip}
        if slot_name:
            params["slotName"] = slot_name
        return await asyncio.to_thread(self.bridge.call, "add_item_text", params)

    async def flask_set_active(self, index: int, active: bool) -> dict[str, Any]:
        """Toggle a flask (1..5) active/inactive."""
        return await asyncio.to_thread(
            self.bridge.call, "set_flask_active", {"index": index, "active": active}
        )
