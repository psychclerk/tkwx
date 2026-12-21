"""Tk pack() layout manager implemented with wx.Sizers.

Pack semantics: children are managed in submission order; consecutive
left/right runs form one horizontal row inserted at the current position of
the vertical stack, mirroring Tk's cavity behaviour closely enough for
nested responsive layouts. Bottom/right items placed after top/left ones
appear in submission order (an approximation documented in the README).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import wx

from framework.backend.layout import pack_item_flags, reset_container_sizer
from framework.common import FILLS, SIDES, TclError, anchor_semantics, parse_pad

VALID_PACK_OPTIONS = frozenset({
    "side", "fill", "expand", "padx", "pady", "ipadx", "ipady",
    "anchor", "before", "after", "in_",
})

_DEFAULTS: Dict[str, Any] = {
    "side": "top", "fill": "none", "expand": False,
    "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0,
    "anchor": "center", "before": None, "after": None, "in_": None,
}


def pack(widget, **opts) -> None:
    container = opts.get("in_") or widget.master
    if container is None:
        raise TclError("pack: widget has no master")
    if container._manager and container._manager != "pack":
        raise TclError(
            f"cannot use pack inside {container!r} which already has children "
            f"managed by {container._manager}"
        )
    manager = container._pack_manager
    if manager is None:
        manager = PackManager(container)
        container._pack_manager = manager
        container._manager = "pack"
    manager.pack(widget, opts)


def pack_forget(widget) -> None:
    manager = getattr(widget, "_managed_by", None)
    if manager is None:
        return
    manager.forget(widget)


def pack_info(widget) -> Dict[str, Any]:
    manager = getattr(widget, "_managed_by", None)
    if manager is None:
        raise TclError(f"{widget!r} is not managed by pack")
    return manager.info(widget)


def pack_propagate(container, flag: bool) -> None:
    manager = getattr(container, "_pack_manager", None)
    if manager is None:
        container._pack_propagate_flag = bool(flag)
        return
    manager.propagate(flag)


class PackItem:
    __slots__ = ("widget", "options", "removed")

    def __init__(self, widget, options: Dict[str, Any]):
        self.widget = widget
        self.options = options
        self.removed = False


class PackManager:
    """Manages the packed children of one container widget."""

    def __init__(self, container):
        self.container = container
        self.items: List[PackItem] = []
        self._propagate = getattr(container, "_pack_propagate_flag", True)

    def pack(self, widget, opts: Dict[str, Any]) -> None:
        if widget.master is not self.container:
            raise TclError(
                f"pack: {widget!r} master {widget.master!r} is not {self.container!r}"
            )
        options = self._validated(opts)
        existing = self._item_for(widget)
        if existing is not None:
            existing.options = options
            existing.removed = False
        else:
            item = PackItem(widget, options)
            before = opts.get("before")
            after = opts.get("after")
            if before is not None:
                self.items.insert(self._index_of(before), item)
            elif after is not None:
                self.items.insert(self._index_of(after) + 1, item)
            else:
                self.items.append(item)
        widget._managed_by = self
        self.apply()

    def forget(self, widget, silent: bool = False) -> None:
        item = self._item_for(widget)
        if item is None:
            return
        item.removed = True
        widget._managed_by = None
        self.apply()

    def info(self, widget) -> Dict[str, Any]:
        item = self._item_for(widget)
        if item is None:
            raise TclError(f"{widget!r} is not managed by pack")
        return dict(item.options)

    def propagate(self, flag: bool) -> None:
        self._propagate = bool(flag)
        self.apply()

    # -- internals -------------------------------------------------------------

    def _validated(self, opts: Dict[str, Any]) -> Dict[str, Any]:
        options = dict(_DEFAULTS)
        for key, value in opts.items():
            if key not in VALID_PACK_OPTIONS:
                raise TclError(f"pack: unknown option {key!r}")
            if key in ("side", "fill"):
                value = str(value).lower()
                if value not in (SIDES if key == "side" else FILLS):
                    raise TclError(f"pack: bad {key} value {value!r}")
            elif key == "anchor":
                anchor_semantics(str(value).lower())
                value = str(value).lower()
            elif key == "expand":
                value = bool(value)
            elif key in ("padx", "pady", "ipadx", "ipady"):
                parse_pad(value if value is not None else 0, key)
            elif key in ("before", "after", "in_") and value is not None:
                if not hasattr(value, "wx_window"):
                    raise TclError(f"pack: bad {key} widget {value!r}")
            options[key] = value
        return options

    def _item_for(self, widget) -> Optional[PackItem]:
        for item in self.items:
            if item.widget is widget:
                return item
        return None

    def _index_of(self, widget) -> int:
        for index, item in enumerate(self.items):
            if item.widget is widget:
                return index
        raise TclError(f"pack: {widget!r} is not managed by this container")

    # -- sizer build -----------------------------------------------------------

    def apply(self) -> None:
        content = self.container.content_window
        if content is None or not content:
            return
        self.container.reset_content_sizer()
        sizer = wx.BoxSizer(wx.VERTICAL)
        active = [it for it in self.items if not it.removed and it.widget.winfo_exists()]
        ordered = [it for it in active if it.options["side"] != "bottom"]
        ordered += list(reversed([it for it in active
                                  if it.options["side"] == "bottom"]))
        active = ordered
        index = 0
        while index < len(active):
            if active[index].options["side"] in ("left", "right"):
                lefts: List[PackItem] = []
                rights: List[PackItem] = []
                while index < len(active) and active[index].options["side"] in ("left", "right"):
                    if active[index].options["side"] == "left":
                        lefts.append(active[index])
                    else:
                        rights.append(active[index])
                    index += 1
                row = wx.BoxSizer(wx.HORIZONTAL)
                for entry in lefts:
                    _add_to(row, entry, axis="horizontal")
                if rights:
                    row.AddStretchSpacer()
                    for entry in rights:
                        _add_to(row, entry, axis="horizontal")
                row_members = lefts + rights
                row_proportion = 1 if any(it.options["expand"] for it in row_members) else 0
                sizer.Add(row, row_proportion, wx.EXPAND)
            else:
                _add_to(sizer, active[index], axis="vertical")
                index += 1
        padding = getattr(self.container, "_padding_px", 0)
        if padding:
            outer = wx.BoxSizer(wx.VERTICAL)
            outer.Add(sizer, 1, wx.EXPAND | wx.ALL, padding)
            self.container.set_content_sizer(outer)
        else:
            self.container.set_content_sizer(sizer)
        if not self._propagate:
            existing = content.GetMinSize()
            wanted = sizer.GetMinSize()
            content.SetMinSize(wx.Size(max(existing.width, wanted.width),
                                       max(existing.height, wanted.height)))
        else:
            content.SetMinSize(wx.DefaultSize)
        content.Layout()
        parent_window = content.GetParent()
        if parent_window is not None:
            parent_window.Layout()


def _add_to(sizer: wx.Sizer, item: PackItem, axis: str = "vertical") -> None:
    """Add one packed widget to a sizer with translated Tk options."""
    widget = item.widget
    opts = item.options
    padx, pady = opts["padx"], opts["pady"]
    ipadx, ipady = opts["ipadx"], opts["ipady"]
    flags, proportion = pack_item_flags(
        opts["side"], opts["fill"], opts["expand"], opts["anchor"], ipadx, ipady
    )
    if axis == "horizontal":
        flags &= ~(wx.ALIGN_LEFT | wx.ALIGN_RIGHT | wx.ALIGN_CENTER_HORIZONTAL)
    else:
        flags &= ~(wx.ALIGN_TOP | wx.ALIGN_BOTTOM | wx.ALIGN_CENTER_VERTICAL)
    left, right = parse_pad(padx, "padx")
    top, bottom = parse_pad(pady, "pady")
    border = 0
    if left or right:
        flags |= wx.LEFT | wx.RIGHT
        border = max(border, left, right)
    if top or bottom:
        flags |= wx.TOP | wx.BOTTOM
        border = max(border, top, bottom)
    if ipadx or ipady:
        border = max(border, ipadx * 2, ipady * 2)
    sizer.Add(widget.wx_window, proportion, flags, border)
