"""Shared pytest fixtures.

GUI tests require a display; they are marked ``gui`` and skip automatically
when wxPython or a display is unavailable. Run the GUI subset under Xvfb::

    xvfb-run -a pytest -m gui
"""

from __future__ import annotations

import os
import pytest

import wx as _wx


def _display_available() -> bool:
    if _wx.Platform == "__WXMSW__":
        return True
    if os.environ.get("DISPLAY"):
        return True
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return False


def _wx_importable() -> bool:
    try:
        import wx  # noqa: F401
        return True
    except ImportError:
        return False


GUI_OK = _wx_importable() and _display_available()

requires_gui = pytest.mark.skipif(
    not GUI_OK, reason="wxPython and a display (e.g. Xvfb) are required"
)


@pytest.fixture
def root():
    if not GUI_OK:
        pytest.skip("no display available")
    from framework.tkinter.core import Tk
    window = Tk()
    window.geometry("500x350")
    try:
        yield window
    finally:
        try:
            window.destroy()
        except Exception:
            pass


@pytest.fixture
def process_events():
    def flush(window, rounds: int = 3):
        for _ in range(rounds):
            window.update()
    return flush
