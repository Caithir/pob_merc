"""Item tools."""

from __future__ import annotations

from typing import Any

from pob_mcp.tools._base import BridgeToolBase


class ItemTools(BridgeToolBase):
    MCP_TOOLS = (
        "items_list",
        "items_add_from_text",
        "flask_set_active",
    )

    async def items_list(self) -> list[dict[str, Any]]:
        """List all items (equipped and unequipped) in the build."""
        return await self._call("get_items")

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
        return await self._call("add_item_text", params)

    async def flask_set_active(self, index: int, active: bool) -> dict[str, Any]:
        """Toggle a flask (1..5) active/inactive."""
        return await self._call(
            "set_flask_active", {"index": index, "active": active}
        )
