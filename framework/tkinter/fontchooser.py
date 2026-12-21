"""``tkinter.fontchooser`` compatibility backed by ``wx.FontDialog``.

Usage (identical shape to Tk):

    from tkinter import fontchooser
    font = fontchooser.askfont(parent, title="Pick a font", font="Arial 10")

``askfont`` returns a Tk-style font description string such as
``"Arial 12 bold italic"`` (or ``None`` when cancelled) that can be
passed directly to any widget's ``font=`` option.
"""

from __future__ import annotations

from typing import Optional

import wx



def _parent_window(parent):
    from framework.tkinter.dialogs import _parent_window as _resolve
    return _resolve(parent)


def wx_font_to_tk_string(font: wx.Font) -> str:
    """Convert a wx.Font to a Tk font description string."""
    family = font.GetFaceName() or font.GetFamilyString().replace("wxFONTFAMILY_", "")
    size = font.GetPointSize()
    parts = [family, str(size)]
    weight = font.GetWeight()
    if weight in (wx.FONTWEIGHT_BOLD, wx.FONTWEIGHT_EXTRABOLD, wx.FONTWEIGHT_HEAVY):
        parts.append("bold")
    elif weight in (wx.FONTWEIGHT_LIGHT, wx.FONTWEIGHT_EXTRALIGHT):
        parts.append("light")
    style = font.GetStyle()
    if style == wx.FONTSTYLE_ITALIC:
        parts.append("italic")
    elif style == wx.FONTSTYLE_SLANT:
        parts.append("slant")
    if font.GetUnderlined():
        parts.append("underline")
    try:
        if font.GetStrikethrough():
            parts.append("overstrike")
    except AttributeError:
        try:
            if font.GetStruck():
                parts.append("overstrike")
        except AttributeError:
            pass
    return " ".join(parts)


def askfont(parent=None, title: str = "Font", font=None, initial_font=None, **kw) -> Optional[str]:
    """Open a modal font chooser; returns a Tk font string or None."""
    if font is None:
        font = initial_font
    data = wx.FontData()
    if font is not None:
        from framework.tkinter.fonts import to_wx_font
        data.SetInitialFont(to_wx_font(font))
    colour = kw.get("colour", kw.get("color"))
    if colour is not None:
        from framework.tkinter.core import _to_wx_color
        data.SetColour(_to_wx_color(colour))
    dialog = wx.FontDialog(_parent_window(parent), data)
    try:
        dialog.SetTitle(title or "Font")
        if dialog.ShowModal() == wx.ID_OK:
            return wx_font_to_tk_string(dialog.GetFontData().GetChosenFont())
    finally:
        dialog.Destroy()
    return None


class FontChooser:
    """Minimal shape-compatible handle mirroring tkinter's FontChooser."""

    @staticmethod
    def show(**options) -> Optional[str]:
        return askfont(**options)

    hide = staticmethod(lambda: None)
