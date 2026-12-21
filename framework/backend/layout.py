"""wx.Sizer flag translation shared by the pack/grid/place managers.

Pack axis model
---------------
For ``side`` top/bottom items the packing axis is vertical:

- cross axis (horizontal) fill ('x'/'both') -> ``wx.EXPAND`` on the item
- main axis (vertical) fill ('y'/'both') + expand -> ``proportion 1``
  (the item, without EXPAND, grows only along the sizer direction)
- no cross fill -> alignment flags derived from ``anchor``

For left/right items the axes are swapped. Tk internal padding (ipadx/ipady)
is approximated with sizer borders plus centring, because native controls
cannot receive inner padding directly.
"""

from __future__ import annotations

from typing import Tuple

import wx

from framework.common import anchor_semantics, parse_pad, parse_sticky


def pack_item_flags(side: str, fill: str, expand, anchor: str,
                    ipadx: int = 0, ipady: int = 0) -> Tuple[int, int]:
    """Translate Tk pack options into (wx flags, proportion)."""
    main_is_vertical = side in ("top", "bottom")
    cross_fill = (fill in ("x", "both")) if main_is_vertical else (fill in ("y", "both"))
    proportion = 1 if expand else 0

    if cross_fill:
        flags = wx.EXPAND
    else:
        flags = anchor_flags(anchor)
        if ipadx:
            flags |= wx.ALIGN_CENTER_HORIZONTAL
        if ipady:
            flags |= wx.ALIGN_CENTER_VERTICAL
    return flags, proportion


def anchor_flags(anchor: str) -> int:
    """wx alignment flags implementing a Tk anchor when the child does not fill."""
    horizontal, vertical = anchor_semantics(anchor)
    flags = 0
    if horizontal == "start":
        flags |= wx.ALIGN_LEFT
    elif horizontal == "end":
        flags |= wx.ALIGN_RIGHT
    elif horizontal == "center":
        flags |= wx.ALIGN_CENTER_HORIZONTAL
    if vertical == "start":
        flags |= wx.ALIGN_TOP
    elif vertical == "end":
        flags |= wx.ALIGN_BOTTOM
    elif vertical == "center":
        flags |= wx.ALIGN_CENTER_VERTICAL
    return flags


def sticky_flags(sticky) -> int:
    """Translate a grid ``sticky`` value into wx alignment/expand flags.

    Full sticky strings ('ns', 'ew', 'nsew') map to wx.EXPAND; partial ones
    pin the child to the requested edges, otherwise it is centred.
    """
    n, s, e, w = parse_sticky(sticky)
    if (n and s) or (e and w) or (n and s and e and w):
        return wx.EXPAND
    flags = wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_CENTER_HORIZONTAL
    if n:
        flags = (flags & ~wx.ALIGN_CENTER_VERTICAL) | wx.ALIGN_TOP
    if s:
        flags = (flags & ~wx.ALIGN_CENTER_VERTICAL) | wx.ALIGN_BOTTOM
    if w:
        flags = (flags & ~wx.ALIGN_CENTER_HORIZONTAL) | wx.ALIGN_LEFT
    if e:
        flags = (flags & ~wx.ALIGN_CENTER_HORIZONTAL) | wx.ALIGN_RIGHT
    return flags


def pad_pair(padx, pady, name: str = "padx") -> Tuple[int, int, int, int]:
    """Return (left, right, top, bottom) pads from Tk padx/pady values."""
    l_r = parse_pad(padx if padx is not None else 0, "padx")
    t_b = parse_pad(pady if pady is not None else 0, "pady")
    return l_r[0], l_r[1], t_b[0], t_b[1]


def pad_border_flags(padx, pady) -> int:
    """wx border flags for Tk padx/pady (only sides with non-zero pads)."""
    left, right, top, bottom = pad_pair(padx, pady)
    flags = 0
    if left:
        flags |= wx.LEFT
    if right:
        flags |= wx.RIGHT
    if top:
        flags |= wx.TOP
    if bottom:
        flags |= wx.BOTTOM
    return flags


def pad_total(padx, pady) -> Tuple[int, int]:
    """Total (horizontal, vertical) padding for wx sizer borders."""
    left, right, top, bottom = pad_pair(padx, pady)
    return left + right, top + bottom


def clear_sizer_tree(sizer: wx.Sizer) -> None:
    """Detach every window managed by sizer (recursively) and drop the sizer."""
    if sizer is None:
        return

    def clear(inner):
        for item in list(inner.GetChildren()):
            window = item.GetWindow() if hasattr(item, "GetWindow") else None
            child_sizer = item.GetSizer() if hasattr(item, "GetSizer") else None
            if window is not None:
                try:
                    window.SetContainingSizer(None)
                except Exception:
                    pass
            if child_sizer is not None:
                clear(child_sizer)

    clear(sizer)


def reset_container_sizer(content: wx.Window) -> None:
    """Detach every window managed by content's current sizer and drop it.

    Rebuilding a container layout creates a fresh sizer; wx requires windows
    to be detached from the previous sizer before being added to the new one.
    """
    old = content.GetSizer()
    if old is None:
        return
    clear_sizer_tree(old)
    content.SetSizer(None, False)
