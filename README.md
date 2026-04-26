# pob-mcp

**A Python MCP (Model Context Protocol) server for [Path of Building Community](https://github.com/PathOfBuildingCommunity/PathOfBuilding).**

Drives PoB via two layers:
1. **Lua bridge** — long-lived LuaJIT subprocess + JSON-RPC. Headless, identical results to GUI for builds/tree/items/skills/stats.
2. **GUI automation** — pywinauto + pyautogui for window control, screenshots, and input.

## Status

**Alpha.** Full Lua bridge support: builds, passive tree, items, skills, stats, config. GUI tools for Windows only (click, screenshot, hotkeys). No trade/compare/import yet.

## Requirements

- **Python 3.13+**
- **LuaJIT 2.1** (on PATH, or set `POB_CMD`)
- **Path of Building source** — a clone from [PathOfBuildingCommunity/PathOfBuilding](https://github.com/PathOfBuildingCommunity/PathOfBuilding)
- **Path of Building desktop** (Windows, optional—only for GUI tools)

## Installation

### Setup

```powershell
# Clone and enter the project
git clone https://github.com/ianderse/pob-mcp.git
cd pob-mcp-python

# Create and activate venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install in development mode (includes test dependencies)
pip install -e ".[dev]"
```

### LuaJIT

**Windows (recommended):**
```powershell
winget install DEVCOM.LuaJIT
```

**macOS / Linux:**
Install via Homebrew or package manager (`brew install luajit`, `apt-get install luajit`, etc.). The bridge requires LuaJIT 2.1 (not Lua 5.1).

Verify:
```powershell
luajit -v
# LuaJIT 2.1.x ...
```

## Configuration

Set via environment variables. `POB_FORK_PATH` is required for all operations:

| Variable          | Default              | Purpose |
| --- | --- | --- |
| `POB_FORK_PATH`   | _(required)_         | Absolute path to `PathOfBuilding/src` directory |
| `POB_CMD`         | `luajit`             | LuaJIT executable path or name |
| `POB_DIRECTORY`   | OS default Builds    | Where build XMLs are saved/loaded |
| `POB_TIMEOUT_MS`  | `10000`              | RPC timeout (milliseconds) |
| `POB_EXE_PATH`    | _(optional)_         | Path to `Path of Building.exe` (Windows, required for GUI tools) |
| `POB_LOG_LEVEL`   | `INFO`               | Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL) |
| `POB_LOG_FORMAT`  | `json`               | Log format (json for structured JSON, text for plain text) |

### Example (PowerShell)

```powershell
$env:POB_FORK_PATH = "C:\path\to\PathOfBuilding\src"
$env:POB_EXE_PATH = "C:\Program Files (x86)\Path of Building Community\Path of Building.exe"
$env:POB_DIRECTORY = "$env:USERPROFILE\Documents\Path of Building\Builds"
```

## Claude Desktop Integration

### Windows / macOS

1. **Get the path to the pob-mcp script:**
   ```powershell
   # In your venv, find the script location
   .\.venv\Scripts\pob-mcp.exe  # Windows
   # or
   ./venv/bin/pob-mcp           # macOS
   ```

2. **Edit your Claude Desktop config:**
   - **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
   - **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`

3. **Add the server block** (from `claude_desktop_config.example.json`):
   ```json
   {
     "mcpServers": {
       "pob": {
         "command": "C:\\projects\\pob-mcp-python\\.venv\\Scripts\\pob-mcp.exe",
         "env": {
           "POB_FORK_PATH": "C:\\path\\to\\PathOfBuilding\\src",
           "POB_EXE_PATH": "C:\\Program Files (x86)\\Path of Building Community\\Path of Building.exe",
           "POB_DIRECTORY": "C:\\Users\\YOU\\Documents\\Path of Building\\Builds",
           "POB_TIMEOUT_MS": "10000"
         }
       }
     }
   }
   ```

4. **Restart Claude Desktop.** The pob-mcp tools will appear in your tool palette.

## Tools

Run `pob_start()` first to initialize the LuaJIT bridge. All Lua-based tools require an active bridge.

### Lifecycle (7 tools)
- `pob_start` — Initialize the LuaJIT subprocess; returns ready banner.
- `pob_stop` — Shut down the subprocess cleanly.
- `pob_ping` — Health check; confirms bridge is responsive (does not require a loaded build).
- `pob_new_build` — Create a new in-memory build (class, ascendancy).
- `pob_load_build` — Load a build from an XML file path.
- `pob_save_build` — Save the current build to an XML file path.
- `pob_build_info` — Fetch class, ascendancy, and character level of loaded build.

### Passive Tree (4 tools)
- `tree_get` — Fetch current tree state: allocated nodes, jewels, class, ascendancy.
- `tree_set` — Replace allocated nodes and optionally change class/ascendancy.
- `tree_update_delta` — Incrementally allocate/deallocate nodes (diff-based).
- `tree_search_nodes` — Search tree by name or stat; filter by node type (normal/notable/keystone).

### Items (3 tools)
- `items_list` — List equipped and unequipped items.
- `items_add_from_text` — Parse PoE clipboard text and add/equip an item.
- `flask_set_active` — Toggle a flask (1–5) active/inactive.

### Skills & Gems (8 tools)
- `skills_list` — List socket groups with gem names, levels, quality.
- `skills_set_main` — Choose main skill group for DPS calculations.
- `skills_create_group` — Create an empty socket group.
- `skills_add_gem` — Add a gem to a group (name, level, quality, quality type).
- `skills_set_gem_level` — Update a gem's level.
- `skills_set_gem_quality` — Update gem quality (value and type: Default / Anomalous / Divergent / Phantasmal).
- `skills_remove_gem` — Remove a gem from a group.
- `skills_remove_group` — Remove an entire socket group.

### Stats & Configuration (5 tools)
- `stats_get` — Fetch calculated stats (DPS, life, resistances, etc.); optionally filter by field.
- `stats_calc_with` — Run a calc scenario (e.g., specific skill override, enemy type).
- `set_character_level` — Set level 1–100 and recalculate.
- `config_get` — Fetch current config: bandit, pantheon, enemy type, buffs.
- `config_set` — Update config settings (e.g., `usePowerCharges=true`, `enemyIsBoss=true`).

### GUI (7 tools, Windows only)
- `gui_launch` — Launch PoB desktop app and bind to window.
- `gui_connect` — Find and bind to an already-running PoB window.
- `gui_close` — Close and detach from window.
- `gui_screenshot` — Save PNG screenshot of window (or sub-region).
- `gui_click` — Click at absolute or window-relative coordinates.
- `gui_type` — Type text via keyboard.
- `gui_hotkey` — Send key combo (e.g., `['ctrl', 'c']`).

**Note:** GUI tools require `POB_EXE_PATH` to be set and PoB to be running. Coordinate-based; no widget tree.

## Development

### Running Tests

```powershell
# Unit tests (no PoB required)
pytest

# Integration tests (requires POB_FORK_PATH and PoB source clone)
$env:POB_INTEGRATION = "1"
pytest tests/integration

# Specific test file
pytest tests/test_bridge.py -v
```

### Linting

```powershell
# Check code style (ruff)
ruff check .

# Auto-fix style issues
ruff check . --fix
```

### Adding a New Tool

1. Create a method in the appropriate tool class in `src/pob_mcp/tools/` (or create a new one).
2. Add the method name to `MCP_TOOLS` tuple.
3. Implement the method as an async function that calls `self._call()` with the RPC method name and params.

Example:
```python
class MyTools(BridgeToolBase):
    MCP_TOOLS = ("my_method",)
    
    async def my_method(self, param1: str) -> dict[str, Any]:
        """Docstring becomes the MCP tool description."""
        return await self._call("my.rpc.method", {"param": param1})
```

The base class (`BridgeToolBase`) handles bridge lifecycle and JSON-RPC marshaling.

## Architecture

```
Claude (or MCP client)
    ↓ JSON-RPC (stdio)
FastMCP (server.py)
    ↓
Tool Wrappers (tools/*.py: LifecycleTools, TreeTools, etc.)
    ↓ async / threading
LuaBridge (bridge/lua_bridge.py: subprocess + JSON-RPC)
    ↓ stdin/stdout
LuaJIT Process
    ├─ pob_rpc.lua (RPC dispatcher)
    └─ HeadlessWrapper.lua → PoB API/Handlers
```

- **FastMCP** — Hosts tool definitions and routes calls asynchronously.
- **Tool Wrappers** — Organize tools by domain (lifecycle, tree, etc.); call the bridge.
- **LuaBridge** — Manages a long-lived LuaJIT subprocess; sends/receives JSON-RPC over stdin/stdout.
- **pob_rpc.lua** — JSON-RPC dispatcher; routes calls to PoB's Lua API.
- **PoB Lua API** — `HeadlessWrapper.lua`, tree handlers, item/skill API, stat calculation.

See [bridge/lua_bridge.py](src/pob_mcp/bridge/lua_bridge.py) for bridge implementation and [lua/pob_rpc.lua](lua/pob_rpc.lua) for RPC dispatcher.

## Troubleshooting

### `luajit: command not found`
LuaJIT is not on your PATH. Either:
- Install it (see [Installation](#installation)).
- Set `POB_CMD` to the full path: `$env:POB_CMD = "C:\path\to\luajit.exe"`

### `could not load HeadlessWrapper`
`POB_FORK_PATH` must point to the `src/` directory inside the PathOfBuilding clone, not the root.
```powershell
# Correct:
$env:POB_FORK_PATH = "C:\PathOfBuilding\src"

# Wrong:
$env:POB_FORK_PATH = "C:\PathOfBuilding"
```

### `upstream API not available` (from `pob_ping`)
The PoB fork may not have the RPC handlers. Ensure you're using [ianderse/PathOfBuilding with the `api-stdio` branch](https://github.com/ianderse/PathOfBuilding/tree/api-stdio), or manually copy `src/API/Handlers.lua` into your clone.

### GUI tools fail to connect
- Ensure `POB_EXE_PATH` is set correctly.
- Launch PoB manually or use `gui_launch()`.
- Verify the window title matches (e.g., "Path of Building Community").

### Bridge hangs or times out
Increase `POB_TIMEOUT_MS` (default 10 seconds):
```powershell
$env:POB_TIMEOUT_MS = "30000"  # 30 seconds
```

## Contributing

Contributions welcome! Please:
1. Fork and branch from `main`.
2. Add or update tests in `tests/`.
3. Run `pytest` and `ruff check .` before pushing.
4. Keep the tool reference in the README in sync with `MCP_TOOLS` tuples.

See [Development](#development) for setup and testing details.

## License

MIT
