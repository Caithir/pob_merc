"""Tree tools."""

from __future__ import annotations

import asyncio
from typing import Any

from pob_mcp.bridge.lua_bridge import LuaBridge


class TreeTools:
    def __init__(self, bridge: LuaBridge):
        self.bridge = bridge

    async def tree_get(self) -> dict[str, Any]:
        """Get the current passive tree: class, ascendancy, allocated nodes, jewels."""
        return await asyncio.to_thread(self.bridge.call, "get_tree")

    async def tree_set(
        self,
        nodes: list[int],
        class_id: int | None = None,
        ascend_class_id: int | None = None,
    ) -> dict[str, Any]:
        """Replace the allocated passive tree.

        Class IDs: 0=Scion 1=Marauder 2=Ranger 3=Witch 4=Duelist 5=Templar 6=Shadow.
        Disconnected nodes are silently dropped by PoB.
        """
        params: dict[str, Any] = {"nodes": nodes}
        if class_id is not None:
            params["classId"] = class_id
        if ascend_class_id is not None:
            params["ascendClassId"] = ascend_class_id
        return await asyncio.to_thread(self.bridge.call, "set_tree", params)

    async def tree_update_delta(
        self, allocate: list[int] | None = None, deallocate: list[int] | None = None
    ) -> dict[str, Any]:
        """Allocate/deallocate node IDs incrementally."""
        params: dict[str, Any] = {}
        if allocate:
            params["allocate"] = allocate
        if deallocate:
            params["deallocate"] = deallocate
        return await asyncio.to_thread(self.bridge.call, "update_tree_delta", params)

    async def tree_search_nodes(
        self,
        query: str,
        node_type: str | None = None,
        limit: int = 25,
        include_allocated: bool = True,
    ) -> dict[str, Any]:
        """Search the passive tree by node name or stat text.

        ``node_type`` may be ``normal``, ``notable``, or ``keystone``.
        Returns ``{"count": N, "nodes": [...]}``.
        """
        params: dict[str, Any] = {
            "keyword": query,
            "maxResults": limit,
            "includeAllocated": include_allocated,
        }
        if node_type:
            params["nodeType"] = node_type
        return await asyncio.to_thread(self.bridge.call, "search_nodes", params)
