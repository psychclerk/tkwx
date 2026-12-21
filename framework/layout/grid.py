"""Tk grid() layout manager implemented with wx.GridBagSizer."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import wx

from framework.backend.layout import sticky_flags, reset_container_sizer
from framework.common import TclError, parse_pad

VALID_GRID_OPTIONS = frozenset({
    "row", "column", "rowspan", "columnspan", "padx", "pady",
    "ipadx", "ipady", "sticky", "in_",
})

_DEFAULTS: Dict[str, Any] = {
    "row": None, "column": None, "rowspan": 1, "columnspan": 1,
    "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0, "sticky": "", "in_": None,
}


class GridItem:
    __slots__ = ("widget", "options", "removed")

    def __init__(self, widget, options: Dict[str, Any]):
        self.widget = widget
        self.options = options
        self.removed = False


class GridManager:
    """Manages the gridded children of one container widget."""

    def __init__(self, container):
        self.container = container
        self.items: Dict[Any, GridItem] = {}
        self._row_weights: Dict[int, int] = {}
        self._col_weights: Dict[int, int] = {}
        self._next_free_row = 0
        self._next_free_col = 0
        self._propagate = True

    def grid(self, widget, opts: Dict[str, Any]) -> None:
        if widget.master is not self.container:
            raise TclError(
                f"grid: {widget!r} master {widget.master!r} is not {self.container!r}"
            )
        options = self._validated(opts)
        row, column = self._resolve_position(widget, options)
        options["row"] = row
        options["column"] = column
        existing = self.items.get(widget)
        if existing is not None:
            existing.options = options
            existing.removed = False
        else:
            self.items[widget] = GridItem(widget, options)
        widget._managed_by = self
        self.apply()

    def forget(self, widget, silent: bool = False) -> None:
        item = self.items.get(widget)
        if item is None:
            return
        item.removed = True
        self._remember_slot(widget)
        widget._managed_by = None
        self.apply()

    def info(self, widget) -> Dict[str, Any]:
        item = self.items.get(widget)
        if item is None:
            raise TclError(f"{widget!r} is not managed by grid")
        result = {k: v for k, v in item.options.items() if k != "in_"}
        result["in"] = self.container
        return result

    def rowconfigure(self, index, weight: int = 0, minsize: int = 0,
                     pad: int = 0, uniform=None) -> None:
        self._row_weights[int(index)] = int(weight)

    def columnconfigure(self, index, weight: int = 0, minsize: int = 0,
                        pad: int = 0, uniform=None) -> None:
        self._col_weights[int(index)] = int(weight)

    def propagate(self, flag: bool) -> None:
        self._propagate = bool(flag)
        self.apply()

    # -- internals -------------------------------------------------------------

    def _validated(self, opts: Dict[str, Any]) -> Dict[str, Any]:
        options = dict(_DEFAULTS)
        for key, value in opts.items():
            if key not in VALID_GRID_OPTIONS:
                raise TclError(f"grid: unknown option {key!r}")
            if key in ("row", "column", "rowspan", "columnspan", "ipadx", "ipady"):
                if value is not None:
                    try:
                        value = int(value)
                    except (TypeError, ValueError):
                        raise TclError(f"grid: bad {key} value {value!r}") from None
            elif key in ("padx", "pady"):
                parse_pad(value if value is not None else 0, key)
            elif key == "sticky":
                if value is None:
                    value = ""
            elif key in ("in_",) and value is not None:
                if not hasattr(value, "wx_window"):
                    raise TclError(f"grid: bad {key} widget {value!r}")
            options[key] = value
        if options["rowspan"] < 1 or options["columnspan"] < 1:
            raise TclError("grid: rowspan and columnspan must be >= 1")
        return options

    def _resolve_position(self, widget, options) -> Tuple[int, int]:
        row, column = options["row"], options["column"]
        if row is not None and column is not None:
            return int(row), int(column)
        occupied = set()
        for other, item in self.items.items():
            if other is widget or item.removed:
                continue
            o = item.options
            r0 = o["row"] or 0
            c0 = o["column"] or 0
            for r in range(r0, r0 + (o["rowspan"] or 1)):
                for c in range(c0, c0 + (o["columnspan"] or 1)):
                    occupied.add((r, c))
        if row is None and column is None:
            row = self._next_free_row
            while True:
                column = self._next_free_col
                while (row, column) in occupied:
                    column += 1
                    self._next_free_col = column
                if (row, column) not in occupied:
                    break
                row += 1
                self._next_free_col = 0
            self._next_free_col = column + 1
            return row, column
        if row is None:
            row = 0
            while (row, column) in occupied:
                row += 1
            return row, column
        column = 0
        while (row, column) in occupied:
            column += 1
        return row, column

    def _remember_slot(self, widget) -> None:
        item = self.items.get(widget)
        if item is None:
            return
        self._next_free_row = item.options["row"]
        self._next_free_col = item.options["column"]

    # -- sizer build -----------------------------------------------------------

    def apply(self) -> None:
        content = self.container.content_window
        if content is None or not content:
            return
        self.container.reset_content_sizer()
        sizer = wx.GridBagSizer()
        active = [it for it in self.items.values()
                  if not it.removed and it.widget.winfo_exists()]
        max_row = max_col = 0
        for item in active:
            opts = item.options
            row = opts["row"]
            column = opts["column"]
            rowspan = opts["rowspan"]
            colspan = opts["columnspan"]
            max_row = max(max_row, row + rowspan - 1)
            max_col = max(max_col, column + colspan - 1)
            flags = sticky_flags(opts["sticky"])
            left, right = parse_pad(opts["padx"], "padx")
            top, bottom = parse_pad(opts["pady"], "pady")
            if left or right or top or bottom:
                border = max(left, right, top, bottom)
                if left or right:
                    flags |= wx.LEFT | wx.RIGHT
                if top or bottom:
                    flags |= wx.TOP | wx.BOTTOM
            else:
                border = 0
            if opts["ipadx"] or opts["ipady"]:
                flags |= wx.ALIGN_CENTER_HORIZONTAL | wx.ALIGN_CENTER_VERTICAL
                border = max(border, opts["ipadx"], opts["ipady"])
            sizer.Add(item.widget.wx_window, wx.GBPosition(row, column),
                      wx.GBSpan(rowspan, colspan), int(flags), int(border))
        for row, weight in self._row_weights.items():
            if weight > 0 and row <= max_row:
                sizer.AddGrowableRow(row, max(1, weight))
        for column, weight in self._col_weights.items():
            if weight > 0 and column <= max_col:
                sizer.AddGrowableCol(column, max(1, weight))
        padding = getattr(self.container, "_padding_px", 0)
        if padding:
            outer = wx.BoxSizer(wx.VERTICAL)
            outer.Add(sizer, 1, wx.EXPAND | wx.ALL, padding)
            self.container.set_content_sizer(outer)
        else:
            self.container.set_content_sizer(sizer)
        if not self._propagate:
            content.SetMinSize(sizer.GetMinSize())
        else:
            content.SetMinSize(wx.DefaultSize)
        content.Layout()
        parent_window = content.GetParent()
        if parent_window is not None:
            parent_window.Layout()


def grid(widget, **opts) -> None:
    container = opts.get("in_") or widget.master
    if container is None:
        raise TclError("grid: widget has no master")
    if container._manager and container._manager != "grid":
        raise TclError(
            f"cannot use grid inside {container!r} which already has children "
            f"managed by {container._manager}"
        )
    manager = container._grid_manager
    if manager is None:
        manager = GridManager(container)
        container._grid_manager = manager
        container._manager = "grid"
    manager.grid(widget, opts)


def grid_forget(widget) -> None:
    manager = getattr(widget, "_managed_by", None)
    if manager is not None:
        manager.forget(widget)


def grid_remove(widget) -> None:
    """Same as grid_forget but remembers options for a later grid()."""
    manager = getattr(widget, "_managed_by", None)
    if manager is not None:
        manager.forget(widget)


def grid_info(widget) -> Dict[str, Any]:
    manager = getattr(widget, "_managed_by", None)
    if manager is None:
        raise TclError(f"{widget!r} is not managed by grid")
    return manager.info(widget)


def grid_propagate(container, flag: bool) -> None:
    manager = getattr(container, "_grid_manager", None)
    if manager is None:
        return
    manager.propagate(flag)


def rowconfigure(container, index, weight: int = 0, minsize: int = 0,
                 pad: int = 0, uniform=None) -> None:
    manager = _manager_for(container, "rowconfigure")
    manager.rowconfigure(index, weight=weight, minsize=minsize, pad=pad, uniform=uniform)


def columnconfigure(container, index, weight: int = 0, minsize: int = 0,
                    pad: int = 0, uniform=None) -> None:
    manager = _manager_for(container, "columnconfigure")
    manager.columnconfigure(index, weight=weight, minsize=minsize, pad=pad, uniform=uniform)


def _manager_for(container, api_name: str) -> GridManager:
    manager = getattr(container, "_grid_manager", None)
    if manager is None:
        manager = GridManager(container)
        container._grid_manager = manager
    return manager
