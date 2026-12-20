"""wx.Frame subclass used for Tk/Toplevel windows, with DPI-change handling."""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

import wx

from framework.backend.dpi import notify_dpi_changed, scale_from_pixels, scale_to_pixels
from framework.common import Geometry, parse_geometry


class WxFrame(wx.Frame):
    """wx.Frame hosting one Tk or Toplevel window.

    - ``WxPanel`` child hosts the sizer-managed content.
    - WM close requests route through registered Tk protocols.
    - DPI changes trigger relayout and global listeners.
    """

    def __init__(self, parent=None, title: str = "", style: int = wx.DEFAULT_FRAME_STYLE):
        super().__init__(parent, title=title, style=style)
        self.panel = wx.Panel(self)
        self.sizer = wx.BoxSizer(wx.VERTICAL)
        self.panel.SetSizer(self.sizer)
        self.top_sizer = wx.BoxSizer(wx.VERTICAL)
        self.top_sizer.Add(self.panel, 1, wx.EXPAND)
        self.SetSizer(self.top_sizer)
        self._protocols: Dict[str, Callable] = {}
        self._min_px = None
        self._max_px = None
        self._destroying = False
        self._resizable_horiz = True
        self._resizable_vert = True
        self._compat_window = None  # set by the Tk/Toplevel wrapper

        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Bind(wx.EVT_SIZE, self._on_size)
        if hasattr(wx, "EVT_DPI_CHANGED") and wx.EVT_DPI_CHANGED is not None:
            self.Bind(wx.EVT_DPI_CHANGED, self._on_dpi_changed)

    # -- protocols -----------------------------------------------------------

    def _on_close(self, event: wx.CloseEvent) -> None:
        handler = self._protocols.get("WM_DELETE_WINDOW")
        if handler is not None:
            try:
                handler()
            except Exception:
                raise
            event.Veto()
            return
        self.destroy_content()

    def destroy_content(self) -> None:
        compat = self._compat_window
        if compat is not None and not self._destroying:
            self._destroying = True
            compat.destroy()
            return
        self.Destroy()

    # -- size events ----------------------------------------------------------

    def _on_size(self, event: wx.SizeEvent) -> None:
        event.Skip()
        self.panel.Layout()

    def _on_dpi_changed(self, event) -> None:
        event.Skip()
        if self._min_px is not None:
            w, h = self._min_px
            self.SetMinSize(wx.Size(*[scale_to_pixels(self, v) for v in (w, h)]))
        if self._max_px is not None:
            w, h = self._max_px
            self.SetMaxSize(wx.Size(*[scale_to_pixels(self, v) for v in (w, h)]))
        self.Layout()
        self.panel.Layout()
        try:
            wx.CallAfter(notify_dpi_changed)
        except Exception:
            pass

    # -- helpers --------------------------------------------------------------

    def apply_geometry(self, spec: str) -> None:
        g: Geometry = parse_geometry(spec)
        if g.width is not None and g.height is not None:
            size = self.FromDIP(wx.Size(g.width, g.height))
            self.SetSize(size)
        if g.x is not None and g.y is not None:
            rect = wx.GetClientDisplayRect()
            x, y = g.x, g.y
            if g.x_from_right:
                x = rect.width - x - self.GetSize().GetWidth()
            if g.y_from_bottom:
                y = rect.height - y - self.GetSize().GetHeight()
            self.SetPosition(wx.Point(int(x), int(y)))

    def current_geometry(self) -> str:
        size = self.GetSize()
        pos = self.GetScreenPosition()
        return f"{size.width}x{size.height}+{pos.x}+{pos.y}"

    def set_minsize(self, w: Optional[int], h: Optional[int]) -> None:
        self._min_px = (w, h) if w is not None and h is not None else None
        if self._min_px is None:
            self.SetMinSize(wx.DefaultSize)
        else:
            self.SetMinSize(self.FromDIP(wx.Size(*self._min_px)))

    def set_maxsize(self, w: Optional[int], h: Optional[int]) -> None:
        self._max_px = (w, h) if w is not None and h is not None else None
        if self._max_px is None:
            self.SetMaxSize(wx.DefaultSize)
        else:
            self.SetMaxSize(self.FromDIP(wx.Size(*self._max_px)))

    def set_resizable(self, horizontal: bool, vertical: bool) -> None:
        self._resizable_horiz = horizontal
        self._resizable_vert = vertical
        style = self.GetWindowStyle()
        if horizontal and vertical:
            style |= wx.RESIZE_BORDER | wx.MAXIMIZE_BOX
        else:
            style &= ~wx.RESIZE_BORDER
            style &= ~wx.MAXIMIZE_BOX
        self.SetWindowStyle(style)
