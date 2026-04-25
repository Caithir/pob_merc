"""MCP server entrypoint."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from pob_mcp.bridge.gui_bridge import GuiBridge
from pob_mcp.bridge.lua_bridge import LuaBridge
from pob_mcp.config import load_settings
from pob_mcp.tools.config_stats import ConfigStatsTools
from pob_mcp.tools.gui import GuiTools
from pob_mcp.tools.items import ItemTools
from pob_mcp.tools.lifecycle import LifecycleTools
from pob_mcp.tools.skills import SkillTools
from pob_mcp.tools.tree import TreeTools

log = logging.getLogger(__name__)


def build_app() -> FastMCP:
    settings = load_settings()
    bridge = LuaBridge(settings)
    gui_bridge = GuiBridge(settings.pob_exe_path)
    lifecycle = LifecycleTools(bridge)
    tree = TreeTools(bridge)
    items = ItemTools(bridge)
    skills = SkillTools(bridge)
    cfg = ConfigStatsTools(bridge)
    gui = GuiTools(gui_bridge)

    app = FastMCP("pob-mcp")
    for fn in (
        lifecycle.pob_start,
        lifecycle.pob_stop,
        lifecycle.pob_ping,
        lifecycle.pob_new_build,
        lifecycle.pob_load_build,
        lifecycle.pob_save_build,
        lifecycle.pob_build_info,
        tree.tree_get,
        tree.tree_set,
        tree.tree_update_delta,
        tree.tree_search_nodes,
        items.items_list,
        items.items_add_from_text,
        items.flask_set_active,
        skills.skills_list,
        skills.skills_set_main,
        skills.skills_create_group,
        skills.skills_add_gem,
        skills.skills_set_gem_level,
        skills.skills_set_gem_quality,
        skills.skills_remove_gem,
        skills.skills_remove_group,
        cfg.stats_get,
        cfg.stats_calc_with,
        cfg.set_character_level,
        cfg.config_get,
        cfg.config_set,
        gui.gui_launch,
        gui.gui_connect,
        gui.gui_close,
        gui.gui_screenshot,
        gui.gui_click,
        gui.gui_type,
        gui.gui_hotkey,
    ):
        app.tool()(fn)
    return app


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = build_app()
    app.run()


if __name__ == "__main__":
    main()
