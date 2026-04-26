"""GUI headed smoke tests for Path of Building desktop application.

Requires POB_GUI=1 and POB_EXE_PATH to be set, and the PoB exe file to exist.
These tests exercise the GuiBridge lifecycle: launch, screenshot, and close.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from pob_mcp.bridge.gui_bridge import GuiBridge, GuiBridgeError

# Module-level skip guard: require POB_GUI=1 and valid POB_EXE_PATH
pytestmark = pytest.mark.skipif(
    os.environ.get("POB_GUI") != "1"
    or not os.environ.get("POB_EXE_PATH")
    or not Path(os.environ.get("POB_EXE_PATH", "")).exists(),
    reason="requires POB_GUI=1, POB_EXE_PATH set, and exe file to exist",
)


@pytest.fixture
def pob_exe_path() -> Path:
    """Fixture providing the PoB executable path from env."""
    path = Path(os.environ["POB_EXE_PATH"])
    if not path.exists():
        pytest.skip(f"PoB exe not found at {path}")
    return path


class TestGuiBridgeSmoke:
    """Smoke tests for GuiBridge headless operations."""

    def test_launch_screenshot_close(self, pob_exe_path: Path, tmp_path: Path) -> None:
        """Test the full GuiBridge lifecycle: launch, screenshot, close."""
        bridge = GuiBridge(exe_path=pob_exe_path)
        try:
            # Launch PoB and wait for window to appear
            result = bridge.launch()
            assert isinstance(result, dict)
            assert "handle" in result
            assert "title" in result
            assert "rect" in result

            # Wait for UI to settle
            time.sleep(3)

            # Take a screenshot
            screenshot_path = tmp_path / "pob_window.png"
            result = bridge.screenshot(screenshot_path)
            assert isinstance(result, dict)
            assert "saved_to" in result

            # Verify screenshot file exists and has reasonable size
            assert screenshot_path.exists(), "screenshot file not created"
            file_size = screenshot_path.stat().st_size
            assert file_size > 1024, f"screenshot too small: {file_size} bytes"

        finally:
            # Clean up
            bridge.close()

    def test_connect_existing_window(self, pob_exe_path: Path) -> None:
        """Test connecting to an already-running PoB window (if available)."""
        bridge = GuiBridge(exe_path=pob_exe_path)
        try:
            # Attempt to launch first
            bridge.launch()
            time.sleep(2)

            # Now try to connect to the same window via connect()
            result = bridge.connect()
            assert isinstance(result, dict)
            assert "handle" in result
            assert "title" in result

        except GuiBridgeError as e:
            if "no PoB window found" in str(e):
                pytest.skip("no PoB window available for connect test")
            raise

        finally:
            bridge.close()
