"""MCP server entrypoint."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from pob_mcp.bridge.lua_bridge import LuaBridge
from pob_mcp.config import load_settings
from pob_mcp.tools.lifecycle import LifecycleTools

log = logging.getLogger(__name__)


def build_app() -> FastMCP:
    settings = load_settings()
    bridge = LuaBridge(settings)
    lifecycle = LifecycleTools(bridge)

    app = FastMCP("pob-mcp")
    app.tool()(lifecycle.pob_start)
    app.tool()(lifecycle.pob_stop)
    app.tool()(lifecycle.pob_ping)
    app.tool()(lifecycle.pob_new_build)
    app.tool()(lifecycle.pob_load_build)
    app.tool()(lifecycle.pob_save_build)
    app.tool()(lifecycle.pob_build_info)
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
