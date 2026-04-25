# pob-mcp

A Python MCP (Model Context Protocol) server that drives [Path of Building
Community](https://github.com/PathOfBuildingCommunity/PathOfBuilding) at two
layers:

1. **Headless Lua bridge** — a long-lived LuaJIT subprocess running PoB's
   `HeadlessWrapper.lua` plus our JSON-RPC dispatcher. Identical results to the
   PoB GUI for everything build/tree/items/skills/stats related.
2. **GUI automation** — pywinauto + pyautogui, for window control, screenshots
   and raw mouse/keyboard input. PoB's UI is a custom OpenGL canvas with no
   accessible widget tree, so GUI automation is coordinate-based only.

> **Status:** early scaffolding. Today only the Lua bridge handshake (`ping`)
> and basic build lifecycle (`new`, `load`, `save`, `info`) work.

## Requirements

- Python **3.13+**
- **LuaJIT** on `PATH` (or set `POB_CMD`)
- A clone of the [PathOfBuilding source](https://github.com/PathOfBuildingCommunity/PathOfBuilding)
- Path of Building installed (only needed for GUI tools)

## Install

```powershell
cd C:\projects\pob-mcp-python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Configuration

Set via environment variables:

| Var                | Default               | Purpose                                  |
| ------------------ | --------------------- | ---------------------------------------- |
| `POB_FORK_PATH`    | _required_            | Path to `PathOfBuilding/src`             |
| `POB_CMD`          | `luajit`              | LuaJIT executable                        |
| `POB_DIRECTORY`    | OS default Builds dir | Where build XMLs live                    |
| `POB_TIMEOUT_MS`   | `10000`               | RPC timeout in milliseconds              |
| `POB_EXE_PATH`     | _required for GUI_    | Path to `Path of Building.exe`           |

## Smoke test

```powershell
$env:POB_FORK_PATH = "C:\path\to\PathOfBuilding\src"
python -m pob_mcp.smoke
```

## Claude Desktop

See `claude_desktop_config.example.json`.

## Development

```powershell
pytest             # unit tests (no PoB required)
$env:POB_INTEGRATION = "1"; pytest tests/integration  # opt-in
ruff check .
```
