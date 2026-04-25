"""Unit tests for the GUI bridge — mock pywinauto/pyautogui at module boundary."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pob_mcp.bridge.gui_bridge import GuiBridge, GuiBridgeError


def test_requires_window_before_screenshot(tmp_path: Path):
    bridge = GuiBridge()
    with pytest.raises(GuiBridgeError, match="no PoB window"):
        bridge.screenshot(tmp_path / "x.png")


def test_launch_requires_exe_path():
    bridge = GuiBridge()
    if sys.platform != "win32":
        with pytest.raises(GuiBridgeError, match="Windows-only"):
            bridge.launch()
    else:
        with pytest.raises(GuiBridgeError, match="exe path"):
            bridge.launch()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only path")
def test_connect_raises_when_no_window():
    fake_findwindows = MagicMock()

    class _NotFound(Exception):
        pass

    fake_findwindows.ElementNotFoundError = _NotFound
    fake_findwindows.find_window.side_effect = _NotFound("no")
    fake_app = MagicMock()
    bridge = GuiBridge()
    with (
        patch.object(GuiBridge, "_pywinauto", staticmethod(lambda: (fake_app, fake_findwindows))),
        pytest.raises(GuiBridgeError, match="no PoB window"),
    ):
        bridge.connect()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only path")
def test_click_uses_window_relative_coords(tmp_path: Path):
    bridge = GuiBridge()
    win = MagicMock()
    win.rectangle.return_value = MagicMock(left=100, top=200, right=900, bottom=800)
    bridge._window = win
    fake_pyautogui = MagicMock()
    with patch.object(GuiBridge, "_pyautogui", staticmethod(lambda: fake_pyautogui)):
        result = bridge.click(50, 60)
    assert result["clicked_at"] == [150, 260]
    fake_pyautogui.click.assert_called_once()
