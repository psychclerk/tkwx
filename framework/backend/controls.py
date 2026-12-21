"""Shared wx control construction helpers used by the widget layer."""

from __future__ import annotations

from typing import Optional

import wx

from framework.common import CompatibilityWarning, TclError

import warnings

CURSOR_MAP = {
    "arrow": wx.CURSOR_ARROW,
    "watch": wx.CURSOR_WAIT,
    "wait": wx.CURSOR_WAIT,
    "clock": wx.CURSOR_WATCH,
    "hand1": wx.CURSOR_HAND,
    "hand2": wx.CURSOR_HAND,
    "xterm": wx.CURSOR_IBEAM,
    "ibeam": wx.CURSOR_IBEAM,
    "crosshair": wx.CURSOR_CROSS,
    "cross": wx.CURSOR_CROSS,
    "plus": wx.CURSOR_CROSS,
    "fleur": wx.CURSOR_SIZING,
    "sizing": wx.CURSOR_SIZING,
    "sb_v_double_arrow": wx.CURSOR_SIZENS,
    "sb_h_double_arrow": wx.CURSOR_SIZEWE,
    "question_arrow": wx.CURSOR_QUESTION_ARROW,
    "no": wx.CURSOR_NO_ENTRY,
    "center_ptr": wx.CURSOR_ARROW,
}


def apply_cursor(window: wx.Window, cursor) -> None:
    """Set a Tk cursor name on a wx window; unknown names warn and fall back."""
    if cursor in (None, "", "arrow"):
        window.SetCursor(wx.Cursor(wx.CURSOR_ARROW))
        return
    name = str(cursor)
    if name in CURSOR_MAP:
        window.SetCursor(wx.Cursor(CURSOR_MAP[name]))
    else:
        warnings.warn(
            f"cursor {cursor!r} is not supported; using the default arrow cursor",
            CompatibilityWarning, stacklevel=3,
        )
        window.SetCursor(wx.Cursor(wx.CURSOR_ARROW))


def apply_state(window: wx.Window, state: str) -> None:
    """Enable/disable a wx control from a Tk state string."""
    state = str(state).lower()
    if state not in ("normal", "disabled", "active", "readonly"):
        raise TclError(f"bad state {state!r}")
    window.Enable(state != "disabled")


def from_dip(window: wx.Window, value) -> int:
    try:
        return int(window.FromDIP(int(value)))
    except (AttributeError, TypeError, ValueError):
        return int(value)


def create_control(kind: str, parent: wx.Window, **options) -> wx.Window:
    """Generic wx control factory used when widget classes need plain creation."""
    factories = {
        "panel": lambda: wx.Panel(parent),
        "statictext": lambda: wx.StaticText(parent, label=options.get("text", "")),
        "button": lambda: wx.Button(parent, label=options.get("text", "")),
        "textctrl": lambda: wx.TextCtrl(parent,
                                        style=wx.TE_MULTILINE if options.get("multiline") else 0),
        "checkbox": lambda: wx.CheckBox(parent, label=options.get("text", "")),
        "listbox": lambda: wx.ListBox(parent, choices=[]),
        "combobox": lambda: wx.ComboBox(parent),
        "choice": lambda: wx.Choice(parent, choices=[]),
        "slider": lambda: wx.Slider(parent, value=0, minValue=0, maxValue=100,
                                    style=wx.SL_HORIZONTAL),
        "gauge": lambda: wx.Gauge(parent, range=100),
        "staticline": lambda: wx.StaticLine(parent),
        "notebook": lambda: wx.Notebook(parent),
        "listctrl": lambda: wx.ListCtrl(parent, style=wx.LC_REPORT),
        "scrollbar": lambda: wx.ScrollBar(parent, style=wx.SB_VERTICAL),
        "splitter": lambda: wx.SplitterWindow(parent, style=wx.SP_3D | wx.SP_LIVE_UPDATE),
    }
    factory = factories.get(kind)
    if factory is None:
        raise TclError(f"unknown control kind {kind!r}")
    return factory()
