"""Manual smoke test: start the bridge, ping, optionally load PoB, stop.

Run with:
    $env:POB_FORK_PATH = "C:\\path\\to\\PathOfBuilding\\src"
    python -m pob_mcp.smoke
"""

from __future__ import annotations

import json
import logging
import sys

from pob_mcp.bridge.lua_bridge import LuaBridge, LuaBridgeError, LuaRPCError
from pob_mcp.config import ConfigError, load_settings


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        settings = load_settings()
    except ConfigError as e:
        print(f"CONFIG ERROR: {e}", file=sys.stderr)
        return 2

    bridge = LuaBridge(settings)
    try:
        banner = bridge.start()
        print("ready:", json.dumps(banner))
        print("ping:", json.dumps(bridge.call("ping")))
        if "--load-pob" in sys.argv:
            print("pob.load:", json.dumps(bridge.call("pob.load")))
            print("ping (post-load):", json.dumps(bridge.call("ping")))
    except (LuaBridgeError, LuaRPCError) as e:
        print(f"BRIDGE ERROR: {e}", file=sys.stderr)
        return 1
    finally:
        bridge.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
