"""GUI MCP tools."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from pob_mcp.bridge.gui_bridge import GuiBridge


class GuiTools:
    MCP_TOOLS = (
        "gui_launch",
        "gui_connect",
        "gui_close",
        "gui_screenshot",
        "gui_click",
        "gui_type",
        "gui_hotkey",
    )

    def __init__(self, bridge: GuiBridge):
        self.bridge = bridge

    async def gui_launch(
        self, exe_path: str | None = None, wait_seconds: float = 8.0
    ) -> dict[str, Any]:
        """Launch the PoB desktop app and bind to its window."""
        path = Path(exe_path) if exe_path else None
        return await asyncio.to_thread(self.bridge.launch, path, wait_seconds)

    async def gui_connect(self, title: str | None = None) -> dict[str, Any]:
        """Find and bind to an already-running PoB window."""
        return await asyncio.to_thread(self.bridge.connect, title)

    async def gui_close(self) -> dict[str, str]:
        """Close the PoB window and detach."""
        return await asyncio.to_thread(self.bridge.close)

    async def gui_screenshot(
        self, path: str, region: dict[str, int] | None = None
    ) -> dict[str, Any]:
        """Save a PNG screenshot of the PoB window (or sub-region)."""
        return await asyncio.to_thread(self.bridge.screenshot, path, region)

    async def gui_click(
        self,
        x: int,
        y: int,
        button: str = "left",
        clicks: int = 1,
        relative: bool = True,
    ) -> dict[str, Any]:
        """Click at (x, y); ``relative=True`` means window-relative coords."""
        return await asyncio.to_thread(
            self.bridge.click, x, y, button, clicks, relative
        )

    async def gui_type(self, text: str, interval_ms: int = 25) -> dict[str, Any]:
        """Type a string of text via keyboard."""
        return await asyncio.to_thread(self.bridge.type_text, text, interval_ms)

    async def gui_hotkey(self, keys: list[str]) -> dict[str, Any]:
        """Send a key combo, e.g. ['ctrl', 'c']."""
        return await asyncio.to_thread(self.bridge.send_hotkey, *keys)
