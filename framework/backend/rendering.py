"""Canvas drawing primitives shared with the Canvas widget.

Rendering uses ``wx.GraphicsContext`` so shapes stay crisp at any DPI
scale; coordinates are DIP values handled by the widget layer.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import wx


def make_pen(color: wx.Colour, width: int = 1) -> wx.Pen:
    return wx.Pen(color, max(1, int(width)))


def make_brush(color: wx.Colour) -> wx.Brush:
    return wx.Brush(color)


def draw_background(gc, window) -> None:
    gc.SetBrush(wx.Brush(window.GetBackgroundColour()))
    gc.SetPen(wx.TRANSPARENT_PEN)
    size = window.GetClientSize()
    gc.DrawRectangle(0, 0, size.width, size.height)


def draw_item(gc, window, item: Dict[str, Any], to_wx_font, to_wx_color) -> None:
    kind = item["kind"]
    options = item["options"]
    outline_color = to_wx_color(options.get("outline"))
    fill_color = to_wx_color(options.get("fill"))
    width = max(1, int(options.get("width", 1)))
    if outline_color is not None:
        gc.SetPen(make_pen(outline_color, width))
    else:
        gc.SetPen(wx.TRANSPARENT_PEN)
    if fill_color is not None:
        gc.SetBrush(make_brush(fill_color))
    else:
        gc.SetBrush(wx.TRANSPARENT_BRUSH)
    x1, y1, x2, y2 = item["coords"]
    if kind == "rectangle":
        gc.DrawRectangle(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
    elif kind == "oval":
        gc.DrawEllipse(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
    elif kind == "line":
        gc.StrokeLine(x1, y1, x2, y2)
    elif kind == "polygon":
        gc.DrawLines([wx.Point2D(px, py) for px, py in item["points"]])
    elif kind == "arc":
        rect = wx.Rect2D(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
        gc.DrawArc(
            wx.Point2D(x2, (y1 + y2) / 2),
            wx.Point2D(x1, (y1 + y2) / 2),
            rect,
        )
    elif kind == "text":
        font = to_wx_font(options.get("font", ("TkDefaultFont", 10)))
        gc.SetFont(font, fill_color if fill_color is not None else wx.BLACK)
        text = options.get("text", "")
        text_width, text_height = gc.GetTextExtent(text)
        anchor = str(options.get("anchor", "nw")).lower()
        anchor_x, anchor_y = x1, y1
        if "e" in anchor:
            anchor_x -= text_width
        elif anchor in ("n", "s", "center", "c"):
            anchor_x -= text_width / 2
        if "s" in anchor:
            anchor_y -= text_height
        elif anchor in ("e", "w", "center", "c"):
            anchor_y -= text_height / 2
        gc.DrawText(text, anchor_x, anchor_y)


def text_extent(gc, text: str, font) -> Tuple[int, int]:
    gc.SetFont(font, wx.BLACK)
    width, height, _desc, _lead = gc.GetFullTextExtent(text)
    return int(width), int(height)
