"""GUI automation bridge for the Path of Building desktop app on Windows.

PoB renders its UI via SimpleGraphic (a custom OpenGL canvas), so the window
exposes no UIA-accessible widget tree. This bridge therefore handles only:

* process spawn / discovery / termination
* window focus
* full-window or region screenshots
* raw mouse/keyboard input via coordinates

For anything build-data related, use the Lua bridge instead — it is faster,
more accurate, and does not steal focus.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_DEFAULT_WINDOW_TITLES = (
    "Path of Building Community",
    "Path of Building",
)


class GuiBridgeError(RuntimeError):
    pass


def _require_windows() -> None:
    if sys.platform != "win32":
        raise GuiBridgeError("GUI automation is Windows-only (pywinauto required)")


class GuiBridge:
    """Stateful handle to a PoB window."""

    def __init__(self, exe_path: Path | None = None):
        self.exe_path = exe_path
        self._spawned: subprocess.Popen[bytes] | None = None
        self._window: Any = None  # pywinauto WindowSpecification, lazy-imported

    # ------------------------------------------------------------------ deps
    @staticmethod
    def _pywinauto():
        _require_windows()
        try:
            from pywinauto import Application, findwindows  # noqa: F401
        except ImportError as e:
            raise GuiBridgeError("pywinauto not installed") from e
        return Application, findwindows

    @staticmethod
    def _pyautogui():
        try:
            import pyautogui
        except ImportError as e:
            raise GuiBridgeError("pyautogui not installed") from e
        pyautogui.FAILSAFE = False
        return pyautogui

    # ------------------------------------------------------------------ lifecycle
    def launch(self, exe_path: Path | None = None, wait_seconds: float = 8.0) -> dict[str, Any]:
        """Start PoB.exe and wait for its window to appear."""
        _require_windows()
        path = exe_path or self.exe_path
        if not path:
            raise GuiBridgeError("PoB exe path not provided (set POB_EXE_PATH)")
        if not Path(path).exists():
            raise GuiBridgeError(f"PoB exe not found: {path}")
        log.info("launching %s", path)
        self._spawned = subprocess.Popen(
            [str(path)],
            cwd=str(Path(path).parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + wait_seconds
        last_err: Exception | None = None
        while time.monotonic() < deadline:
            try:
                return self.connect()
            except GuiBridgeError as e:
                last_err = e
                time.sleep(0.4)
        raise GuiBridgeError(f"window did not appear within {wait_seconds}s: {last_err}")

    def connect(self, title: str | None = None) -> dict[str, Any]:
        """Find an existing PoB window and bind to it."""
        Application, findwindows = self._pywinauto()
        candidates = (title,) if title else _DEFAULT_WINDOW_TITLES
        handle = None
        for t in candidates:
            try:
                handle = findwindows.find_window(title=t, top_level_only=True)
                break
            except findwindows.ElementNotFoundError:
                continue
        if handle is None:
            raise GuiBridgeError(
                f"no PoB window found (tried titles: {candidates})"
            )
        app = Application().connect(handle=handle)
        self._window = app.window(handle=handle)
        rect = self._window.rectangle()
        rect_d = {
            "left": rect.left,
            "top": rect.top,
            "right": rect.right,
            "bottom": rect.bottom,
        }
        return {
            "handle": int(handle),
            "title": self._window.window_text(),
            "rect": rect_d,
        }

    def close(self) -> dict[str, str]:
        if self._window is not None:
            try:
                self._window.close()
            except Exception as e:  # pywinauto raises a wide range
                log.warning("close failed cleanly: %s", e)
            self._window = None
        if self._spawned is not None:
            try:
                self._spawned.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._spawned.kill()
                self._spawned.wait(timeout=5)
            self._spawned = None
        return {"status": "closed"}

    # ------------------------------------------------------------------ helpers
    def _ensure_window(self):
        if self._window is None:
            raise GuiBridgeError("no PoB window connected; call launch() or connect()")
        return self._window

    def _focus(self) -> None:
        win = self._ensure_window()
        try:
            win.set_focus()
        except Exception as e:
            log.debug("set_focus failed (continuing): %s", e)

    # ------------------------------------------------------------------ tools
    def screenshot(self, path: str | Path, region: dict[str, int] | None = None) -> dict[str, Any]:
        """Save a PNG of the PoB window (or sub-region) to ``path``.

        ``region`` keys: ``left``, ``top``, ``width``, ``height`` (window-relative).
        """
        win = self._ensure_window()
        rect = win.rectangle()
        pyautogui = self._pyautogui()
        if region:
            box = (
                rect.left + int(region["left"]),
                rect.top + int(region["top"]),
                int(region["width"]),
                int(region["height"]),
            )
        else:
            box = (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
        img = pyautogui.screenshot(region=box)
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        return {"saved_to": str(out), "region": list(box)}

    def click(
        self,
        x: int,
        y: int,
        button: str = "left",
        clicks: int = 1,
        relative: bool = True,
    ) -> dict[str, Any]:
        """Click at ``(x, y)`` (window-relative by default)."""
        self._focus()
        win = self._ensure_window()
        pyautogui = self._pyautogui()
        if relative:
            rect = win.rectangle()
            ax, ay = rect.left + int(x), rect.top + int(y)
        else:
            ax, ay = int(x), int(y)
        pyautogui.click(x=ax, y=ay, button=button, clicks=clicks)
        return {"clicked_at": [ax, ay], "button": button, "clicks": clicks}

    def type_text(self, text: str, interval_ms: int = 25) -> dict[str, Any]:
        """Type a string of text via keyboard."""
        self._focus()
        pyautogui = self._pyautogui()
        pyautogui.typewrite(text, interval=interval_ms / 1000.0)
        return {"typed": len(text)}

    def send_hotkey(self, *keys: str) -> dict[str, Any]:
        """Send a hotkey combo, e.g. ('ctrl', 'c')."""
        if not keys:
            raise GuiBridgeError("at least one key required")
        self._focus()
        pyautogui = self._pyautogui()
        pyautogui.hotkey(*keys)
        return {"hotkey": list(keys)}
