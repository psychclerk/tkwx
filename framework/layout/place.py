"""Tk place() compatibility, mapped onto wx.GridBagSizer (no absolute
positioning).

Supported subset: proportional placement with ``relx``, ``rely``,
``relwidth`` and ``relheight`` (values 0..1, optionally combined with
pixel offsets via ``x``, ``y``), plus ``anchor``. Pixel-only placement
cannot be responsive, so pixel values are converted to proportions of the
container's current size and a CompatibilityWarning is emitted. Overlapping
children (which place() allows) are approximated by grid cells and
documented as a limitation.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import wx

from framework.common import CompatibilityWarning, TclError, anchor_semantics

import warnings

VIRTUAL_CELLS = 100


def place(widget, **opts) -> None:
    container = opts.get("in_") or widget.master
    if container is None:
        raise TclError("place: widget has no master")
    if container._manager and container._manager != "place":
        raise TclError(
            f"cannot use place inside {container!r} which already has children "
            f"managed by {container._manager}"
        )
    manager = container._place_manager
    if manager is None:
        manager = PlaceManager(container)
        container._place_manager = manager
        container._manager = "place"
    manager.place(widget, opts)


def place_forget(widget) -> None:
    manager = getattr(widget, "_managed_by", None)
    if manager is not None:
        manager.forget(widget)


def place_info(widget) -> Dict[str, Any]:
    manager = getattr(widget, "_managed_by", None)
    if manager is None:
        raise TclError(f"{widget!r} is not managed by place")
    return dict(manager.items[widget])


class PlaceManager:
    """Proportional place() on a virtual 100x100 grid."""

    def __init__(self, container):
        self.container = container
        self.items: Dict[Any, Dict[str, Any]] = {}

    def place(self, widget, opts: Dict[str, Any]) -> None:
        if widget.master is not self.container:
            raise TclError(
                f"place: {widget!r} master {widget.master!r} is not {self.container!r}"
            )
        options = self._validated(opts)
        self.items[widget] = options
        widget._managed_by = self
        self.apply()

    def forget(self, widget) -> None:
        if widget in self.items:
            del self.items[widget]
            self.apply()

    def _validated(self, opts: Dict[str, Any]) -> Dict[str, Any]:
        options = {"relx": 0.0, "rely": 0.0, "relwidth": None, "relheight": None,
                   "x": 0, "y": 0, "anchor": "nw"}
        for key, value in opts.items():
            if key not in ("relx", "rely", "relwidth", "relheight", "x", "y",
                           "width", "height", "anchor", "in_", "bordermode"):
                raise TclError(f"place: unsupported option {key!r}")
            if key == "anchor":
                anchor_semantics(str(value).lower())
                options["anchor"] = str(value).lower()
            elif key in ("relx", "rely"):
                options[key] = max(0.0, min(1.0, float(value)))
            elif key in ("relwidth", "relheight"):
                options[key] = max(0.0, min(1.0, float(value)))
            elif key in ("x", "y", "width", "height"):
                options[key] = int(value)
        if opts.get("width") or opts.get("height"):
            warnings.warn(
                "place(): pixel width/height are converted to proportions of the "
                "container's current size and do not update on resize",
                CompatibilityWarning, stacklevel=4,
            )
        if opts.get("x") or opts.get("y"):
            warnings.warn(
                "place(): pixel x/y offsets are converted to proportions of the "
                "container's current size and do not update on resize; use relx/rely",
                CompatibilityWarning, stacklevel=4,
            )
        if "width" in opts or "height" in opts:
            try:
                cw, ch = self.container.wx_window.GetSize()
            except Exception:
                cw = ch = 400
            if "relwidth" not in opts and "width" in opts:
                options["relwidth"] = max(0.01, min(1.0, opts["width"] / max(1, cw)))
            if "relheight" not in opts and "height" in opts:
                options["relheight"] = max(0.01, min(1.0, opts["height"] / max(1, ch)))
        if "x" in opts or "y" in opts:
            try:
                cw, ch = self.container.wx_window.GetSize()
            except Exception:
                cw = ch = 400
            if "relx" not in opts and "x" in opts:
                options["relx"] = max(0.0, min(1.0, opts["x"] / max(1, cw)))
            if "rely" not in opts and "y" in opts:
                options["rely"] = max(0.0, min(1.0, opts["y"] / max(1, ch)))
        return options

    def apply(self) -> None:
        content = self.container.content_window
        if content is None or not content:
            return
        from framework.backend.layout import reset_container_sizer
        reset_container_sizer(content)
        sizer = wx.GridBagSizer()
        for widget, opts in self.items.items():
            if not widget.winfo_exists():
                continue
            col = int(round(opts["relx"] * (VIRTUAL_CELLS - 1)))
            row = int(round(opts["rely"] * (VIRTUAL_CELLS - 1)))
            colspan = 1 if opts["relwidth"] is None else max(
                1, int(round(opts["relwidth"] * VIRTUAL_CELLS)))
            rowspan = 1 if opts["relheight"] is None else max(
                1, int(round(opts["relheight"] * VIRTUAL_CELLS)))
            colspan = min(colspan, VIRTUAL_CELLS - col)
            rowspan = min(rowspan, VIRTUAL_CELLS - row)
            anchor = opts["anchor"]
            flags = 0
            if anchor in ("n", "s", "center", "c"):
                flags |= wx.EXPAND
            elif anchor in ("ne", "se", "e"):
                flags |= wx.EXPAND
            elif anchor in ("nw", "sw", "w"):
                flags |= wx.EXPAND
            sizer.Add(widget.wx_window, wx.GBPosition(row, col),
                      wx.GBSpan(max(1, rowspan), max(1, colspan)), int(flags))
        rows = {int(round(o["rely"] * (VIRTUAL_CELLS - 1))) for o in self.items.values()}
        cols = {int(round(o["relx"] * (VIRTUAL_CELLS - 1))) for o in self.items.values()}
        for r in rows:
            sizer.AddGrowableRow(r, 1)
        for c in cols:
            sizer.AddGrowableCol(c, 1)
        content.SetSizer(sizer, True)
        content.Layout()
        parent_window = content.GetParent()
        if parent_window is not None:
            parent_window.Layout()
