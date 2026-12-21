"""Process-level DPI awareness configuration.

On Windows the framework requests Per-Monitor V2 awareness before any
window is created (falling back through older APIs). On GTK/macOS the
native toolkits already provide scaling; wx reports the scale factor via
``FromDIP``/``GetDPIScaleFactor`` which the rest of the backend uses.
"""

from __future__ import annotations

import ctypes
import sys
from typing import List, Callable

_DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)

_configured = False
_dpi_listeners: List[Callable[[], None]] = []


def ensure_process_dpi_awareness() -> None:
    """Request Per-Monitor DPI V2 awareness (Windows only, idempotent)."""
    global _configured
    if _configured or sys.platform != "win32":
        _configured = True
        return
    try:
        user32 = ctypes.windll.user32
        if hasattr(user32, "SetProcessDpiAwarenessContext"):
            if user32.SetProcessDpiAwarenessContext(
                _DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            ):
                _configured = True
                return
    except Exception:
        pass
    try:
        shcore = ctypes.windll.shcore
        shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_DPI_AWARE
        _configured = True
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    _configured = True


def configure_wx_high_dpi() -> None:
    """wx-level high DPI options applied before the wx.App is created."""
    import wx

    try:
        wx.SystemOptions.SetOption("msw.font.quality", "cleartype")
    except Exception:
        pass


def add_dpi_listener(callback: Callable[[], None]) -> None:
    """Register a global callback invoked after any window's DPI changes."""
    if callback not in _dpi_listeners:
        _dpi_listeners.append(callback)


def remove_dpi_listener(callback: Callable[[], None]) -> None:
    if callback in _dpi_listeners:
        _dpi_listeners.remove(callback)


def notify_dpi_changed() -> None:
    for callback in list(_dpi_listeners):
        callback()


def window_scale(window) -> float:
    """Return the current content scale factor for a wx window."""
    try:
        return float(window.GetDPIScaleFactor())
    except AttributeError:
        return float(window.GetContentScaleFactor() or 1.0)


def scale_to_pixels(window, value: float) -> int:
    """Convert a DIP value to device pixels for the given window."""
    try:
        return int(round(window.FromDIP(int(value))))
    except Exception:
        return int(value)


def scale_from_pixels(window, value: float) -> int:
    """Convert device pixels to DIP for the given window."""
    try:
        return int(round(window.ToDIP(int(value))))
    except Exception:
        return int(value)
