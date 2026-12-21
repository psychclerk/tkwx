"""``tkinter.simpledialog`` compatibility backed by wx entry dialogs."""

from __future__ import annotations

from typing import Optional

import wx

from framework.common import TclError


def _parent_window(parent):
    from framework.tkinter.dialogs import _parent_window as _resolve
    return _resolve(parent)


def askstring(title: str, prompt: str, initialvalue: str = "", parent=None,
              **kw) -> Optional[str]:
    dialog = wx.TextEntryDialog(_parent_window(parent), prompt, title or "",
                                str(initialvalue))
    try:
        if dialog.ShowModal() == wx.ID_OK:
            return dialog.GetValue()
    finally:
        dialog.Destroy()
    return None


def _ask_number(title, prompt, initialvalue, parent, is_float: bool):
    try:
        initial = float(initialvalue) if initialvalue != "" else 0.0
    except (TypeError, ValueError):
        initial = 0.0
    dialog = wx.NumberEntryDialog(_parent_window(parent), "", prompt,
                                  title or "", int(initial), -10**9, 10**9)
    try:
        if dialog.ShowModal() != wx.ID_OK:
            return None
        value = dialog.GetValue()
    finally:
        dialog.Destroy()
    if is_float:
        return float(value)
    return int(value)


def askinteger(title: str, prompt: str, initialvalue=0, parent=None,
               **kw) -> Optional[int]:
    result = _ask_number(title, prompt, initialvalue, parent, is_float=False)
    if result is None:
        return None
    minvalue, maxvalue = kw.get("minvalue"), kw.get("maxvalue")
    if (minvalue is not None and result < minvalue) or \
            (maxvalue is not None and result > maxvalue):
        raise TclError(f"integer out of range: {result}")
    return result


def askfloat(title: str, prompt: str, initialvalue=0.0, parent=None,
             **kw) -> Optional[float]:
    result = _ask_number(title, prompt, initialvalue, parent, is_float=True)
    if result is None:
        return None
    minvalue, maxvalue = kw.get("minvalue"), kw.get("maxvalue")
    if (minvalue is not None and result < minvalue) or \
            (maxvalue is not None and result > maxvalue):
        raise TclError(f"float out of range: {result}")
    return result
