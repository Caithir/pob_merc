"""MCP server entrypoint."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from pob_mcp.bridge.gui_bridge import GuiBridge
from pob_mcp.bridge.lua_bridge import LuaBridge
from pob_mcp.config import load_settings
from pob_mcp.logging_setup import configure_logging
from pob_mcp.tools.compare import CompareTools
from pob_mcp.tools.config_stats import ConfigStatsTools
from pob_mcp.tools.gui import GuiTools
from pob_mcp.tools.import_build import ImportTools
from pob_mcp.tools.items import ItemTools
from pob_mcp.tools.lifecycle import LifecycleTools
from pob_mcp.tools.skills import SkillTools
from pob_mcp.tools.trade import TradeTools
from pob_mcp.tools.tree import TreeTools

log = logging.getLogger(__name__)


def build_app() -> FastMCP:
    configure_logging()
    settings = load_settings()
    bridge = LuaBridge(settings)
    gui_bridge = GuiBridge(settings.pob_exe_path)

    tool_groups = (
        LifecycleTools(bridge),
        TreeTools(bridge),
        ItemTools(bridge),
        ImportTools(bridge),
        SkillTools(bridge),
        ConfigStatsTools(bridge),
        CompareTools(bridge),
        GuiTools(gui_bridge),
        TradeTools(),
    )

    app = FastMCP("pob-mcp")
    for group in tool_groups:
        for name in group.MCP_TOOLS:
            app.tool()(getattr(group, name))
    return app


def main() -> None:
    configure_logging()
    app = build_app()
    app.run()


if __name__ == "__main__":
    main()
