"""Tkinter-compatible widgets implemented on native wxPython controls.

Every widget subclasses :class:`framework.tkinter.core.BaseWidget` and owns
exactly one wx control. Options unsupported by wx are rejected with
TclError so silent misbehaviour cannot occur.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

import re

import wx

from framework.backend.application import get_application
from framework.backend.layout import pad_border_flags, pad_total
from framework.backend.timers import after as _after
from framework.backend.timers import after_cancel as _after_cancel
from framework.common import TclError, parse_event_sequence, validate_relief
from framework.tkinter.constants import (
    BOTH, BOTTOM, DISABLED, HORIZONTAL, LEFT, NORMAL, RIGHT, TOP, VERTICAL,
)
from framework.tkinter.core import BaseWidget, Misc, Tk, Toplevel, _to_wx_color
from framework.tkinter.fonts import to_wx_font
from framework.tkinter.images import BitmapImage, PhotoImage


def _dip(window, value: int) -> int:
    try:
        return int(window.FromDIP(int(value)))
    except Exception:
        return int(value)


def _warn(message: str) -> None:
    from framework.tkinter.core import _warn as core_warn
    core_warn(message)


def _border_warn(widget, subject: str) -> None:
    if not getattr(widget, "_border_notice_shown", False):
        widget._border_notice_shown = True
        _warn(f"{subject} on {type(widget).__name__} is approximated by native wx borders")


_BORDER_STYLE_FLAGS = {
    "flat": wx.BORDER_NONE,
    "solid": wx.BORDER_SIMPLE,
    "raised": wx.BORDER_RAISED,
    "sunken": wx.BORDER_SUNKEN,
    "groove": wx.BORDER_SUNKEN,
    "ridge": wx.BORDER_RAISED,
}


class _PanelBorderMixin:
    """Tk bd/borderwidth/relief support for wx.Panel-based widgets.

    wx border styles are fixed at creation, so the options are captured from
    the constructor; later changes warn (once) instead of silently doing
    nothing or crashing.
    """

    _border_warned = False

    def _capture_border_options(self, cnf, kw) -> None:
        merged = dict(cnf or {})
        merged.update(kw)
        self._border_options = {
            key: merged[key] for key in ("bd", "borderwidth", "relief")
            if key in merged
        }

    def _border_style_flags(self) -> int:
        options = getattr(self, "_border_options", {})
        bd = options.get("bd", options.get("borderwidth", 0))
        relief = options.get("relief", "flat")
        try:
            relief = str(relief).lower()
            if relief not in _BORDER_STYLE_FLAGS:
                raise TclError(f"bad relief {relief!r}")
            bd = int(bd or 0)
        except (TypeError, ValueError):
            raise TclError(f"bad borderwidth {options.get('bd')!r}") from None
        if relief in ("groove", "ridge"):
            _border_warn(self, relief)
        if relief == "flat" or bd == 0:
            return 0
        return _BORDER_STYLE_FLAGS[relief]

    def _set_bd(self, value) -> None:
        options = getattr(self, "_border_options", {})
        try:
            value = int(value or 0)
        except (TypeError, ValueError):
            raise TclError(f"bad borderwidth {value!r}") from None
        current = options.get("bd", options.get("borderwidth", 0))
        options["bd"] = value
        if getattr(self, "_wx", None) is not None and current != value:
            self._warn_if_border_change()

    _set_borderwidth = _set_bd

    def _warn_if_border_change(self) -> None:
        if getattr(self, "_wx", None) is not None and not getattr(self, "_border_warned", False):
            self._border_warned = True
            _warn(
                "bd/borderwidth/relief are applied only at widget creation "
                "(wx border styles are fixed); recreate the widget to change them"
            )

    def _set_relief(self, value) -> None:
        validate_relief(value)
        self._border_options = getattr(self, "_border_options", {})
        if "relief" in self._border_options and self._border_options["relief"] == value:
            self._options["relief"] = value
            return
        self._border_options["relief"] = value
        self._options["relief"] = value
        if getattr(self, "_wx", None) is not None:
            self._warn_if_border_change()


class Frame(_PanelBorderMixin, BaseWidget):
    """A container panel: ``wx.Panel`` underneath."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        self._capture_border_options(cnf, kw)
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Panel(parent, style=self._border_style_flags())
        self._wx.SetBackgroundColour(parent.GetBackgroundColour())

    @property
    def content_window(self) -> wx.Window:
        return self._wx

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        self._apply_min_size()

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._apply_min_size()

    def _set_padding(self, value) -> None:
        from framework.backend.controls import from_dip
        self._options["padding"] = int(value)
        self._padding_px = from_dip(self._wx, int(value))
        if getattr(self, "_pack_manager", None) is not None:
            self._pack_manager.apply()
        elif getattr(self, "_grid_manager", None) is not None:
            self._grid_manager.apply()

    def _apply_min_size(self) -> None:
        width = self._options.get("width")
        height = self._options.get("height")
        if width is not None or height is not None:
            current = self._wx.GetMinSize()
            if width is not None:
                current.width = _dip(self._wx, width)
            if height is not None:
                current.height = _dip(self._wx, height)
            self._wx.SetMinSize(current)
            self._relayout()


class _LabelWindow(wx.Panel):
    """Custom label window: paints text and an image with Tk semantics.

    wx.StaticText cannot display images, so Label uses this custom window;
    it implements compound layout, word wrap, justification and anchoring.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self._wrap_width = 0
        self._h_align = wx.ALIGN_CENTER_HORIZONTAL
        self._v_align = wx.ALIGN_CENTER_VERTICAL
        self._bitmap = None
        self._compound = "none"
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def SetLabel(self, value: str) -> None:
        wx.Window.SetLabel(self, str(value))
        self.InvalidateBestSize()
        self.Refresh()

    def AcceptsFocus(self) -> bool:
        return False

    def AcceptsFocusFromKeyboard(self) -> bool:
        return False

    def SetWrap(self, width: int) -> None:
        self._wrap_width = int(width)
        self.InvalidateBestSize()
        self.Refresh()

    def SetJustify(self, flag: int) -> None:
        self._h_align = flag
        self.Refresh()

    def SetVerticalAlign(self, flag: int) -> None:
        self._v_align = flag
        self.Refresh()

    def SetCompound(self, value: str) -> None:
        self._compound = value
        self.InvalidateBestSize()
        self.Refresh()

    def SetImageBitmap(self, bitmap) -> None:
        self._bitmap = bitmap
        self.InvalidateBestSize()
        self.Refresh()

    def _label_text(self) -> str:
        return wx.Window.GetLabel(self) or ""

    def DoGetBestSize(self) -> wx.Size:
        return self._compute_best_size()

    def _compute_best_size(self) -> wx.Size:
        dc = wx.ClientDC(self)
        dc.SetFont(self.GetFont())
        lines = self._wrapped_lines(dc, self._wrap_width)
        text_w = max((dc.GetTextExtent(line)[0] for line in lines), default=0)
        text_h = sum(dc.GetTextExtent(line)[1] for line in lines) \
            if lines else 0
        img_w = img_h = 0
        if self._bitmap is not None:
            img_w, img_h = self._bitmap.GetWidth(), self._bitmap.GetHeight()
        if self._bitmap is not None and self._compound == "none":
            return wx.Size(max(1, img_w), max(1, img_h))
        if self._compound in ("left", "right"):
            best = wx.Size(img_w + text_w + 8, max(img_h, text_h))
        elif self._compound in ("top", "bottom"):
            best = wx.Size(max(img_w, text_w), img_h + text_h + 4)
        else:
            best = wx.Size(max(text_w, img_w) + 8, max(text_h, img_h))
        return wx.Size(max(best.width, 1), max(best.height, 1))

    def _wrapped_lines(self, dc, limit=None) -> list:
        text = self._label_text()
        if not text:
            return []
        if limit is None:
            limit = self._wrap_width
        if not limit or limit <= 0:
            return text.split("\n")
        lines = []
        for paragraph in text.split("\n"):
            words = paragraph.split(" ")
            current = ""
            for word in words:
                candidate = f"{current} {word}".strip()
                if current and dc.GetTextExtent(candidate)[0] > limit:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        return lines

    def _on_paint(self, event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        dc.SetFont(self.GetFont())
        dc.SetTextForeground(self.GetForegroundColour())
        client = self.GetClientSize()
        lines = self._wrapped_lines(dc, self._wrap_width or client.width)
        line_height = max(1, dc.GetCharHeight())
        text_h = line_height * len(lines)
        text_w = max((dc.GetTextExtent(line)[0] for line in lines), default=0)
        img_w = img_h = 0
        if self._bitmap is not None:
            img_w, img_h = self._bitmap.GetWidth(), self._bitmap.GetHeight()

        if self._h_align == wx.ALIGN_RIGHT:
            base_x = client.width - max(text_w, img_w)
        elif self._h_align == wx.ALIGN_LEFT:
            base_x = 0
        else:
            base_x = (client.width - max(text_w, img_w)) // 2
        if self._v_align == wx.ALIGN_TOP:
            base_y = 0
        elif self._v_align == wx.ALIGN_BOTTOM:
            base_y = client.height - max(text_h, img_h)
        else:
            base_y = (client.height - max(text_h, img_h)) // 2

        if self._bitmap is not None:
            if self._compound in ("left", "right"):
                img_x = base_x if self._compound == "left" \
                    else client.width - img_w - base_x
                self._paint_image(dc, img_x, (client.height - img_h) // 2)
                text_x = (base_x + img_w + 4) if self._compound == "left" \
                    else base_x
                if text_x + text_w > client.width or self._compound == "right":
                    text_x = max(0, text_x)
                self._paint_text(dc, lines, line_height, text_x, base_y)
            elif self._compound in ("top", "bottom"):
                img_y = base_y if self._compound == "top" \
                    else client.height - img_h - base_y
                self._paint_image(dc, (client.width - img_w) // 2, img_y)
                text_y = (base_y + img_h + 2) if self._compound == "top" \
                    else base_y
                self._paint_text(dc, lines, line_height, base_x, text_y)
            elif self._compound == "center":
                self._paint_image(dc, (client.width - img_w) // 2,
                                  (client.height - img_h) // 2)
            else:
                self._paint_image(dc, (client.width - img_w) // 2,
                                  (client.height - img_h) // 2)
        else:
            self._paint_text(dc, lines, line_height, base_x, base_y)

    def _paint_image(self, dc, x: int, y: int) -> None:
        if self._bitmap is not None:
            dc.DrawBitmap(self._bitmap, int(x), int(y), True)

    def _paint_text(self, dc, lines, line_height: int, x: int, y: int) -> None:
        for offset, line in enumerate(lines):
            line_w = dc.GetTextExtent(line)[0]
            if self._h_align == wx.ALIGN_RIGHT:
                draw_x = x - (text_w_diff := (max((dc.GetTextExtent(l)[0] for l in lines), default=0) - line_w))
            else:
                draw_x = x
            dc.DrawText(line, int(draw_x), int(y + offset * line_height))


class Label(BaseWidget):
    """Tk-compatible Label: text/image/compound on a custom paint window."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._image = None
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = _LabelWindow(parent)

    def _set_text(self, value) -> None:
        self._options["text"] = str(value)
        self._wx.SetLabel(str(value))
        self._refresh_label_size()

    def _refresh_label_size(self) -> None:
        if "width" in self._options or "height" in self._options:
            self._apply_char_size()
            return
        try:
            self._wx.SetMinSize(self._wx._compute_best_size())
        except Exception:
            pass
        self._relayout()

    def _get_text(self) -> str:
        return self._options.get("text", "")

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a Variable (StringVar etc.)")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        self._options["textvariable"] = var
        self._set_text(var.get())

    def variable_changed(self, var) -> None:
        if "text" in self._variable_bindings and self._variable_bindings["text"] is var:
            self._set_text(var.get())

    def _set_image(self, image) -> None:
        if image is not None and not isinstance(image, (PhotoImage, BitmapImage)):
            raise TclError("image must be a PhotoImage or BitmapImage")
        self._options["image"] = image
        self._image = image
        self._wx.SetImageBitmap(image.scaled_bitmap(1.0) if image is not None else None)
        self._refresh_label_size()

    def _set_compound(self, value) -> None:
        if value not in ("none", "left", "right", "top", "bottom", "center"):
            raise TclError(f"bad compound {value!r}")
        self._options["compound"] = value
        self._wx.SetCompound(value)
        self._refresh_label_size()

    def _set_wraplength(self, value) -> None:
        self._options["wraplength"] = int(value)
        self._wx.SetWrap(_dip(self._wx, int(value)))
        self._refresh_label_size()

    def _set_justify(self, value) -> None:
        value = str(value).lower()
        if value not in ("left", "center", "right"):
            raise TclError(f"bad justify {value!r}")
        self._options["justify"] = value
        self._wx.SetJustify({"left": wx.ALIGN_LEFT, "center": wx.ALIGN_CENTER_HORIZONTAL,
                             "right": wx.ALIGN_RIGHT}[value])
        self._refresh_label_size()

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        self._apply_char_size()

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._apply_char_size()

    def _set_anchor(self, value) -> None:
        from framework.common import anchor_semantics
        value = str(value).lower()
        anchor_semantics(value)
        self._options["anchor"] = value
        self._wx.SetVerticalAlign(
            wx.ALIGN_TOP if "n" in value else
            wx.ALIGN_BOTTOM if "s" in value else wx.ALIGN_CENTER_VERTICAL)
        self._relayout()

    def _apply_char_size(self) -> None:
        width = self._options.get("width")
        height = self._options.get("height")
        if width is None and height is None:
            return
        font = self._wx.GetFont()
        char_w = max(1, font.GetPixelSize().x)
        line_h = max(1, font.GetPixelSize().y)
        min_size = self._wx.GetMinSize()
        if width is not None:
            min_size.width = int(width * char_w)
        if height is not None:
            min_size.height = int(height * line_h)
        self._wx.SetMinSize(min_size)
        self._relayout()


class Message(Label):
    """``wx.StaticText`` with wrapping (Tk Message widget)."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        Label.__init__(self, master)
        options = dict(cnf or {})
        options.update(kw)
        options.setdefault("wraplength", 300)
        self.configure(options)

    def _set_aspect(self, value) -> None:
        self._options["aspect"] = int(value)


class Button(BaseWidget):
    """``wx.Button``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Button(parent, label="")
        self._wx.Bind(wx.EVT_BUTTON, self._on_button)

    def _on_button(self, event) -> None:
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def invoke(self) -> None:
        command = self._options.get("command")
        if command is not None:
            command()

    def _set_text(self, value) -> None:
        self._options["text"] = str(value)
        self._wx.SetLabel(str(value))
        self._relayout()

    def _get_text(self) -> str:
        return self._options.get("text", "")

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "disabled", "active"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")

    def _set_default(self, value) -> None:
        if value == "active":
            self._wx.SetDefault()

    def _set_underline(self, value) -> None:
        self._options["underline"] = int(value)
        label = self._options.get("text", "")
        index = int(value)
        if 0 <= index < len(label):
            self._wx.SetLabelMarkup(self._markup_underline(label, index))

    @staticmethod
    def _markup_underline(label: str, index: int) -> str:
        before, char, rest = label[:index], label[index], label[index + 1:]
        return f"{before}<u>{char}</u>{rest}"

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        self._apply_char_size()

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._apply_char_size()

    def _apply_char_size(self) -> None:
        width = self._options.get("width")
        height = self._options.get("height")
        if width is None and height is None:
            return
        font = self._wx.GetFont()
        char_w = max(1, font.GetPixelSize().x)
        line_h = max(1, font.GetPixelSize().y)
        min_size = self._wx.GetMinSize()
        if width is not None:
            min_size.width = int(width * char_w) + _dip(self._wx, 24)
        if height is not None:
            min_size.height = int(height * line_h) + _dip(self._wx, 8)
        self._wx.SetMinSize(min_size)
        self._relayout()

    def _set_relief(self, value) -> None:
        validate_relief(value)
        self._options["relief"] = value

    def _set_image(self, image) -> None:
        if image is not None and not isinstance(image, PhotoImage):
            raise TclError("image must be a PhotoImage")
        self._options["image"] = image
        if image is not None:
            self._wx.SetBitmap(image.scaled_bitmap(1.0))
            self._relayout()


class Entry(BaseWidget):
    """Single-line ``wx.TextCtrl``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.TextCtrl(parent)
        self._wx.Bind(wx.EVT_TEXT, self._on_text)

    def _on_text(self, event) -> None:
        if self._syncing:
            return
        var = self._variable_bindings.get("text")
        if var is not None:
            var.set(self._wx.GetValue())
        event.Skip()

    # -- Tk text API ----------------------------------------------------------

    def get(self, first: int = 0, last: str = "end") -> str:
        value = self._wx.GetValue()
        if last == "end" or last is None:
            return value[int(first):]
        return value[int(first):int(last)]

    def insert(self, index, text: str) -> None:
        index = int(index) if index != "end" else len(self._wx.GetValue())
        value = self._wx.GetValue()
        self._wx.ChangeValue(value[:index] + str(text) + value[index:])
        self._after_text_edit()

    def delete(self, first, last=None) -> None:
        value = self._wx.GetValue()
        first = int(first)
        last = len(value) if last in (None, "end") else int(last)
        self._wx.ChangeValue(value[:first] + value[last:])
        self._after_text_edit()

    def _after_text_edit(self) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not self._syncing:
            var.set(self._wx.GetValue())
        if self._bridge is not None:
            self._bridge.generate("<<Modified>>")

    def icursor(self, index) -> None:
        try:
            self._wx.SetInsertionPoint(int(index))
        except (TypeError, ValueError):
            self._wx.SetInsertionPointEnd()

    def index(self, index) -> int:
        if index == "end":
            return len(self._wx.GetValue())
        return int(index)

    def selection_present(self) -> bool:
        return bool(self._wx.HasSelection())

    def xview(self, args=None, *extra):
        if args is None or (isinstance(args, str) and args == ""):
            fraction = 0.0
            try:
                length = max(1, self._wx.GetLastPosition())
                pos = self._wx.GetInsertionPoint()
                fraction = min(1.0, pos / length)
            except Exception:
                pass
            return (fraction, min(1.0, fraction + 0.5))
        try:
            if isinstance(args, str):
                if args == "moveto":
                    length = max(1, self._wx.GetLastPosition())
                    self._wx.ShowPosition(int(float(extra[0]) * length))
                elif args == "scroll":
                    self._wx.ShowPosition(max(0, self._wx.GetInsertionPoint()
                                              + int(float(extra[1]))))
            else:
                self._wx.ShowPosition(int(args))
        except Exception:
            pass
        return None

    def selection_range(self) -> Tuple[int, int]:
        return (self._wx.GetSelection()[0], self._wx.GetSelection()[1])

    def selection_clear(self) -> None:
        self._wx.SetSelection(0, 0)

    def selection_from(self, index) -> None:
        self._wx.SetInsertionPoint(int(index))

    def selection_to(self, index) -> None:
        start = self._wx.GetInsertionPoint()
        self._wx.SetSelection(start, int(index))

    def select_range(self, start: int, end: int) -> None:
        self._wx.SetSelection(int(start), int(end))

    # -- options --------------------------------------------------------------

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a Variable")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        self._options["textvariable"] = var
        self._syncing = True
        try:
            self._wx.ChangeValue(str(var.get()))
        finally:
            self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.ChangeValue(str(var.get()))
            finally:
                self._syncing = False

    def _set_show(self, value) -> None:
        self._options["show"] = value
        style = self._wx.GetWindowStyle()
        if value:
            self._wx.SetWindowStyle(style | wx.TE_PASSWORD)
        else:
            self._wx.SetWindowStyle(style & ~wx.TE_PASSWORD)

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "disabled", "readonly"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        style = self._wx.GetWindowStyle()
        if value == "readonly":
            self._wx.SetWindowStyle(style | wx.TE_READONLY)
            self._wx.Enable(True)
        else:
            self._wx.SetWindowStyle(style & ~wx.TE_READONLY)
            self._wx.Enable(value == "normal")

    def _set_justify(self, value) -> None:
        value = str(value).lower()
        if value not in ("left", "center", "right"):
            raise TclError(f"bad justify {value!r}")
        self._options["justify"] = value
        self._wx.SetMargins(0, 0)
        if value != "left":
            self._wx.SetWindowStyle(self._wx.GetWindowStyle() | wx.TE_RIGHT
                                    if value == "right" else self._wx.GetWindowStyle())

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        font = self._wx.GetFont()
        char_w = max(1, font.GetPixelSize().x)
        min_size = self._wx.GetMinSize()
        min_size.width = int(value) * char_w + _dip(self._wx, 12)
        self._wx.SetMinSize(min_size)
        self._relayout()


class Text(BaseWidget):
    """Multiline ``wx.TextCtrl`` with Tk index conventions."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._tags = {}
        self._marks = {}
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.TextCtrl(parent, style=wx.TE_MULTILINE)
        self._wx.Bind(wx.EVT_TEXT, self._on_text)

    def _on_text(self, event) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not getattr(self, "_syncing", False):
            var.set(self._wx.GetValue())
        event.Skip()

    # -- Tk index handling ------------------------------------------------------

    def _resolve_index(self, index: str) -> Tuple[int, int]:
        """Convert a Tk ``line.col`` index to a wx position."""
        value = self._wx.GetValue()
        if index == "end":
            return len(value), len(value)
        if index == "insert":
            pos = self._wx.GetInsertionPoint()
            return pos, pos
        try:
            line_s, col_s = str(index).split(".", 1)
            line = int(line_s) - 1
        except ValueError:
            raise TclError(f"bad text index {index!r}: expected 'line.col'") from None
        if line < 0:
            line = 0
        lines = value.split("\n")
        if line >= len(lines):
            return len(value), len(value)
        if col_s == "end":
            col = len(lines[line])
        else:
            try:
                col = int(col_s)
            except ValueError:
                raise TclError(f"bad text column in index {index!r}") from None
        pos = sum(len(l) + 1 for l in lines[:line]) + min(col, len(lines[line]))
        return pos, pos

    def insert(self, index, text: str) -> None:
        pos, _ = self._resolve_index(index)
        value = self._wx.GetValue()
        self._wx.ChangeValue(value[:pos] + str(text) + value[pos:])
        self._wx.SetInsertionPoint(pos + len(str(text)))

    def get(self, index1: str = "1.0", index2: Optional[str] = None) -> str:
        start, _ = self._resolve_index(index1)
        if index2 is None:
            end = start + 1
            value = self._wx.GetValue()
            return value[start:min(end, len(value))]
        end, _ = self._resolve_index(index2)
        return self._wx.GetValue()[start:end]

    def delete(self, index1: str = "1.0", index2: Optional[str] = None) -> None:
        start, _ = self._resolve_index(index1)
        value = self._wx.GetValue()
        if index2 is None:
            end = start + 1
        else:
            end, _ = self._resolve_index(index2)
        self._wx.ChangeValue(value[:start] + value[end:])

    def replace(self, index1: str, index2: str, text: str) -> None:
        self.delete(index1, index2)
        self.insert(index1, text)

    def mark_set(self, mark: str, index: str) -> None:
        if mark == "insert":
            pos, _ = self._resolve_index(index)
            self._wx.SetInsertionPoint(pos)

    def index(self, index: str) -> str:
        pos, _ = self._resolve_index(index)
        return self._pos_to_index(pos)

    def _pos_to_index(self, pos: int) -> str:
        value = self._wx.GetValue()[:pos]
        line = value.count("\n")
        col = pos - (value.rfind("\n") + 1)
        return f"{line + 1}.{col}"

    def see(self, index: str) -> None:
        pos, _ = self._resolve_index(index)
        self._wx.ShowPosition(pos)

    def yview(self, *args):
        if not args:
            return self._yview_fraction()
        if args[0] == "moveto":
            fraction = float(args[1])
            lines = self._wx.GetNumberOfLines()
            self._wx.ScrollLines(int(fraction * lines) - self._wx.GetScrollPos(wx.VERTICAL))
            return None
        if args[0] == "scroll":
            units = int(args[2])
            direction = 1 if args[1] in (1, "1") else -1
            if str(args[1]) in ("units", "-1", "1"):
                self._wx.ScrollLines(direction * units)
            else:
                self._wx.ScrollPages(direction * units)
            return None
        return None

    def _yview_fraction(self):
        ctrl = self._wx
        lines = ctrl.GetNumberOfLines()
        pos = ctrl.GetScrollPos(wx.VERTICAL)
        page = max(1, min(ctrl.GetScrollThumb(wx.VERTICAL) or 1, max(1, lines)))
        low = min(1.0, pos / max(1, lines - 1)) if lines > 1 else 0.0
        high = min(1.0, (pos + page) / max(1, lines)) if lines else 1.0
        return (low, high)

    def yview_pickplace(self, index: str) -> None:
        self.see(index)

    def xview(self, *args):
        if not args:
            return (0.0, 1.0)
        return None

    def compare(self, index1: str, op: str, index2: str) -> bool:
        left, _ = self._resolve_index(index1)
        right, _ = self._resolve_index(index2)
        operations = {
            "<": left < right, "<=": left <= right, "==": left == right,
            ">=": left >= right, ">": left > right, "!=": left != right,
        }
        if op not in operations:
            raise TclError(f"bad comparison operator {op!r}")
        return operations[op]

    def count(self, index1: str, index2: str, *args) -> int:
        start, _ = self._resolve_index(index1)
        end, _ = self._resolve_index(index2)
        return max(0, end - start)

    def dlineinfo(self, index: str) -> None:
        return None

    def edit_undo(self) -> None:
        if getattr(self._wx, "CanUndo", None) and self._wx.CanUndo():
            self._wx.Undo()

    def edit_redo(self) -> None:
        if getattr(self._wx, "CanRedo", None) and self._wx.CanRedo():
            self._wx.Redo()

    def edit_reset(self) -> None:
        pass

    def edit_modified(self, flag=None):
        if flag is None:
            return self._wx.IsModified()
        if flag:
            self._wx.MarkDirty()
        else:
            self._wx.DiscardEdits()
        return None

    # -- text tags ---------------------------------------------------------------

    def tag_add(self, name: str, index1: str, index2: Optional[str] = None) -> None:
        start, _ = self._resolve_index(index1)
        if index2 is None:
            end = start + 1
        else:
            end, _ = self._resolve_index(index2)
        tag = self._tags.setdefault(str(name), {"ranges": [], "options": {}})
        tag["ranges"].append((start, end))
        self._apply_tag(tag, start, end)

    def tag_delete(self, *names) -> None:
        for name in names:
            tag = self._tags.pop(str(name), None)
            if tag is not None:
                for start, end in tag["ranges"]:
                    self._apply_tag(wx.TextAttr(), start, end)

    def tag_names(self) -> tuple:
        return tuple(self._tags)

    def tag_config(self, name: str, cnf: Optional[dict] = None, **kw) -> None:
        tag = self._tags.setdefault(str(name), {"ranges": [], "options": {}})
        tag["options"].update(dict(cnf or {}))
        tag["options"].update(kw)
        for start, end in tag["ranges"]:
            self._apply_tag(tag, start, end)

    tag_configure = tag_config

    def tag_cget(self, name: str, option: str):
        tag = self._tags.get(str(name))
        if tag is None:
            raise TclError(f"unknown tag {name!r}")
        key = option.lstrip("-")
        if key not in tag["options"]:
            raise TclError(f"unknown option {option!r} for tag {name!r}")
        return tag["options"][key]

    def tag_bind(self, name: str, sequence: str, func, add: str = "+") -> None:
        tag = self._tags.setdefault(str(name), {"ranges": [], "options": {},
                                                "bindings": {}})
        bindings = tag.setdefault("bindings", {})
        handlers = bindings.setdefault(sequence, [])
        if add != "+" or not handlers:
            handlers.clear()
        handlers.append(func)
        if not hasattr(self, "_tag_click_bound"):
            self._tag_click_bound = True
            self._wx.Bind(wx.EVT_LEFT_DOWN, self._on_tag_click)

    def tag_unbind(self, name: str, sequence: str, funcid=None) -> None:
        tag = self._tags.get(str(name))
        if tag is not None:
            tag.get("bindings", {}).pop(sequence, None)

    def _on_tag_click(self, event) -> None:
        position = self._wx.PositionToXY(self._wx.HitTestPos(event.GetPosition())[0])
        if position is None:
            event.Skip()
            return
        click_index = self._resolve_index(f"{position[1] + 1}.{position[0]}")[0]
        for tag in self._tags.values():
            bindings = tag.get("bindings", {})
            for sequence, handlers in list(bindings.items()):
                if any(start <= click_index < end for start, end in tag["ranges"]):
                    spec = parse_event_sequence(sequence)
                    from framework.tkinter.events import Event
                    tk_event = Event(widget=self, type="ButtonPress", x=event.GetPosition().x,
                                     y=event.GetPosition().y, num=1)
                    for handler in list(handlers):
                        handler(tk_event)
        event.Skip()

    def _apply_tag(self, tag, start: int, end: int) -> None:
        if end <= start:
            return
        options = tag.get("options", {})
        attr = wx.TextAttr()
        if "foreground" in options or "fg" in options:
            try:
                from framework.tkinter.core import _to_wx_color
                attr.SetTextColour(_to_wx_color(options.get("foreground", options.get("fg"))))
            except TclError:
                pass
        if "background" in options or "bg" in options:
            try:
                from framework.tkinter.core import _to_wx_color
                attr.setBackgroundColour = attr.SetBackgroundColour
                attr.SetBackgroundColour(_to_wx_color(options.get("background", options.get("bg"))))
            except TclError:
                pass
        font_spec = options.get("font")
        if font_spec is not None:
            from framework.tkinter.fonts import to_wx_font
            attr.SetFont(to_wx_font(font_spec))
        else:
            font = self._wx.GetFont()
            changed = False
            if options.get("weight") == "bold" or "bold" in str(options.get("font", "")):
                font.SetWeight(wx.FONTWEIGHT_BOLD)
                changed = True
            if options.get("slant") in ("italic", "oblique"):
                font.SetStyle(wx.FONTSTYLE_ITALIC)
                changed = True
            if options.get("underline") in (True, 1):
                font.SetUnderlined(True)
                changed = True
            if changed:
                attr.SetFont(font)
        self._wx.SetStyle(start, end, attr)

    # -- text search ---------------------------------------------------------------

    def search(self, pattern, index: str = "1.0", stopindex=None,
               forwards=True, backwards=False, exact=True, regexp=False,
               nocase=False, count=None, *args):
        value = self._wx.GetValue()
        start, _ = self._resolve_index(index)
        limit = len(value)
        if stopindex is not None:
            limit, _ = self._resolve_index(stopindex)
        if backwards:
            scan_range = range(min(start, limit) - 1, -1, -1)
        else:
            scan_range = range(start, limit)
        if regexp:
            flags = re.IGNORECASE if nocase else 0
            try:
                matcher = re.compile(str(pattern), flags)
            except re.error as exc:
                raise TclError(f"bad search pattern {pattern!r}: {exc}") from None
            for pos in scan_range:
                match = matcher.match(value, pos)
                if match is not None:
                    if count is not None and hasattr(count, "set"):
                        count.set(match.end() - match.start())
                    return self._pos_to_index(pos)
            return ""
        haystack = value.lower() if nocase else value
        needle = str(pattern).lower() if nocase else str(pattern)
        if not needle:
            return ""
        if backwards:
            position = haystack.rfind(needle, 0, min(start, limit))
        else:
            position = haystack.find(needle, start, limit)
        if position < 0:
            return ""
        if count is not None and hasattr(count, "set"):
            count.set(len(needle))
        return self._pos_to_index(position)

    def mark_unset(self, mark: str) -> None:
        if mark != "insert":
            self._marks.pop(str(mark), None)

    def mark_names(self) -> tuple:
        return tuple(self._marks) + ("insert",)

    def selection_range(self):
        start = self._wx.GetSelectionStart()
        end = self._wx.GetSelectionEnd()
        if start >= end:
            return None
        return (self._pos_to_index(start), self._pos_to_index(end))

    def selection_clear(self) -> None:
        self._wx.SetInsertionPoint(self._wx.GetInsertionPoint())

    def image_create(self, index: str, **kw):
        raise TclError("Text.image_create is not supported (wx.TextCtrl cannot "
                       "embed images); use Canvas or a WebView instead")

    def window_create(self, index: str, **kw):
        raise TclError("Text.window_create is not supported (wx.TextCtrl cannot "
                       "embed widgets); use a two-frame layout instead")

    # -- options --------------------------------------------------------------

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a Variable")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        self._options["textvariable"] = var
        self._syncing = True
        try:
            self._wx.ChangeValue(str(var.get()))
        finally:
            self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.ChangeValue(str(var.get()))
            finally:
                self._syncing = False

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        self._apply_char_size()

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._apply_char_size()

    def _apply_char_size(self) -> None:
        width = self._options.get("width")
        height = self._options.get("height")
        if width is None and height is None:
            return
        font = self._wx.GetFont()
        char_w = max(1, font.GetPixelSize().x)
        line_h = max(1, font.GetPixelSize().y)
        min_size = self._wx.GetMinSize()
        if width is not None:
            min_size.width = int(width) * char_w + _dip(self._wx, 12)
        if height is not None:
            min_size.height = int(height) * line_h + _dip(self._wx, 6)
        self._wx.SetMinSize(min_size)
        self._relayout()

    def _set_wrap(self, value) -> None:
        value = str(value).lower()
        if value not in ("none", "char", "word"):
            raise TclError(f"bad wrap {value!r}")
        self._options["wrap"] = value
        style = self._wx.GetWindowStyle()
        style &= ~(wx.TE_NO_VSCROLL | wx.TE_WORDWRAP)
        if value == "none":
            style |= wx.TE_DONTWRAP
        self._wx.SetWindowStyle(style)

    def _set_yscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("yscrollcommand must be callable")
        self._options["yscrollcommand"] = value

    def _set_xscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("xscrollcommand must be callable")
        self._options["xscrollcommand"] = value


class Checkbutton(BaseWidget):
    """``wx.CheckBox``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.CheckBox(parent, label="")
        self._wx.Bind(wx.EVT_CHECKBOX, self._on_toggle)

    def _on_toggle(self, event) -> None:
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def invoke(self) -> None:
        self._wx.SetValue(not self._wx.GetValue())
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()

    def select(self) -> None:
        self._wx.SetValue(True)
        self._push_to_variable()

    def deselect(self) -> None:
        self._wx.SetValue(False)
        self._push_to_variable()

    def toggle(self) -> None:
        self.invoke()

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("value")
        if var is not None and not self._syncing:
            checked = self._wx.GetValue()
            var.set(self._options.get("onvalue", 1) if checked
                    else self._options.get("offvalue", 0))

    def _set_text(self, value) -> None:
        self._options["text"] = str(value)
        self._wx.SetLabel(str(value))
        self._relayout()

    def _set_variable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("value", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("variable must be a Variable")
        self._variable_bindings["value"] = var
        var._register_observer(self)
        self._options["variable"] = var
        self._sync_from_variable()

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("value") is var:
            self._sync_from_variable()

    def _sync_from_variable(self) -> None:
        var = self._variable_bindings.get("value")
        if var is None:
            return
        self._syncing = True
        try:
            value = var.get()
            on = self._options.get("onvalue", 1)
            self._wx.SetValue(value == on or value is True)
        finally:
            self._syncing = False

    def _set_onvalue(self, value) -> None:
        self._options["onvalue"] = value
        self._sync_from_variable()

    def _set_offvalue(self, value) -> None:
        self._options["offvalue"] = value
        self._sync_from_variable()

    def _set_indicatoron(self, value) -> None:
        if value not in (0, False):
            raise TclError("indicatoron is only supported with the default value")

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "disabled", "active"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")


class Radiobutton(BaseWidget):
    """``wx.RadioButton``; grouped by a shared Variable."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.RadioButton(parent, label="")
        self._wx.Bind(wx.EVT_RADIOBUTTON, self._on_select)

    def _on_select(self, event) -> None:
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def invoke(self) -> None:
        self._wx.SetValue(True)
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()

    def select(self) -> None:
        self._wx.SetValue(True)
        self._push_to_variable()

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("value")
        if var is not None and not self._syncing and self._wx.GetValue():
            var.set(self._options.get("value", 1))

    def _set_text(self, value) -> None:
        self._options["text"] = str(value)
        self._wx.SetLabel(str(value))
        self._relayout()

    def _set_value(self, value) -> None:
        self._options["value"] = value
        self._sync_from_variable()

    def _set_variable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("value", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("variable must be a Variable")
        self._variable_bindings["value"] = var
        var._register_observer(self)
        self._options["variable"] = var
        self._sync_from_variable()

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("value") is var:
            self._sync_from_variable()

    def _sync_from_variable(self) -> None:
        var = self._variable_bindings.get("value")
        if var is None:
            return
        self._syncing = True
        try:
            self._wx.SetValue(var.get() == self._options.get("value", 1))
        finally:
            self._syncing = False

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "disabled", "active"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")


class Listbox(BaseWidget):
    """``wx.ListBox``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        merged = dict(cnf or {})
        merged.update(kw)
        self._selectmode_at_creation = str(merged.get("selectmode", "single")).lower()
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        style = {"single": wx.LB_SINGLE, "browse": wx.LB_SINGLE,
                 "multiple": wx.LB_MULTIPLE,
                 "extended": wx.LB_EXTENDED}.get(self._selectmode_at_creation,
                                                 wx.LB_SINGLE)
        self._wx = wx.ListBox(parent, choices=[], style=style)
        self._wx.Bind(wx.EVT_LISTBOX, self._on_select)

    def _on_select(self, event) -> None:
        self._fire_virtual("<<ListboxSelect>>")
        command = self._options.get("command") if "command" in self._options else None
        if command is not None:
            command()
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    # -- Tk API ---------------------------------------------------------------

    def _has_multiple_selection(self) -> bool:
        style = self._wx.GetWindowStyle()
        return bool(style & (wx.LB_MULTIPLE | wx.LB_EXTENDED))

    def curselection(self) -> Tuple[int, ...]:
        if self._has_multiple_selection():
            return tuple(self._wx.GetSelections())
        selection = self._wx.GetSelection()
        return () if selection == wx.NOT_FOUND else (selection,)

    def get(self, first: int, last=None):
        items = self._wx.GetItems()
        if last is None:
            return items[int(first)]
        return tuple(items[int(first):int(last) + 1])

    def insert(self, index, *elements) -> None:
        if index == "end":
            for element in elements:
                self._wx.Append(str(element))
        else:
            position = int(index)
            for offset, element in enumerate(elements):
                self._wx.Insert(str(element), position + offset)

    def delete(self, first, last=None) -> None:
        count = self._wx.GetCount()
        first = int(first) if first != "end" else count - 1
        if last is None:
            last = first
        elif last == "end":
            last = count - 1
        else:
            last = int(last)
        for _ in range(last, first - 1, -1):
            if 0 <= _ < self._wx.GetCount():
                self._wx.Delete(_)

    def selection_set(self, first, last=None) -> None:
        last = first if last is None else int(last)
        for index in range(int(first), int(last) + 1):
            self._wx.SetSelection(index)

    def selection_clear(self, first=0, last=None) -> None:
        last = self._wx.GetCount() - 1 if last in (None, "end") else int(last)
        for index in range(int(first), int(last) + 1):
            self._wx.Deselect(index)

    def selection_includes(self, index) -> bool:
        return self._wx.IsSelected(int(index))

    def xview(self, *args):
        if not args:
            return (0.0, 1.0)
        return None

    def yview(self, *args):
        if not args:
            count = max(1, self._wx.GetCount())
            first_visible = 0
            return (first_visible / count, min(1.0, first_visible / count + 0.5))
        if args[0] == "moveto":
            count = max(1, self._wx.GetCount())
            self._wx.SetFirstItem(min(count - 1, int(float(args[1]) * count)))
            return None
        if args[0] == "scroll":
            count = max(1, self._wx.GetCount())
            units = int(args[2])
            current = self._wx.GetSelections()[0] if self._wx.GetSelections() else 0
            direction = 1 if str(args[1]) not in ("-1",) else -1
            self._wx.SetFirstItem(max(0, min(count - 1, current + direction * units)))
            return None
        return None

    def bbox(self, index=None):
        if index is None:
            selection = self.curselection()
            if not selection:
                return ""
            index = selection[0]
        try:
            rect = self._wx.GetItemRect(int(index))
        except Exception:
            return ""
        if rect.width == 0 and rect.height == 0:
            return ""
        return (rect.x, rect.y, rect.width, rect.height)

    def itemcget(self, index, option: str):
        key = option.lstrip("-")
        if key == "text":
            return self.get(int(index))
        if key == "background":
            return None
        raise TclError(f"unknown option {option!r} for listbox item")

    def nearest(self, y: int) -> int:
        count = self._wx.GetCount()
        if not count:
            return -1
        row_height = max(1, self._wx.GetCharHeight() + 2)
        return max(0, min(count - 1, int(y) // row_height))

    def size(self) -> int:
        return self._wx.GetCount()

    def activate(self, index) -> None:
        self._wx.SetSelection(int(index))

    def see(self, index) -> None:
        self._wx.EnsureVisible(int(index))

    def nearest(self, y) -> int:
        return self._wx.HitTest(wx.Point(0, int(y)))

    def yview(self, *args):
        if args and args[0] == "moveto":
            self._wx.ScrollLines(int(float(args[1]) * max(1, self._wx.GetCount())))
            return None
        return (0.0, 1.0)

    # -- options --------------------------------------------------------------

    def _set_selectmode(self, value) -> None:
        value = str(value).lower()
        if value not in ("single", "browse", "multiple", "extended"):
            raise TclError(f"bad selectmode {value!r}")
        self._options["selectmode"] = value
        if value == getattr(self, "_selectmode_at_creation", "single"):
            return
        self._selectmode_at_creation = value
        if getattr(self, "_wx", None) is not None:
            _warn("selectmode is applied only at widget creation on this "
                  "platform; recreate the Listbox to change it")

    def _set_listvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if not isinstance(var, Variable):
            raise TclError("listvariable must be a Variable")
        self._variable_bindings["list"] = var
        var._register_observer(self)
        self._options["listvariable"] = var
        self.variable_changed(var)

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("list") is var:
            value = var.get()
            items = value.split() if isinstance(value, str) else list(value)
            self._wx.Set(items)

    def _set_yscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("yscrollcommand must be callable")
        self._options["yscrollcommand"] = value

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._apply_visible_rows()

    def _apply_visible_rows(self) -> None:
        height = self._options.get("height")
        if height is None:
            return
        font = self._wx.GetFont()
        line_h = max(1, font.GetPixelSize().y) + _dip(self._wx, 2)
        min_size = self._wx.GetMinSize()
        min_size.height = int(height) * line_h
        self._wx.SetMinSize(min_size)
        self._relayout()


class Combobox(BaseWidget):
    """``wx.ComboBox``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.ComboBox(parent)
        self._wx.Bind(wx.EVT_COMBOBOX, self._on_select)
        self._wx.Bind(wx.EVT_TEXT, self._on_text)

    def _on_select(self, event) -> None:
        self._push_to_variable()
        self._fire_virtual("<<ComboboxSelected>>")
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def _on_text(self, event) -> None:
        if not self._syncing:
            self._push_to_variable()
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    # -- Tk API ---------------------------------------------------------------

    def set(self, value) -> None:
        text = str(value)
        items = self._wx.GetItems()
        if text in items:
            self._wx.SetSelection(items.index(text))
        self._wx.SetValue(text)
        self._push_to_variable()

    def get(self) -> str:
        return self._wx.GetValue()

    def current(self, index=None) -> int:
        if index is not None:
            self._wx.SetSelection(int(index))
            return int(index)
        selection = self._wx.GetSelection()
        if selection >= 0:
            return selection
        value = self._wx.GetValue()
        items = self._wx.GetItems()
        return items.index(value) if value in items else -1

    def current_set(self, index: int) -> None:
        self._wx.SetSelection(int(index))

    def values_set(self, values) -> None:
        self._set_values(values)

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not self._syncing:
            var.set(self._wx.GetValue())

    # -- options --------------------------------------------------------------

    def _set_values(self, values) -> None:
        if isinstance(values, str):
            items = values.split()
        else:
            items = [str(v) for v in values]
        self._options["values"] = items
        current = self._wx.GetValue()
        self._wx.Set(items)
        if current:
            self._wx.SetValue(current)

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a Variable")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        self._options["textvariable"] = var
        self._syncing = True
        try:
            self._wx.SetValue(str(var.get()))
        finally:
            self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.SetValue(str(var.get()))
            finally:
                self._syncing = False

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "readonly", "disabled"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")
        if value == "readonly":
            self._wx.SetEditable(False)
        else:
            self._wx.SetEditable(True)

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        font = self._wx.GetFont()
        char_w = max(1, font.GetPixelSize().x)
        min_size = self._wx.GetMinSize()
        min_size.width = int(value) * char_w + _dip(self._wx, 24)
        self._wx.SetMinSize(min_size)
        self._relayout()


class Spinbox(BaseWidget):
    """``wx.SpinCtrl``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.SpinCtrl(parent, min=0, max=100, initial=0)
        self._wx.Bind(wx.EVT_SPINCTRL, self._on_spin)
        self._wx.Bind(wx.EVT_TEXT, self._on_text)

    def _on_spin(self, event) -> None:
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def _on_text(self, event) -> None:
        if not self._syncing:
            self._push_to_variable()
        event.Skip()

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not self._syncing:
            var.set(self._wx.GetValue())

    def get(self):
        return self._wx.GetValue()

    def set(self, value) -> None:
        try:
            self._wx.SetValue(int(value))
        except (TypeError, ValueError):
            raise TclError(f"bad spinbox value {value!r}") from None
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()

    def _set_from(self, value) -> None:
        self._options["from"] = int(value)
        self._wx.SetRange(int(value), self._options.get("to", 100))

    def _set_to(self, value) -> None:
        self._options["to"] = int(value)
        self._wx.SetRange(self._options.get("from", 0), int(value))

    def _set_increment(self, value) -> None:
        self._options["increment"] = value

    def insert(self, index, text: str) -> None:
        value = self._wx.GetValue()
        text = str(text)
        position = len(str(value)) if str(index) == "end" else max(0, int(index))
        merged = f"{value}"[:position] + text + f"{value}"[position:]
        try:
            self._wx.SetValue(int(merged))
        except (TypeError, ValueError):
            raise TclError(f"spinbox value must stay numeric, got {merged!r}") from None

    def delete(self, index1, index2=None) -> None:
        value = str(self._wx.GetValue())
        first = len(value) if str(index1) == "end" else max(0, int(index1))
        last = len(value) if index2 is None or str(index2) == "end" else int(index2)
        merged = value[:first] + value[last:]
        try:
            self._wx.SetValue(int(merged) if merged not in ("", "-") else 0)
        except ValueError:
            raise TclError(f"spinbox value must stay numeric, got {merged!r}") from None

    def index(self, index) -> int:
        if str(index) == "end":
            return len(str(self._wx.GetValue()))
        return int(index)

    def selection_range(self):
        selection = self._wx.GetSelection()
        return (selection[0], selection[1])

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a Variable")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        self._options["textvariable"] = var
        self._syncing = True
        try:
            self._wx.SetValue(int(var.get()))
        finally:
            self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.SetValue(int(var.get()))
            finally:
                self._syncing = False

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        min_size = self._wx.GetMinSize()
        min_size.width = _dip(self._wx, int(value))
        self._wx.SetMinSize(min_size)
        self._relayout()


class Scale(BaseWidget):
    """``wx.Slider``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Slider(parent, value=0, minValue=0, maxValue=100,
                             style=wx.SL_HORIZONTAL)
        self._wx.Bind(wx.EVT_SLIDER, self._on_slide)

    def _on_slide(self, event) -> None:
        command = self._options.get("command")
        if command is not None:
            command(self._wx.GetValue())
        event.Skip()

    def get(self):
        return self._wx.GetValue()

    def set(self, value) -> None:
        self._wx.SetValue(int(value))
        var = self._variable_bindings.get("value")
        if var is not None and not getattr(self, "_syncing", False):
            var.set(int(value))
        command = self._options.get("command")
        if command is not None:
            command(int(value))

    def _set_from(self, value) -> None:
        self._options["from"] = int(value)
        self._wx.SetRange(int(value), self._options.get("to", 100))

    def _set_to(self, value) -> None:
        self._options["to"] = int(value)
        self._wx.SetRange(self._options.get("from", 0), int(value))

    def _set_resolution(self, value) -> None:
        self._options["resolution"] = value

    def _set_orient(self, value) -> None:
        value = str(value).lower()
        if value not in ("horizontal", "vertical"):
            raise TclError(f"bad orient {value!r}")
        self._options["orient"] = value
        style = self._wx.GetWindowStyle() & ~(wx.SL_HORIZONTAL | wx.SL_VERTICAL)
        style |= wx.SL_HORIZONTAL if value == "horizontal" else wx.SL_VERTICAL
        self._wx.SetWindowStyle(style)

    def _set_showvalue(self, value) -> None:
        self._options["showvalue"] = bool(value)
        style = self._wx.GetWindowStyle()
        style &= ~wx.SL_LABELS
        if value:
            style |= wx.SL_LABELS
        self._wx.SetWindowStyle(style)

    def _set_length(self, value) -> None:
        self._options["length"] = int(value)
        min_size = self._wx.GetMinSize()
        if self._options.get("orient", "horizontal") == "horizontal":
            min_size.width = _dip(self._wx, int(value))
        else:
            min_size.height = _dip(self._wx, int(value))
        self._wx.SetMinSize(min_size)
        self._relayout()

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def _set_variable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("value", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("variable must be a Variable")
        self._variable_bindings["value"] = var
        var._register_observer(self)
        self._options["variable"] = var
        self._syncing = True
        try:
            self._wx.SetValue(int(var.get()))
        finally:
            self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("value") is var:
            self._syncing = True
            try:
                self._wx.SetValue(int(var.get()))
            finally:
                self._syncing = False


class Progressbar(BaseWidget):
    """``wx.Gauge`` with Tk start()/stop() pulsing for indeterminate mode."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._pulse_timer = None
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Gauge(parent, range=100)

    def _set_maximum(self, value) -> None:
        self._options["maximum"] = int(value)
        self._wx.SetRange(max(1, int(value)))

    def _set_value(self, value) -> None:
        self._options["value"] = value
        if value in ("start", 0) and self._options.get("mode") == "indeterminate":
            self.start()
            return
        try:
            self._wx.SetValue(int(value))
        except (TypeError, ValueError):
            pass

    def _set_mode(self, value) -> None:
        value = str(value).lower()
        if value not in ("determinate", "indeterminate"):
            raise TclError(f"bad mode {value!r}")
        self._options["mode"] = value
        if value == "indeterminate":
            self._wx.Pulse()

    def _set_orient(self, value) -> None:
        value = str(value).lower()
        if value not in ("horizontal", "vertical"):
            raise TclError(f"bad orient {value!r}")
        self._options["orient"] = value

    def start(self, interval: int = 50) -> None:
        if self._pulse_timer is not None:
            return

        def pulse():
            if self._wx:
                self._wx.Pulse()

        self._pulse_timer = _after(interval, pulse, )
        self._pulse_repeat(interval)

    def _pulse_repeat(self, interval: int) -> None:
        def tick():
            if self._wx is None or not self._wx:
                return
            self._wx.Pulse()
            self._pulse_timer = _after(interval, tick)

        self._pulse_timer = _after(interval, tick)

    def stop(self) -> None:
        if self._pulse_timer is not None:
            _after_cancel(self._pulse_timer)
            self._pulse_timer = None

    def step(self, amount: int = 1) -> None:
        self._wx.SetValue((self._wx.GetValue() + amount) % max(1, self._wx.GetRange()))

    def destroy(self) -> None:
        self.stop()
        BaseWidget.destroy(self)


class Separator(BaseWidget):
    """``wx.StaticLine``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.StaticLine(parent, style=wx.LI_HORIZONTAL)

    def _set_orient(self, value) -> None:
        value = str(value).lower()
        if value not in ("horizontal", "vertical"):
            raise TclError(f"bad orient {value!r}")
        self._options["orient"] = value
        style = wx.LI_HORIZONTAL if value == "horizontal" else wx.LI_VERTICAL
        self._wx.SetWindowStyle(style)


class LabelFrame(BaseWidget):
    """``wx.StaticBox`` + sizer."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Panel(parent)
        self._static_box = wx.StaticBox(self._wx, label="")
        self._content_sizer = wx.StaticBoxSizer(self._static_box, wx.VERTICAL)
        self._wx.SetSizer(self._content_sizer, True)

    @property
    def content_window(self) -> wx.Window:
        return self._static_box

    def reset_content_sizer(self) -> None:
        from framework.backend.layout import clear_sizer_tree
        if getattr(self, "_content_sizer", None) is not None:
            for item in list(self._content_sizer.GetChildren()):
                inner = item.GetSizer() if hasattr(item, "GetSizer") else None
                if inner is not None:
                    clear_sizer_tree(inner)
            self._content_sizer.Clear()

    def set_content_sizer(self, sizer) -> None:
        self._content_sizer.Add(sizer, 1, wx.EXPAND | wx.ALL, _dip(self._wx, 4))
        self._wx.Layout()

    def _set_text(self, value) -> None:
        self._options["text"] = str(value)
        self._static_box.SetLabel(str(value))
        self._relayout()


class Notebook(BaseWidget):
    """``wx.Notebook``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._tab_options: Dict[int, Dict[str, Any]] = {}
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Notebook(parent)
        self._wx.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self._on_page_changed)

    def _on_page_changed(self, event) -> None:
        self._fire_virtual("<<NotebookTabChanged>>")
        page = self._wx.GetCurrentPage()
        if page is not None:
            self._layout_page_tree(page)
        event.Skip()

    @staticmethod
    def _layout_page_tree(window, depth: int = 0) -> None:
        if window is None or depth > 20:
            return
        sizer = window.GetSizer()
        if sizer is not None:
            sizer.Layout()
        for child in window.GetChildren():
            Notebook._layout_page_tree(child, depth + 1)

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    def add(self, child, **kw) -> None:
        if child.master is not self:
            raise TclError("notebook add: child's master must be the notebook")
        text = str(kw.get("text", ""))
        state = str(kw.get("state", "normal")).lower()
        if state not in ("normal", "disabled", "hidden"):
            raise TclError(f"bad tab state {state!r}")
        self._wx.AddPage(child.wx_window, text, select=False)
        if not hasattr(self, "_pages"):
            self._pages = []
        self._pages.append(child)
        self._tab_options[self._wx.GetPageCount() - 1] = {
            "text": text, "state": state, "padding": kw.get("padding"),
            "image": kw.get("image"),
        }
        self._relayout()

    def tab(self, tab_id, option=None, **kw) -> Any:
        index = self._tab_index(tab_id)
        if option is None and not kw:
            return dict(self._tab_options.get(index, {}))
        if "text" in kw:
            text = str(kw["text"])
            self._wx.SetPageText(index, text)
            self._tab_options.setdefault(index, {})["text"] = text
        if option is not None:
            try:
                return self._tab_options.get(index, {})[option.lstrip("-")]
            except KeyError:
                raise TclError(f"unknown tab option {option!r}") from None
        return None

    def select(self, tab_id=None):
        if tab_id is None:
            return self._wx.GetSelection()
        self._wx.SetSelection(self._tab_index(tab_id))
        return None

    def tabs(self):
        return tuple(getattr(self, "_pages", []))

    def enable_traversal(self) -> None:
        self._wx.Bind(wx.EVT_CHAR_HOOK, self._on_traversal_key)

    def _on_traversal_key(self, event) -> None:
        if event.ControlDown() and event.GetKeyCode() == wx.WXK_TAB:
            count = self._wx.GetPageCount()
            if count:
                direction = -1 if event.ShiftDown() else 1
                self._wx.SetSelection((self._wx.GetSelection() + direction) % count)
            return
        if event.AltDown():
            for index in range(min(9, self._wx.GetPageCount())):
                if event.GetUnicodeKey() == ord(str(index + 1)):
                    self._wx.SetSelection(index)
                    return
        event.Skip()

    def index(self, tab_id) -> int:
        return self._tab_index(tab_id)

    def _tab_index(self, tab_id) -> int:
        if tab_id == "end":
            return self._wx.GetPageCount()
        if isinstance(tab_id, int):
            if not 0 <= tab_id < self._wx.GetPageCount():
                raise TclError(f"bad notebook index {tab_id}")
            return tab_id
        for index in range(self._wx.GetPageCount()):
            if self._wx.GetPage(index) is tab_id.wx_window:
                return index
        raise TclError(f"tab {tab_id!r} is not in this notebook")

    def forget(self, tab_id) -> None:
        index = self._tab_index(tab_id)
        self._wx.RemovePage(index)
        self._tab_options.pop(index, None)
        self._relayout()


class Scrollbar(BaseWidget):
    """``wx.ScrollBar``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.ScrollBar(parent, style=wx.SB_VERTICAL)
        self._wx.Bind(wx.EVT_SCROLL, self._on_scroll)

    def _on_scroll(self, event) -> None:
        command = self._options.get("command")
        if command is None:
            event.Skip()
            return
        etype = event.GetEventType()
        position = event.GetPosition()
        if etype == wx.wxEVT_SCROLL_THUMBTRACK or etype == wx.wxEVT_SCROLL_THUMBRELEASE:
            command("moveto", position / max(1, self._wx.GetRange()))
        else:
            direction = -1 if etype in (wx.wxEVT_SCROLL_LINEUP, wx.wxEVT_SCROLL_PAGEUP) else 1
            command("scroll", direction, "units")
        event.Skip()

    def set(self, first: float, last: float) -> None:
        first = max(0.0, min(1.0, float(first)))
        last = max(0.0, min(1.0, float(last)))
        range_size = max(1, int(round(last * 1000)))
        thumb = max(1, int(round((last - first) * range_size)))
        position = int(round(first * range_size))
        self._wx.SetScrollbar(position, thumb, range_size, thumb, refresh=True)

    def _set_command(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("command must be callable")
        self._options["command"] = value

    def activate(self, element=None):
        return None

    def _set_orient(self, value) -> None:
        value = str(value).lower()
        if value not in ("horizontal", "vertical", "h", "v"):
            raise TclError(f"bad orient {value!r}")
        self._options["orient"] = value
        style = (wx.SB_VERTICAL if value in ("vertical", "v")
                 else wx.SB_HORIZONTAL)
        self._wx.SetWindowStyle(style)

    def get(self):
        low = self._wx.GetThumbPosition() / max(1, self._wx.GetRange())
        high = (self._wx.GetThumbPosition() + self._wx.GetThumbSize()) / max(1, self._wx.GetRange())
        return (low, high)


class PanedWindow(BaseWidget):
    """``wx.SplitterWindow``; N panes are supported by nesting splitters."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._panes: List[Any] = []
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.SplitterWindow(parent, style=wx.SP_3D | wx.SP_LIVE_UPDATE)

    def add(self, child, **kw) -> None:
        if child.master is not self:
            raise TclError("panedwindow add: child's master must be the panedwindow")
        if len(self._panes) >= 2:
            raise TclError(
                "panedwindow: wx.SplitterWindow supports two panes; add a nested "
                "PanedWindow for more panes"
            )
        weight = int(kw.get("weight", 1))
        self._panes.append((child, weight))
        self._rebuild()
        child._manager = "pack"

    def insert(self, position: int, child, **kw) -> None:
        if child.master is not self:
            raise TclError("panedwindow insert: child's master must be the panedwindow")
        self._panes.insert(int(position), (child, int(kw.get("weight", 1))))
        self._rebuild()

    def remove(self, child) -> None:
        self._panes = [(c, w) for c, w in self._panes if c is not child]
        self._rebuild()

    forget = remove

    def sashpos(self, index: Optional[int] = None, newpos: Optional[int] = None):
        if newpos is not None:
            self._wx.SetSashPosition(_dip(self._wx, int(newpos)))
            return None
        return self._wx.GetSashPosition()

    def paneconfig(self, child, **kw) -> None:
        self.paneconfigure(child, **kw)

    def panecget(self, child, option: str):
        for child_widget, weight in self._panes:
            if child_widget is child:
                if option == "weight":
                    return weight
                raise TclError(f"unknown pane option {option!r}")
        raise TclError(f"{child!r} is not a pane")

    def paneconfigure(self, child, **kw) -> None:
        if "weight" in kw:
            self._panes = [(c, int(kw["weight"]) if c is child else w)
                           for c, w in self._panes]

    def _rebuild(self) -> None:
        if not self._panes:
            return
        vertical = self._options.get("orient", "vertical") == "vertical"
        current = self._wx
        if current.IsSplit():
            current.Unsplit()
        if len(self._panes) == 1:
            current.Initialize(self._panes[0][0].wx_window)
            return
        first_child, first_weight = self._panes[0]
        second_child, second_weight = self._panes[1]
        if vertical:
            current.SplitHorizontally(first_child.wx_window, second_child.wx_window)
        else:
            current.SplitVertically(first_child.wx_window, second_child.wx_window)
        total = max(1, first_weight + second_weight)
        width, height = current.GetClientSize()
        share = height * (first_weight / total) if vertical else width * (first_weight / total)
        current.SetSashPosition(max(20, int(share)))

    def _set_orient(self, value) -> None:
        value = str(value).lower()
        if value not in ("horizontal", "vertical"):
            raise TclError(f"bad orient {value!r}")
        self._options["orient"] = value
        if self._panes:
            self._rebuild()

    def _set_showhandle(self, value) -> None:
        self._options["showhandle"] = bool(value)

    def _set_sashwidth(self, value) -> None:
        self._options["sashwidth"] = int(value)
        self._wx.SetSashSize(_dip(self._wx, int(value)))


class Canvas(_PanelBorderMixin, BaseWidget):
    """Custom-drawing surface on ``wx.Panel`` using wx.GraphicsContext."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        self._capture_border_options(cnf, kw)
        BaseWidget.__init__(self, master)
        self._items: List[Dict[str, Any]] = []
        self._item_tags: Dict[int, List[str]] = {}
        self._tag_bindings: Dict[str, Dict[str, Callable]] = {}
        self._next_item_id = 1
        self._scroll_x = 0
        self._scroll_y = 0
        self._scroll_bounds = (0, 0, 0, 0)
        self._scan_origin = None
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Panel(parent, style=self._border_style_flags())
        self._wx.Bind(wx.EVT_PAINT, self._on_paint)
        self._wx.Bind(wx.EVT_SIZE, lambda event: (self._wx.Refresh(), event.Skip())[1])

    @staticmethod
    def _arc_points(item: Dict[str, Any]) -> List[wx.Point2D]:
        import math

        o = item["options"]
        x1, y1, x2, y2 = item["coords"]
        rx = abs(x2 - x1) / 2.0 or 1.0
        ry = abs(y2 - y1) / 2.0 or 1.0
        cx, cy = min(x1, x2) + rx, min(y1, y2) + ry
        start = math.radians(float(o.get("start", 0)))
        sweep = math.radians(float(o.get("extent", 90)))
        steps = max(2, int(abs(math.degrees(sweep)) / 4.0))
        return [wx.Point2D(cx + rx * math.cos(start + sweep * i / steps),
                           cy - ry * math.sin(start + sweep * i / steps))
                for i in range(steps + 1)]

    def _on_paint(self, event) -> None:
        dc = wx.PaintDC(self._wx)
        gc = wx.GraphicsContext.Create(dc)
        gc.Translate(-self._scroll_x, -self._scroll_y)
        gc.SetBrush(wx.Brush(self._wx.GetBackgroundColour()))
        size = self._wx.GetClientSize()
        gc.DrawRectangle(0, 0, size.width, size.height)
        from framework.tkinter.fonts import to_wx_font
        for item in self._items:
            self._draw_item(gc, item, to_wx_font)
        event.Skip()

    def _color(self, color, default=None):
        if color in (None, ""):
            return None
        if color == "none":
            return None
        try:
            return _to_wx_color(color)
        except TclError:
            raise

    def _draw_item(self, gc, item: Dict[str, Any], to_wx_font) -> None:
        kind = item["kind"]
        o = item["options"]
        outline = self._color(o.get("outline"), "black")
        fill = self._color(o.get("fill"))
        width = max(1, _dip(self._wx, int(o.get("width", 1))))
        pen = wx.Pen(outline or wx.BLACK, width) if outline else wx.NullGraphicsPen
        gc.SetPen(pen)
        if fill is not None:
            gc.SetBrush(wx.Brush(fill))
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
            points = self._arc_points(item)
            style = str(o.get("style", "pieslice"))
            if style == "arc" or fill is None:
                gc.StrokeLines(points)
            else:
                if style == "pieslice":
                    left, top = min(x1, x2), min(y1, y2)
                    center = wx.Point2D(left + abs(x2 - x1) / 2.0,
                                        top + abs(y2 - y1) / 2.0)
                    points = [points[0], *points[1:], center, points[0]]
                elif style == "chord":
                    points = [*points, points[0]]
                gc.DrawLines(points)
        elif kind == "image":
            image = o.get("_image")
            if image is not None:
                bitmap = image.scaled_bitmap(1.0)
                img_w, img_h = bitmap.GetWidth(), bitmap.GetHeight()
                anchor = str(o.get("anchor", "nw"))
                if "e" in anchor:
                    draw_x = x1 - img_w
                elif "w" in anchor:
                    draw_x = x1
                else:
                    draw_x = x1 - img_w // 2
                if "s" in anchor:
                    draw_y = y1 - img_h
                elif "n" in anchor:
                    draw_y = y1
                else:
                    draw_y = y1 - img_h // 2
                gc.DrawBitmap(bitmap, draw_x, draw_y, img_w, img_h)
        elif kind == "text":
            font = to_wx_font(o.get("font", ("TkDefaultFont", 10)))
            gc.SetFont(font, fill or wx.BLACK)
            text = o.get("text", "")
            tw, th = gc.GetTextExtent(text)
            anchor = o.get("anchor", "nw")
            ax, ay = x1, y1
            if "e" in anchor:
                ax -= tw
            elif anchor in ("n", "s", "center", "c"):
                ax -= tw / 2
            if "s" in anchor:
                ay -= th
            elif anchor in ("e", "w", "center", "c"):
                ay -= th / 2
            gc.DrawText(text, ax, ay)

    # -- item API ---------------------------------------------------------------

    def _add_item(self, kind: str, coords: Tuple, options: Dict[str, Any],
                  tags: Tuple[str, ...] = ()) -> int:
        item_id = self._next_item_id
        self._next_item_id += 1
        self._items.append({"id": item_id, "kind": kind, "coords": list(coords),
                            "points": list(options.pop("_points", []) or []),
                            "options": options})
        if tags:
            self._item_tags[item_id] = list(tags)
        self._wx.Refresh()
        return item_id

    def create_rectangle(self, x1, y1, x2, y2, **kw) -> int:
        return self._add_item("rectangle", (x1, y1, x2, y2), dict(kw))

    def create_oval(self, x1, y1, x2, y2, **kw) -> int:
        return self._add_item("oval", (x1, y1, x2, y2), dict(kw))

    def create_line(self, x1, y1, x2, y2, *extra, **kw) -> int:
        return self._add_item("line", (x1, y1, x2, y2), dict(kw))

    def create_polygon(self, *points, **kw) -> int:
        if len(points) < 6 or len(points) % 2:
            raise TclError("create_polygon requires at least three x,y pairs")
        flat = list(points)
        return self._add_item("polygon", (flat[0], flat[1], flat[-2], flat[-1]),
                              dict(kw, _points=list(zip(flat[::2], flat[1::2]))))

    def create_arc(self, x1, y1, x2, y2, **kw) -> int:
        return self._add_item("arc", (x1, y1, x2, y2), dict(kw))

    def create_text(self, x, y, **kw) -> int:
        return self._add_item("text", (x, y, x, y), dict(kw))

    def create_image(self, x, y, **kw) -> int:
        image = kw.get("image")
        if image is None:
            raise TclError("create_image requires image=")
        if not isinstance(image, (PhotoImage, BitmapImage)):
            raise TclError("create_image image= must be a PhotoImage or BitmapImage")
        return self._add_item("image", (x, y, x, y), dict(kw, _image=image))

    def create_bitmap(self, x, y, **kw) -> int:
        bitmap = kw.get("bitmap")
        if bitmap is None:
            raise TclError("create_bitmap requires bitmap=")
        if not isinstance(bitmap, BitmapImage):
            raise TclError("create_bitmap bitmap= must be a BitmapImage")
        return self._add_item("image", (x, y, x, y), dict(kw, _image=bitmap,
                                                          _foreground=kw.get("foreground", "#000000")))

    def create_window(self, x, y, **kw) -> int:
        window = kw.get("window")
        if window is None:
            raise TclError("create_window requires window=")
        if window.master is not self:
            raise TclError("canvas create_window: window's master must be the canvas")
        window._manager = "canvas"
        return self._add_item("window", (x, y, x, y), dict(kw))

    def delete(self, tag_or_id) -> None:
        if tag_or_id in ("all",):
            self._items.clear()
            self._item_tags.clear()
        else:
            target = self._resolve_ids(tag_or_id)
            self._items = [it for it in self._items if it["id"] not in target]
        self._wx.Refresh()

    def _resolve_ids(self, tag_or_id):
        if isinstance(tag_or_id, int):
            return {tag_or_id}
        return {it["id"] for it in self._items
                if tag_or_id in self._item_tags.get(it["id"], [])}

    def move(self, tag_or_id, dx: float, dy: float) -> None:
        for item in self._items:
            if item["id"] in self._resolve_ids(tag_or_id):
                c = item["coords"]
                c[0] += dx
                c[1] += dy
                c[2] += dx
                c[3] += dy
                item["points"] = [(px + dx, py + dy) for px, py in item["points"]]
        self._wx.Refresh()

    def coords(self, tag_or_id, *new_coords):
        for item in self._items:
            if item["id"] in self._resolve_ids(tag_or_id):
                if new_coords:
                    item["coords"] = list(new_coords)
                    self._wx.Refresh()
                    return None
                return list(item["coords"])
        raise TclError(f"no canvas item {tag_or_id!r}")

    def itemconfig(self, tag_or_id, **kw) -> None:
        for item in self._items:
            if item["id"] in self._resolve_ids(tag_or_id):
                item["options"].update(kw)
        self._wx.Refresh()

    itemconfigure = itemconfig

    def itemcget(self, tag_or_id, option: str):
        for item in self._items:
            if item["id"] in self._resolve_ids(tag_or_id):
                try:
                    return item["options"][option.lstrip("-")]
                except KeyError:
                    raise TclError(f"unknown item option {option!r}") from None
        raise TclError(f"no canvas item {tag_or_id!r}")

    def tag_bind(self, tag: str, sequence: str, func: Callable, add: str = "+") -> None:
        self._tag_bindings.setdefault(tag, {})[sequence] = func
        self.bind(sequence, self._make_tag_dispatcher(tag), add)

    def _make_tag_dispatcher(self, tag: str) -> Callable:
        def dispatch(event):
            event.x = getattr(event, "x", 0) + self._scroll_x
            event.y = getattr(event, "y", 0) + self._scroll_y
            try:
                origin = self._wx.CalcUnscrolledPosition(0, 0)
                event.x_root = getattr(event, "x_root", 0) + origin.x
                event.y_root = getattr(event, "y_root", 0) + origin.y
            except Exception:
                pass
            bindings = self._tag_bindings.get(tag, {})
            sequence = f"<{event.type}>"
            func = bindings.get(sequence)
            if func is not None:
                func(event)
            return None
        return dispatch

    def find_withtag(self, tag: str) -> Tuple[int, ...]:
        if tag == "all":
            return tuple(it["id"] for it in self._items)
        return tuple(sorted(self._resolve_ids(tag)))

    def type(self, tag_or_id) -> Optional[str]:
        for item in self._items:
            if item["id"] in self._resolve_ids(tag_or_id):
                return item["kind"]
        return None

    def tag_unbind(self, tag: str, sequence: str, funcid=None) -> None:
        bindings = self._tag_bindings.get(str(tag))
        if bindings is not None:
            bindings.pop(sequence, None)

    def find_closest(self, x: int, y: int, halo=None, start=None) -> Tuple[int, ...]:
        best_id, best_distance = None, None
        for item in self._items:
            distance = self._distance_to_item(item, x, y)
            if best_distance is None or distance < best_distance:
                best_id, best_distance = item["id"], distance
        if best_id is None:
            return ()
        halo_px = float(halo) if halo is not None else 0.0
        if best_distance <= max(halo_px, 8.0) or best_distance is not None:
            return (best_id,)
        return ()

    def _distance_to_item(self, item, x: float, y: float) -> float:
        coords = item["coords"]
        if item["kind"] == "polygon" and "points" in item:
            points = item["points"]
            xs = [p[0] for p in points] or [0]
            ys = [p[1] for p in points] or [0]
            coords = (min(xs), min(ys), max(xs), max(ys))
        x1, y1, x2, y2 = coords
        dx = max(min(x1, x2) - x, 0, x - max(x1, x2))
        dy = max(min(y1, y2) - y, 0, y - max(y1, y2))
        return (dx * dx + dy * dy) ** 0.5

    def find_overlapping(self, x1, y1, x2, y2) -> Tuple[int, ...]:
        left, right = min(x1, x2), max(x1, x2)
        top, bottom = min(y1, y2), max(y1, y2)
        hits = []
        for item in self._items:
            coords = item["coords"]
            if item["kind"] == "polygon" and "points" in item:
                points = item["points"]
                xs = [p[0] for p in points] or [0]
                ys = [p[1] for p in points] or [0]
                coords = (min(xs), min(ys), max(xs), max(ys))
            ix1, iy1, ix2, iy2 = coords
            if ix1 <= right and ix2 >= left and iy1 <= bottom and iy2 >= top:
                hits.append(item["id"])
        return tuple(hits)

    def find_above(self, tag_or_id) -> Tuple[int, ...]:
        target = self._resolve_ids(tag_or_id)
        if not target:
            return ()
        ids = [it["id"] for it in self._items]
        position = ids.index(max(target))
        return tuple(ids[position + 1:])

    def find_below(self, tag_or_id) -> Tuple[int, ...]:
        target = self._resolve_ids(tag_or_id)
        if not target:
            return ()
        ids = [it["id"] for it in self._items]
        position = ids.index(min(target))
        return tuple(ids[:position])

    def tag_raise(self, tag_or_id, above_this=None) -> None:
        targets = self._resolve_ids(tag_or_id)
        moved = [it for it in self._items if it["id"] in targets]
        kept = [it for it in self._items if it["id"] not in targets]
        if above_this is not None:
            anchor = self._resolve_ids(above_this)
            position = next(i for i, it in enumerate(self._items)
                            if it["id"] in anchor)
            before = [it for it in kept[:position]]
            after = [it for it in kept[position:]]
            self._items = before + moved + after
        else:
            self._items = kept + moved
        self._wx.Refresh()

    def tag_lower(self, tag_or_id, below_this=None) -> None:
        targets = self._resolve_ids(tag_or_id)
        moved = [it for it in self._items if it["id"] in targets]
        kept = [it for it in self._items if it["id"] not in targets]
        if below_this is not None:
            anchor = self._resolve_ids(below_this)
            position = next(i for i, it in enumerate(self._items)
                            if it["id"] in anchor)
            before = [it for it in kept[:position]]
            after = [it for it in kept[position:]]
            self._items = before + moved + after
        else:
            self._items = moved + kept
        self._wx.Refresh()

    def xview(self, *args):
        left, top, right, bottom = self._content_bounds()
        width = max(1, right - left)
        visible = self._options.get("width") or self._wx.GetClientSize().width or width
        if not args:
            low = min(1.0, self._scroll_x / max(1, width))
            high = min(1.0, (self._scroll_x + visible) / max(1, width))
            return (low, high)
        if args[0] == "moveto":
            self._scroll_x = int(float(args[1]) * max(1, width))
        elif args[0] == "scroll":
            step = int(float(args[2]))
            direction = 1 if str(args[1]) not in ("-1",) else -1
            self._scroll_x += direction * step * max(1, self._dip(self._wx, 20))
        self._scroll_x = max(0, min(self._scroll_x, max(0, width - 1)))
        self._wx.Refresh()
        return None

    def yview(self, *args):
        left, top, right, bottom = self._content_bounds()
        height = max(1, bottom - top)
        visible = self._options.get("height") or self._wx.GetClientSize().height or height
        if not args:
            low = min(1.0, self._scroll_y / max(1, height))
            high = min(1.0, (self._scroll_y + visible) / max(1, height))
            return (low, high)
        if args[0] == "moveto":
            self._scroll_y = int(float(args[1]) * max(1, height))
        elif args[0] == "scroll":
            step = int(float(args[2]))
            direction = 1 if str(args[1]) not in ("-1",) else -1
            self._scroll_y += direction * step * max(1, self._dip(self._wx, 20))
        self._scroll_y = max(0, min(self._scroll_y, max(0, height - 1)))
        self._wx.Refresh()
        return None

    def scan_mark(self, x: int, y: int) -> None:
        self._scan_origin = (int(x) + self._scroll_x, int(y) + self._scroll_y)

    def scan_dragto(self, x: int, y: int, gain: float = 1.0) -> None:
        if self._scan_origin is None:
            return
        self._scroll_x = max(0, int(self._scan_origin[0] - int(x) * gain))
        self._scroll_y = max(0, int(self._scan_origin[1] - int(y) * gain))
        self._wx.Refresh()

    def scale(self, x_origin, y_origin, x_scale, y_scale) -> None:
        for item in self._items:
            coords = list(item["coords"])
            if item["kind"] == "polygon" and "points" in item:
                item["points"] = [(x_origin + (px - x_origin) * x_scale,
                                   y_origin + (py - y_origin) * y_scale)
                                  for px, py in item["points"]]
                xs = [p[0] for p in item["points"]] or [0]
                ys = [p[1] for p in item["points"]] or [0]
                item["coords"] = (min(xs), min(ys), max(xs), max(ys))
            else:
                new_coords = []
                for offset, value in enumerate(coords):
                    if offset % 2 == 0:
                        new_coords.append(x_origin + (value - x_origin) * x_scale)
                    else:
                        new_coords.append(y_origin + (value - y_origin) * y_scale)
                item["coords"] = tuple(new_coords)
        self._wx.Refresh()

    def bbox(self, tag_or_id=None):
        if not self._items:
            return None
        xs, ys = [], []
        for item in self._items:
            xs.extend(item["coords"][0::2])
            ys.extend(item["coords"][1::2])
        return (min(xs), min(ys), max(xs), max(ys))

    def _set_scrollregion(self, value) -> None:
        if value is None:
            self._options["scrollregion"] = None
        else:
            if isinstance(value, str):
                parts = value.split()
            else:
                parts = list(value)
            self._options["scrollregion"] = tuple(int(p) for p in parts)
        self._refresh_scroll()

    def _content_bounds(self):
        if self._options.get("scrollregion"):
            sr = self._options["scrollregion"]
            if len(sr) == 4:
                return sr
        box = self.bbox("all")
        if box is None:
            return (0, 0, self._options.get("width", 0), self._options.get("height", 0))
        return box

    def _refresh_scroll(self) -> None:
        left, top, right, bottom = self._content_bounds()
        self._scroll_bounds = (left, top, right, bottom)
        self._scroll_x = min(self._scroll_x, max(0, right - left))
        self._scroll_y = min(self._scroll_y, max(0, bottom - top))
        self._wx.Refresh()

    def _set_width(self, value) -> None:
        self._options["width"] = int(value)
        self._wx.SetMinSize((self._dip(self._wx, int(value)),
                             self._dip(self._wx, self._options.get("height", 0))))

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)
        self._wx.SetMinSize((self._dip(self._wx, self._options.get("width", 0)),
                             self._dip(self._wx, int(value))))

    @staticmethod
    def _dip(window, value: int) -> int:
        if value <= 0:
            return 0
        try:
            return int(window.FromDIP(value))
        except Exception:
            return value

    def _set_yscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("yscrollcommand must be callable")
        self._options["yscrollcommand"] = value

    def _set_xscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("xscrollcommand must be callable")
        self._options["xscrollcommand"] = value


class Treeview(BaseWidget):
    """Tk Treeview.

    Uses ``wx.TreeCtrl`` (hidden root) for pure trees and
    ``wx.dataview.TreeListCtrl`` when columns are configured.
    """

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._iid_map: Dict[str, Any] = {}
        self._item_data: Dict[str, Dict[str, Any]] = {}
        self._iid_counter = 0
        self._headings: Dict[str, Dict[str, Any]] = {"#0": {"text": "#0"}}
        self._columns: List[str] = []
        self._mode = "tree"
        self._root_created = False
        self._item_tags: Dict[str, Dict[str, List[Callable]]] = {}
        self._tag_options: Dict[str, Dict[str, Any]] = {}
        self._item_parent: Dict[str, str] = {}
        merged = dict(cnf or {})
        merged.update(kw)
        columns = merged.pop("columns", ())
        if columns:
            self._set_columns(columns)
        for name, value in merged.items():
            handler = self._option_handler(name)
            if handler is None:
                raise TclError(
                    f"unknown option {name!r} for Treeview: supported options are "
                    f"{list(self._option_names())}"
                )
            handler(value)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.TreeCtrl(parent, style=wx.TR_DEFAULT_STYLE | wx.TR_HIDE_ROOT
                               | wx.TR_MULTIPLE)
        self._wx.Bind(wx.EVT_TREE_SEL_CHANGED, self._on_select)
        self._wx.Bind(wx.EVT_TREE_ITEM_ACTIVATED, self._on_activate)

    def _ensure_columns_mode(self) -> None:
        import wx.dataview
        if self._mode == "columns":
            return
        parent = self._parent_content_window()
        old = self._wx
        self._wx = wx.dataview.TreeListCtrl(parent)
        self._wx.Bind(wx.dataview.EVT_TREELIST_SELECTION_CHANGED, self._on_select)
        self._wx.Bind(wx.dataview.EVT_TREELIST_ITEM_ACTIVATED, self._on_activate)
        self._mode = "columns"
        if old is not None:
            try:
                old.Destroy()
            except RuntimeError:
                pass
        from framework.backend.events import refresh_bindings
        from framework.tkinter.core import _WX_WIDGET_REGISTRY
        if old is not None:
            _WX_WIDGET_REGISTRY.pop(id(old), None)
        _WX_WIDGET_REGISTRY[id(self._wx)] = self
        self._root_created = False
        self._build_columns()
        refresh_bindings(self)
        manager = getattr(self, "_managed_by", None)
        if manager is not None:
            manager.apply()
        else:
            self._relayout()

    def _build_columns(self) -> None:
        import wx.dataview
        if not self._wx:
            return
        if not self._wx.GetRootItem().IsOk():
            raise TclError("TreeListCtrl has no root item")
        self._root_created = True
        self._wx.AppendColumn(self._headings["#0"].get("text", "#0"))
        for column in self._columns:
            info = self._headings.get(column, {})
            width = info.get("width", 120)
            self._wx.AppendColumn(info.get("text", column),
                                  max(20, int(width)),
                                  wx.ALIGN_LEFT, wx.COL_RESIZABLE)

    def _on_select(self, event) -> None:
        self._fire_virtual("<<TreeviewSelect>>")
        event.Skip()

    def _on_activate(self, event) -> None:
        self._fire_virtual("<<TreeviewOpen>>")
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    # -- columns ---------------------------------------------------------------

    def _set_columns(self, value) -> None:
        columns = value.split() if isinstance(value, str) else [str(c) for c in value]
        if self._mode == "columns" or self._iid_map:
            raise TclError("Treeview columns must be set before inserting items")
        self._columns = columns
        for column in columns:
            self._headings.setdefault(column, {"text": column, "width": 120})

    def heading(self, column: str, option=None, **kw) -> Any:
        if column != "#0" and column not in self._columns:
            raise TclError(f"unknown column {column!r}")
        text = kw.get("text")
        if text is not None:
            if self._mode == "columns" and self._iid_map:
                raise TclError(
                    "Treeview heading text cannot change after items are inserted "
                    "(wx.dataview.TreeListCtrl limitation); set headings before insert"
                )
            self._headings.setdefault(column, {})["text"] = str(text)
        command = kw.get("command")
        if command is not None:
            self._headings.setdefault(column, {})["command"] = command
        if option is not None:
            try:
                return self._headings[column][option.lstrip("-")]
            except KeyError:
                raise TclError(f"unknown heading option {option!r}") from None
        if not kw:
            return dict(self._headings.get(column, {}))
        return None

    def column(self, column: str, option=None, **kw) -> Any:
        if column != "#0" and column not in self._columns:
            raise TclError(f"unknown column {column!r}")
        if "width" in kw:
            self._headings.setdefault(column, {})["width"] = int(kw["width"])
            if self._mode == "columns" and self._root_created:
                index = 0 if column == "#0" else self._columns.index(column) + 1
                info = self._headings[column]
                self._wx.SetColumnWidth(index, _dip(self._wx, int(kw["width"])))
        if option is not None:
            info = {"id": column, "width": self._headings.get(column, {}).get("width"),
                    "anchor": "w", "stretch": True}
            try:
                return info[option.lstrip("-")]
            except KeyError:
                raise TclError(f"unknown column option {option!r}") from None
        return None

    # -- items -------------------------------------------------------------------

    def _next_iid(self) -> str:
        self._iid_counter += 1
        return f"I{self._iid_counter:03d}"

    def insert(self, parent: str = "", index: str = "end", iid=None, **kw) -> str:
        text = str(kw.get("text", ""))
        values = tuple(kw.get("values", ()))
        open_state = bool(kw.get("open", True))
        if iid is None:
            iid = self._next_iid()
        if iid in self._iid_map:
            raise TclError(f"item {iid!r} already exists")
        if self._columns and self._mode == "tree":
            self._ensure_columns_mode()
        if self._mode == "columns":
            parent_item = self._wx.GetRootItem()
            if parent not in ("", None):
                mapped = self._iid_map.get(str(parent))
                if mapped is None:
                    raise TclError(f"parent item {parent!r} does not exist")
                parent_item = mapped
            item = self._wx.AppendItem(parent_item, text)
            self._wx.SetItemText(item, 0, text)
            for offset, value in enumerate(values):
                if offset + 1 < self._wx.GetColumnCount():
                    self._wx.SetItemText(item, offset + 1, str(value))
            if open_state:
                self._wx.Expand(item)
        else:
            if parent in ("", None):
                parent_item = self._ensure_hidden_root()
            else:
                parent_item = self._iid_map.get(str(parent))
                if parent_item is None:
                    raise TclError(f"parent item {parent!r} does not exist")
            item = self._wx.AppendItem(parent_item, text)
            if open_state:
                self._wx.Expand(item)
        self._iid_map[str(iid)] = item
        self._store_iid(item, iid)
        self._item_data[str(iid)] = {"text": text, "values": values, "open": open_state,
                                     "tags": tuple(kw.get("tags", ()))}
        return str(iid)

    def _store_iid(self, item, iid) -> None:
        try:
            self._wx.SetItemData(item, str(iid))
        except (AttributeError, TypeError):
            pass

    def _item_map_lookup(self, item) -> str:
        key = self._wx_key(item)
        return key if isinstance(key, str) else ""

    def _ensure_hidden_root(self):
        root = self._wx.GetRootItem()
        if root.IsOk():
            return root
        return self._wx.AddRoot("")

    def _wx_key(self, item) -> Any:
        try:
            data = self._wx.GetItemData(item)
            if data:
                return data
        except (AttributeError, TypeError, RuntimeError):
            pass
        return item

    def item(self, iid: str, option=None, **kw) -> Any:
        key = str(iid)
        data = self._item_data.get(key)
        if data is None:
            raise TclError(f"item {iid!r} does not exist")
        wx_item = self._iid_map.get(key)
        if "text" in kw:
            data["text"] = str(kw["text"])
            if self._mode == "columns":
                self._wx.SetItemText(wx_item, 0, data["text"])
            else:
                self._wx.SetItemText(wx_item, data["text"])
        if "values" in kw:
            data["values"] = tuple(kw["values"])
            if self._mode == "columns":
                for offset, value in enumerate(data["values"]):
                    if offset + 1 < self._wx.GetColumnCount():
                        self._wx.SetItemText(wx_item, offset + 1, str(value))
        if "open" in kw:
            data["open"] = bool(kw["open"])
        if option is not None:
            name = option.lstrip("-")
            if name not in data:
                raise TclError(f"unknown item option {option!r}")
            return data[name]
        return dict(data)

    def delete(self, *iids) -> None:
        for iid in iids:
            key = str(iid)
            wx_item = self._iid_map.get(key)
            if wx_item is None:
                raise TclError(f"item {iid!r} does not exist")
            descendants = self._descendants_of(key)
            if self._mode == "columns":
                self._wx.DeleteItem(wx_item)
            else:
                self._wx.Delete(wx_item)
            for descendant in descendants + [key]:
                self._iid_map.pop(descendant, None)
                self._item_data.pop(descendant, None)

    def _descendants_of(self, iid: str) -> list:
        result = []
        for child in self.get_children(iid):
            if child:
                result.extend(self._descendants_of(child))
                result.append(child)
        return result

    def _iter_children(self, parent_item):
        child = self._wx.GetFirstChild(parent_item)
        if isinstance(child, tuple):
            child, cookie = child
            while child.IsOk():
                yield child
                child, cookie = self._wx.GetNextChild(parent_item, cookie)
        else:
            while child.IsOk():
                yield child
                child = self._wx.GetNextSibling(child)

    def get_children(self, iid: str = "") -> Tuple[str, ...]:
        if iid in ("", None):
            if self._mode == "columns":
                parent_item = self._wx.GetRootItem()
            else:
                parent_item = self._wx.GetRootItem()
                if not parent_item.IsOk():
                    return ()
        else:
            parent_item = self._iid_map.get(str(iid))
            if parent_item is None:
                raise TclError(f"item {iid!r} does not exist")
        children = []
        if parent_item.IsOk():
            for child in self._iter_children(parent_item):
                children.append(self._item_map_lookup(child))
        return tuple(children)

    def parent(self, iid: str) -> str:
        wx_item = self._iid_map.get(str(iid))
        if wx_item is None:
            raise TclError(f"item {iid!r} does not exist")
        parent = self._wx.GetItemParent(wx_item)
        if not parent.IsOk():
            return ""
        return self._item_map_lookup(parent)

    def exists(self, iid: str) -> bool:
        return str(iid) in self._iid_map

    def selection(self) -> Tuple[str, ...]:
        if self._mode == "columns":
            selected = self._wx.GetSelection()
            if selected.IsOk():
                iid = self._item_map_lookup(selected)
                return (iid,) if iid else ()
            return ()
        result = []
        for item in self._wx.GetSelections():
            iid = self._item_map_lookup(item)
            if iid:
                result.append(iid)
        return tuple(result)

    def selection_set(self, *iids) -> None:
        if len(iids) == 1 and isinstance(iids[0], (tuple, list)):
            iids = tuple(iids[0])
        if not iids:
            self._wx.UnselectAll()
            return
        for iid in iids:
            wx_item = self._iid_map.get(str(iid))
            if wx_item is None:
                raise TclError(f"item {iid!r} does not exist")
            self._select_wx_item(wx_item, True)
        self._fire_virtual("<<TreeviewSelect>>")

    def _select_wx_item(self, wx_item, selected: bool) -> None:
        if self._mode == "columns":
            if selected:
                self._wx.Select(wx_item)
            else:
                self._wx.Unselect(wx_item)
        else:
            self._wx.SelectItem(wx_item, selected)

    def selection_add(self, iid: str) -> None:
        wx_item = self._iid_map.get(str(iid))
        if wx_item is None:
            raise TclError(f"item {iid!r} does not exist")
        self._select_wx_item(wx_item, True)

    def selection_remove(self, *iids) -> None:
        for iid in iids:
            wx_item = self._iid_map.get(str(iid))
            if wx_item is not None:
                self._select_wx_item(wx_item, False)

    def see(self, iid: str) -> None:
        wx_item = self._iid_map.get(str(iid))
        if wx_item is not None:
            self._wx.EnsureVisible(wx_item)

    def bbox(self, iid: str, column: Optional[str] = None):
        wx_item = self._iid_map.get(str(iid))
        if wx_item is None:
            return ""
        try:
            rect = self._wx.GetBoundingRect(wx_item)
        except Exception:
            return ""
        if rect is None or not rect.width and not rect.height:
            return ""
        return (rect.x, rect.y, rect.width, rect.height)

    def identify(self, component: str, x: int, y: int):
        if component == "region":
            return self.identify_region(x, y)
        if component == "column":
            return self.identify_column(x)
        if component == "item":
            region = self.identify_region(x, y)
            if region not in ("item", "cell"):
                return ""
            if self._mode == "columns":
                header = _dip(self._wx, 28)
                visible = self._visible_items()
                row_height = max(1, _dip(self._wx, 24))
                row = (int(y) - header) // row_height
                if 0 <= row < len(visible):
                    wx_item = visible[row]
                    for iid, item in self._iid_map.items():
                        if item == wx_item:
                            return iid
                return ""
            wx_item = self._wx.HitTest(wx.Point(int(x), int(y)))[0]
            for iid, item in self._iid_map.items():
                if item == wx_item:
                    return iid
            return ""
        raise TclError(f"bad identify component {component!r}")

    def identify_region(self, x: int, y: int) -> str:
        point = wx.Point(int(x), int(y))
        if self._mode == "columns":
            header = _dip(self._wx, 28)
            if y < header:
                return "heading"
            visible = self._visible_items()
            if visible:
                row_height = max(1, _dip(self._wx, 24))
                row = (y - header) // row_height
                if 0 <= row < len(visible):
                    return "cell"
            return "nothing"
        item, flags = self._wx.HitTest(point)
        if flags & wx.TREE_HITTEST_ONITEMBUTTON:
            return "tree"
        if item.IsOk():
            return "item"
        return "nothing"

    def _visible_items(self) -> list:
        import wx.dataview
        items = []
        try:
            walker = self._wx.GetFirstItem()
            while walker is not None and walker.IsOk():
                items.append(walker)
                walker = self._wx.GetNextItem(walker)
        except Exception:
            return []
        return items

    def identify_column(self, x: int) -> str:
        if self._mode == "columns":
            width = x
            if width <= self._first_column_width():
                return "#0"
            width -= self._first_column_width()
            for column_index in range(1, self._wx.GetColumnCount()):
                column_width = int(self._headings.get(
                    self._columns[column_index - 1], {}).get("width", 120))
                if width <= column_width:
                    return self._columns[column_index - 1]
                width -= column_width
            return ""
        return "#0"

    def _first_column_width(self) -> int:
        try:
            return max(1, _dip(self._wx, self._headings["#0"].get("width", 120)))
        except Exception:
            return _dip(self._wx, 120)

    def set(self, iid: str, column=None, value=None, **kw) -> Any:
        info = self._item_data.get(str(iid))
        if info is None:
            raise TclError(f"item {iid!r} not found")
        if column is None:
            if not kw:
                return info["values"]
            changed = False
            for name, item_value in kw.items():
                if name in self._columns:
                    index = self._columns.index(name)
                    values = list(info["values"])
                    while len(values) <= index:
                        values.append("")
                    values[index] = item_value
                    info["values"] = tuple(values)
                    changed = True
            if changed and self._mode == "columns":
                self._push_values_to_wx(str(iid), info)
            return None
        if value is None and not kw:
            if column == "#0":
                return info["text"]
            if column in self._columns:
                index = self._columns.index(column)
                values = info["values"]
                return values[index] if index < len(values) else ""
            raise TclError(f"unknown column {column!r}")
        if column not in ("#0", *self._columns):
            raise TclError(f"unknown column {column!r}")
        if column == "#0":
            info["text"] = str(value)
        else:
            index = self._columns.index(column)
            values = list(info["values"])
            while len(values) <= index:
                values.append("")
            values[index] = value
            info["values"] = tuple(values)
        if self._mode == "columns":
            self._push_values_to_wx(str(iid), info)
        return None

    def _push_values_to_wx(self, iid: str, info: dict) -> None:
        wx_item = self._iid_map.get(iid)
        if wx_item is None:
            return
        if self._mode == "columns":
            self._wx.SetItemText(wx_item, 0, info["text"])
            for offset, value in enumerate(info["values"]):
                if offset + 1 < self._wx.GetColumnCount():
                    self._wx.SetItemText(wx_item, offset + 1, str(value))

    def move(self, iid: str, parent: str, index: str) -> None:
        str_iid = str(iid)
        if str_iid not in self._iid_map:
            raise TclError(f"item {iid!r} not found")
        parent_key = "" if parent in ("", None) else str(parent)
        if parent_key and parent_key not in self._iid_map:
            raise TclError(f"parent item {parent!r} does not exist")
        if self.parent(str_iid) == parent_key:
            siblings = self.get_children(parent_key)
            if str(index) == "end" or siblings.index(str_iid) == int(index):
                return
        subtree = self._snapshot_subtree(str_iid)
        self.delete(str_iid)
        siblings = list(self.get_children(parent_key))
        if str(index) in ("", "end"):
            order = siblings + [str_iid]
        else:
            position = max(0, min(int(index), len(siblings)))
            order = siblings[:position] + [str_iid] + siblings[position:]
        snapshots = {}
        for sibling in siblings:
            snapshots[sibling] = self._snapshot_subtree(sibling)
        for sibling in siblings:
            self.delete(sibling)
        for node_iid in order:
            node = subtree if node_iid == str_iid else snapshots[node_iid]
            self._reinsert_subtree(node, parent_key)

    def _snapshot_subtree(self, iid: str) -> dict:
        info = self._item_data.get(str(iid), {})
        children = info.get("children", [])
        return {
            "iid": str(iid),
            "text": info.get("text", ""),
            "values": tuple(info.get("values", ())),
            "open": bool(info.get("open", True)),
            "children": [self._snapshot_subtree(c) for c in children
                         if c in self._iid_map],
        }

    def _reinsert_subtree(self, node: dict, parent_key: str) -> None:
        iid = self.insert(parent_key, "end",
                          iid=node["iid"], text=node["text"],
                          values=node["values"], open=node["open"])
        for child in node["children"]:
            self._reinsert_subtree(child, iid)

    def next(self, iid: str) -> str:
        siblings = self.get_children(self.parent(iid))
        position = siblings.index(str(iid))
        if position + 1 < len(siblings):
            return siblings[position + 1]
        return ""

    def prev(self, iid: str) -> str:
        siblings = self.get_children(self.parent(iid))
        position = siblings.index(str(iid))
        if position > 0:
            return siblings[position - 1]
        return ""

    def children(self, iid: str = "") -> Tuple[str, ...]:
        return self.get_children(iid)

    def open_(self, iid: str) -> None:
        wx_item = self._iid_map.get(str(iid))
        if wx_item is not None:
            self._wx.Expand(wx_item)
            info = self._item_data.setdefault(str(iid), {})
            info["open"] = True

    def close(self, iid: str) -> None:
        wx_item = self._iid_map.get(str(iid))
        if wx_item is not None:
            self._wx.Collapse(wx_item)
            info = self._item_data.setdefault(str(iid), {})
            info["open"] = False

    def tag_bind(self, tag: str, sequence: str, func, add: str = "+") -> None:
        tags = self._item_tags.setdefault(str(tag), {})
        handlers = tags.setdefault(sequence, [])
        if add != "+" or not handlers:
            handlers.clear()
        handlers.append(func)

    def tag_unbind(self, tag: str, sequence: str, funcid=None) -> None:
        tags = self._item_tags.get(str(tag), {})
        tags.pop(sequence, None)

    def tag_configure(self, tag: str, cnf: Optional[dict] = None, **kw) -> Any:
        options = self._tag_options.setdefault(str(tag), {})
        options.update(dict(cnf or {}))
        options.update(kw)
        colour = options.get("foreground") or options.get("fg")
        background = options.get("background") or options.get("bg")
        for wx_item in self._iid_map.values():
            if colour is not None:
                try:
                    from framework.tkinter.core import _to_wx_color
                    colour_wx = _to_wx_color(colour)
                    if hasattr(self._wx, "SetItemTextColour"):
                        self._wx.SetItemTextColour(wx_item, colour_wx)
                except (TclError, AttributeError):
                    pass
            if background is not None:
                try:
                    from framework.tkinter.core import _to_wx_color
                    background_wx = _to_wx_color(background)
                    if hasattr(self._wx, "SetItemBackgroundColour"):
                        self._wx.SetItemBackgroundColour(wx_item, background_wx)
                    else:
                        self._wx.SetItemData(wx_item, wx.ColourData())
                except (TclError, AttributeError):
                    pass
        return None

    tag_config = tag_configure

    def focus(self, iid: Optional[str] = None):
        if iid is not None:
            self.selection_set(iid)
            return None
        selection = self.selection()
        return selection[0] if selection else ""

    def index(self, iid: str) -> int:
        parent = self.parent(iid)
        return self.get_children(parent).index(str(iid))

    def _set_show(self, value) -> None:
        if isinstance(value, str):
            value = value.split()
        value = tuple(str(v) for v in value)
        if not set(value) <= {"tree", "headings"}:
            raise TclError(f"bad show value {value!r}")
        self._options["show"] = value

    def _set_height(self, value) -> None:
        self._options["height"] = int(value)

    def _set_yscrollcommand(self, value) -> None:
        if value is not None and not callable(value):
            raise TclError("yscrollcommand must be callable")
        self._options["yscrollcommand"] = value


class ListView(BaseWidget):
    """Report-mode ``wx.ListCtrl`` (framework extension in Tkinter style)."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._iid_map: Dict[str, int] = {}
        self._iid_counter = 0
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.ListCtrl(parent, style=wx.LC_REPORT)
        self._wx.Bind(wx.EVT_LIST_ITEM_SELECTED, self._on_select)

    def _on_select(self, event) -> None:
        self._fire_virtual("<<ListboxSelect>>")
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    def insert(self, parent: str = "", index="end", iid=None, text: str = "",
               values=(), **kw) -> str:
        if parent not in ("", "root"):
            raise TclError("listview insert: only top-level rows are supported")
        if iid is None:
            self._iid_counter += 1
            iid = f"R{self._iid_counter:03d}"
        row_index = self._wx.GetItemCount() if index == "end" else int(index)
        values = tuple(values)
        while self._wx.GetColumnCount() < len(values) + 1:
            self._wx.InsertColumn(self._wx.GetColumnCount(),
                                  f"column{self._wx.GetColumnCount()}")
        position = self._wx.InsertItem(row_index, str(text))
        for offset, value in enumerate(values):
            self._wx.SetItem(position, offset + 1, str(value))
        self._iid_map[str(iid)] = position
        return str(iid)

    def get(self, iid: str, column=None):
        position = self._iid_map.get(str(iid))
        if position is None:
            raise TclError(f"row {iid!r} does not exist")
        if column is not None:
            return self._wx.GetItemText(position, int(column))
        return tuple(
            self._wx.GetItemText(position, c) for c in range(self._wx.GetColumnCount())
        )

    def delete(self, *iids) -> None:
        for iid in iids:
            position = self._iid_map.pop(str(iid), None)
            if position is None:
                raise TclError(f"row {iid!r} does not exist")
            self._wx.DeleteItem(position)

    def selection(self) -> Tuple[str, ...]:
        result = []
        position = self._wx.GetFirstSelected()
        while position != -1:
            result.append(self._reverse_map.get(position, ""))
            position = self._wx.GetNextSelected(position)
        return tuple(result)

    @property
    def _reverse_map(self) -> Dict[int, str]:
        return {position: iid for iid, position in self._iid_map.items()}

    def configure_column(self, index: int, text: Optional[str] = None,
                         width: Optional[int] = None, anchor=None) -> None:
        if text is not None:
            self._wx.InsertColumn(index, str(text))
        if width is not None:
            self._wx.SetColumnWidth(index, _dip(self._wx, int(width)))


class Menu(Misc):
    """Tk Menu: top-level menubar or attached submenu, on wx.Menu."""

    def __init__(self, master=None, cnf: Optional[dict] = None, tearoff: int = 0, **kw):
        self.master = master
        self._options: Dict[str, Any] = {"tearoff": bool(tearoff)}
        self._entries: List[Dict[str, Any]] = []
        self._wx_menu = wx.Menu()
        self._is_menubar = isinstance(master, (Tk, Toplevel))
        self._menubar = None
        if self._is_menubar:
            self._menubar = wx.MenuBar()
        merged = dict(cnf or {})
        merged.update(kw)
        self.configure_menu(merged)

    @property
    def wx_menu(self):
        return self._wx_menu

    def configure_menu(self, cnf: Optional[dict] = None, **kw) -> None:
        merged = dict(cnf or {})
        merged.update(kw)
        for name, value in merged.items():
            key = name.lstrip("-")
            if key == "tearoff":
                if value:
                    raise TclError("tearoff menus are not supported")
                self._options["tearoff"] = False
            elif key == "title":
                self._options["title"] = str(value)
            elif key == "postcommand":
                if not callable(value):
                    raise TclError("postcommand must be callable")
                self._options["postcommand"] = value
            else:
                raise TclError(f"unknown menu option {key!r}")

    config = configure_menu

    def add_command(self, cnf: Optional[dict] = None, **kw) -> None:
        options = dict(cnf or {})
        options.update(kw)
        label = str(options.get("label", ""))
        command = options.get("command")
        accelerator = options.get("accelerator")
        entry_id = self._wx_menu.Append(wx.ID_ANY, self._format_label(label, accelerator))
        if command is not None:
            if not callable(command):
                raise TclError("menu command must be callable")
            self._wx_menu.Bind(wx.EVT_MENU,
                               lambda event, cb=command: (cb(), event.Skip())[1],
                               entry_id)
        self._entries.append({"type": "command", "label": label,
                              "command": command, "wx_item": entry_id})

    def add_cascade(self, cnf: Optional[dict] = None, **kw) -> None:
        options = dict(cnf or {})
        options.update(kw)
        menu = options.get("menu")
        label = str(options.get("label", ""))
        if menu is None or not isinstance(menu, Menu):
            raise TclError("add_cascade requires menu=<tk.Menu instance>")
        if self._is_menubar:
            self._menubar.Append(menu.wx_menu, label)
        else:
            self._wx_menu.AppendSubMenu(menu.wx_menu, label)
        self._entries.append({"type": "cascade", "label": label, "menu": menu})

    def add_separator(self) -> None:
        self._wx_menu.AppendSeparator()
        self._entries.append({"type": "separator"})

    def add_checkbutton(self, cnf: Optional[dict] = None, **kw) -> None:
        options = dict(cnf or {})
        options.update(kw)
        label = str(options.get("label", ""))
        command = options.get("command")
        entry_id = self._wx_menu.AppendCheckItem(wx.ID_ANY, label)
        if command is not None:
            self._wx_menu.Bind(wx.EVT_MENU,
                               lambda event, cb=command: (cb(), event.Skip())[1],
                               entry_id)
        self._entries.append({"type": "checkbutton", "label": label,
                              "command": command, "wx_item": entry_id})

    def add_radiobutton(self, cnf: Optional[dict] = None, **kw) -> None:
        options = dict(cnf or {})
        options.update(kw)
        label = str(options.get("label", ""))
        command = options.get("command")
        entry_id = self._wx_menu.AppendRadioItem(wx.ID_ANY, label)
        if command is not None:
            self._wx_menu.Bind(wx.EVT_MENU,
                               lambda event, cb=command: (cb(), event.Skip())[1],
                               entry_id)
        self._entries.append({"type": "radiobutton", "label": label,
                              "command": command, "wx_item": entry_id})

    def add(self, kind: str, cnf: Optional[dict] = None, **kw) -> None:
        mapping = {
            "command": self.add_command,
            "cascade": self.add_cascade,
            "separator": self.add_separator,
            "checkbutton": self.add_checkbutton,
            "radiobutton": self.add_radiobutton,
        }
        if kind not in mapping:
            raise TclError(f"unsupported menu entry kind {kind!r}")
        mapping[kind](cnf, **kw)

    def entryconfig(self, index: int, cnf: Optional[dict] = None, **kw) -> None:
        if not 0 <= int(index) < len(self._entries):
            raise TclError(f"bad menu entry index {index!r}")
        entry = self._entries[int(index)]
        options = dict(cnf or {})
        options.update(kw)
        if "label" in options:
            entry["label"] = str(options["label"])
            if entry.get("wx_item") is not None:
                entry["wx_item"].SetItemLabel(str(options["label"]))
        if "command" in options:
            if not callable(options["command"]):
                raise TclError("command must be callable")
            entry["command"] = options["command"]
        if "state" in options:
            state = str(options["state"]).lower()
            if entry.get("wx_item") is not None:
                entry["wx_item"].Enable(state != "disabled")

    entryconfigure = entryconfig

    def entrycget(self, index: int, option: str):
        if not 0 <= int(index) < len(self._entries):
            raise TclError(f"bad menu entry index {index!r}")
        entry = self._entries[int(index)]
        key = option.lstrip("-")
        if key not in entry:
            raise TclError(f"unknown option {option!r} for menu entry")
        return entry[key]

    def type(self, index: int) -> str:
        if not 0 <= int(index) < len(self._entries):
            raise TclError(f"bad menu entry index {index!r}")
        return self._entries[int(index)]["type"]

    def yposition(self, index: int) -> int:
        return 0

    def index(self, label_or_index=None):
        if label_or_index is None:
            return len(self._entries) - 1 if self._entries else None
        if isinstance(label_or_index, int) or (
                isinstance(label_or_index, str) and label_or_index.isdigit()):
            position = int(label_or_index)
            if not 0 <= position < len(self._entries):
                raise TclError(f"bad menu entry index {position!r}")
            return position
        for position, entry in enumerate(self._entries):
            if entry.get("label") == label_or_index:
                return position
        raise TclError(f"no menu entry labelled {label_or_index!r}")

    def delete(self, index1: int, index2: Optional[int] = None) -> None:
        first = int(index1)
        last = int(index2) if index2 is not None else first
        for position in range(last, first - 1, -1):
            entry = self._entries[position]
            if entry.get("wx_item") is not None:
                self._wx_menu.Remove(entry["wx_item"])
            self._entries.pop(position)

    def invoke(self, index: int) -> None:
        entry = self._entries[int(index)]
        command = entry.get("command")
        if command is not None:
            command()

    def post(self, x: int, y: int) -> None:
        postcommand = self._options.get("postcommand")
        if postcommand is not None:
            postcommand()
        root = self._root()
        root.wx_window.PopupMenu(self._wx_menu, wx.Point(int(x), int(y)))

    def unpost(self) -> None:
        pass

    def _root(self):
        widget = self.master
        while widget is not None and getattr(widget, "master", None) is not None:
            widget = widget.master
        return widget

    def attach_to_root(self, root) -> None:
        """Install this menu as the menubar of a Tk/Toplevel window."""
        if not self._is_menubar:
            raise TclError("only menus whose master is a window can be a menubar")
        root.wx_window.SetMenuBar(self._menubar)

    @staticmethod
    def _format_label(label: str, accelerator: Optional[str]) -> str:
        if accelerator:
            return f"{label}\t{accelerator}"
        return label


class Menubutton(Button):
    """Button that pops up a wx.Menu (wx.MenuButton is not built on all ports)."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._menu = None
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Button(parent, label="")
        self._wx.Bind(wx.EVT_BUTTON, self._on_menu_button)

    def _on_menu_button(self, event) -> None:
        menu = self._options.get("menu")
        if menu is not None and isinstance(menu, Menu):
            self.wx_window.PopupMenu(menu.wx_menu)
        event.Skip()

    def _set_menu(self, value) -> None:
        if value is not None and not isinstance(value, Menu):
            raise TclError("menu must be a tk.Menu")
        self._options["menu"] = value


class OptionMenu(BaseWidget):
    """``wx.Choice``."""

    def __init__(self, master, variable, *values, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._syncing = False
        self._options["variable"] = variable
        self._options["values"] = [str(v) for v in values]
        merged = dict(cnf or {})
        merged.update(kw)
        self._apply_values()
        self.configure(merged)
        self._set_variable(variable)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.Choice(parent, choices=[])
        self._wx.Bind(wx.EVT_CHOICE, self._on_choice)

    def _on_choice(self, event) -> None:
        var = self._options.get("variable")
        if var is not None and not self._syncing:
            var.set(self._wx.GetStringSelection())
        event.Skip()

    def _apply_values(self) -> None:
        self._wx.Set(self._options["values"])

    def _set_variable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is not None and not isinstance(var, Variable):
            raise TclError("variable must be a Variable")
        self._options["variable"] = var
        if var is not None:
            var._register_observer(self)
            self._syncing = True
            try:
                self._wx.SetStringSelection(str(var.get()))
            finally:
                self._syncing = False

    def variable_changed(self, var) -> None:
        if self._options.get("variable") is var:
            self._syncing = True
            try:
                self._wx.SetStringSelection(str(var.get()))
            finally:
                self._syncing = False

    def set_values(self, *values) -> None:
        self._options["values"] = [str(v) for v in values]
        self._apply_values()
        self._relayout()

    def get(self):
        return self._wx.GetStringSelection()


class StatusBar(BaseWidget):
    """Bottom dock bar with message fields (``wx.StatusBar``).

    Field 0 is the main message area; extra fields host indicators such as
    clocks or modes. Use :meth:`fields` to set the count, :meth:`set` and
    :meth:`text` to write and read field text. The grip at the right edge
    resizes the window, matching a classic Tk status bar composition.
    """

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.StatusBar(parent, style=wx.STB_SIZEGRIP)

    def fields(self, count: Optional[int] = None):
        if count is None:
            return self._wx.GetFieldsCount()
        count = int(count)
        if count < 1:
            raise TclError("a status bar needs at least one field")
        self._wx.SetFieldsCount(count)
        return None

    def set(self, text: str, index: int = 0) -> None:
        self._wx.SetStatusText(str(text), int(index))

    def text(self, index: int = 0) -> str:
        return self._wx.GetStatusText(int(index))

    def widths(self, spec) -> None:
        widths = [int(value) for value in spec]
        self._wx.SetStatusWidths(widths)


Panedwindow = PanedWindow


class Sizegrip(BaseWidget):
    """Bottom-right drag handle that resizes the toplevel window.

    wx has no native sizegrip outside status bars; the grip is painted as
    diagonal ridges and B1-Motion resizes the nearest toplevel, matching
    ttk.Sizegrip's behaviour.
    """

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = _SizegripWindow(parent)


class _SizegripWindow(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, size=(FromDIP(parent, 16), FromDIP(parent, 16)))
        self.SetCursor(wx.Cursor(wx.CURSOR_SIZENWSE))
        self._drag_origin = None
        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_press)
        self.Bind(wx.EVT_MOTION, self._on_motion)

    def _on_paint(self, event) -> None:
        dc = wx.AutoBufferedPaintDC(self)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        dc.SetPen(wx.Pen(wx.Colour(128, 128, 128), 1))
        size = self.GetClientSize()
        for offset in range(3, max(4, size.width), 4):
            dc.DrawLine(size.width - offset, size.height,
                        size.width, size.height - offset)

    def _on_press(self, event) -> None:
        self._drag_origin = (event.GetPosition().x, event.GetPosition().y)
        event.Skip()

    def _on_motion(self, event) -> None:
        if self._drag_origin is None or not event.LeftIsDown():
            event.Skip()
            return
        pos = self._drag_origin
        screen = self.ClientToScreen(event.GetPosition())
        origin = self.ClientToScreen(wx.Point(*pos))
        top = self.GetTopLevelParent()
        if top is not None and isinstance(top, wx.TopLevelWindow):
            size = top.GetSize()
            top.SetSize(wx.Size(max(120, size.width + screen.x - origin.x),
                                max(80, size.height + screen.y - origin.y)))
        event.Skip()


def FromDIP(window, value: int) -> int:
    try:
        return int(window.FromDIP(value))
    except Exception:
        return int(value)


class DatePicker(BaseWidget):
    """``wx.adv.DatePickerCtrl`` with a Tk-flavoured API.

    Values are ISO strings ("YYYY-MM-DD"); ``textvariable`` (a StringVar)
    stays in sync, ``<<DateChanged>>`` fires on user changes.
    """

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        import wx.adv
        parent = self._parent_content_window()
        self._wx = wx.adv.DatePickerCtrl(
            parent, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY)
        self._wx.Bind(wx.adv.EVT_DATE_CHANGED, self._on_change)

    def _on_change(self, event) -> None:
        if getattr(self, "_syncing", False):
            event.Skip()
            return
        self._fire_virtual("<<DateChanged>>")
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    def get(self) -> str:
        return self._wx.GetValue().FormatISODate()

    def get_date(self):
        from datetime import date as _date
        value = self._wx.GetValue()
        return _date(value.GetYear(), value.GetMonth() + 1, value.GetDay())

    def set(self, value) -> None:
        self._wx.SetValue(_to_wx_date(value))
        self._push_to_variable()

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not getattr(self, "_syncing", False):
            self._syncing = True
            try:
                var.set(self.get())
            finally:
                self._syncing = False

    def _set_date(self, value) -> None:
        self._wx.SetValue(_to_wx_date(value))

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a StringVar")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        if var.get():
            self._syncing = True
            try:
                self._wx.SetValue(_to_wx_date(var.get()))
            finally:
                self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.SetValue(_to_wx_date(var.get()))
            finally:
                self._syncing = False

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "readonly", "disabled"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")

    def _set_takefocus(self, value) -> None:
        self._options["takefocus"] = value


def _to_wx_date(value) -> "wx.DateTime":
    import wx.adv  # noqa: F401
    if isinstance(value, wx.DateTime):
        return value
    if hasattr(value, "year") and hasattr(value, "month") and hasattr(value, "day"):
        return wx.DateTime.FromDMY(value.day, value.month - 1, value.year)
    text = str(value).strip()
    if text in ("", "now", "today"):
        return wx.DateTime.Now()
    parts = text.replace("/", "-").split("-")
    if len(parts) == 3:
        try:
            year, month, day = (int(p) for p in parts)
        except ValueError:
            raise TclError(f"bad date {value!r}: use YYYY-MM-DD") from None
        import calendar
        if not (1 <= month <= 12 and 1 <= day <= calendar.monthrange(year, month)[1]):
            raise TclError(f"bad date {value!r}: not a real calendar date")
        return wx.DateTime.FromDMY(day, month - 1, year)
    raise TclError(f"bad date {value!r}: use YYYY-MM-DD")


class TimePicker(BaseWidget):
    """``wx.adv.TimePickerCtrl`` with a Tk-flavoured API.

    Values are "HH:MM" or "HH:MM:SS" strings; ``textvariable`` stays in
    sync (always "HH:MM:SS"), ``<<TimeChanged>>`` fires on user changes.
    """

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        import wx.adv
        parent = self._parent_content_window()
        self._wx = wx.adv.TimePickerCtrl(parent)
        self._wx.Bind(wx.adv.EVT_TIME_CHANGED, self._on_change)

    def _on_change(self, event) -> None:
        if getattr(self, "_syncing", False):
            event.Skip()
            return
        self._fire_virtual("<<TimeChanged>>")
        self._push_to_variable()
        command = self._options.get("command")
        if command is not None:
            command()
        event.Skip()

    def _fire_virtual(self, name: str) -> None:
        if self._bridge is not None:
            self._bridge.generate(name)

    def get(self) -> str:
        return self._wx.GetValue().FormatISOTime()

    def get_time(self):
        from datetime import time as _time
        value = self._wx.GetValue()
        return _time(value.GetHour(), value.GetMinute(), value.GetSecond())

    def set(self, value) -> None:
        self._wx.SetValue(_to_wx_time(value))
        self._push_to_variable()

    def _push_to_variable(self) -> None:
        var = self._variable_bindings.get("text")
        if var is not None and not getattr(self, "_syncing", False):
            self._syncing = True
            try:
                var.set(self.get())
            finally:
                self._syncing = False

    def _set_time(self, value) -> None:
        self._wx.SetValue(_to_wx_time(value))

    def _set_textvariable(self, var) -> None:
        from framework.tkinter.variables import Variable
        if var is None:
            old = self._variable_bindings.pop("text", None)
            if old is not None:
                old._unregister_observer(self)
            return
        if not isinstance(var, Variable):
            raise TclError("textvariable must be a StringVar")
        self._variable_bindings["text"] = var
        var._register_observer(self)
        if var.get():
            self._syncing = True
            try:
                self._wx.SetValue(_to_wx_time(var.get()))
            finally:
                self._syncing = False

    def variable_changed(self, var) -> None:
        if self._variable_bindings.get("text") is var:
            self._syncing = True
            try:
                self._wx.SetValue(_to_wx_time(var.get()))
            finally:
                self._syncing = False

    def _set_state(self, value) -> None:
        value = str(value).lower()
        if value not in ("normal", "readonly", "disabled"):
            raise TclError(f"bad state {value!r}")
        self._options["state"] = value
        self._wx.Enable(value != "disabled")

    def _set_takefocus(self, value) -> None:
        self._options["takefocus"] = value


def _to_wx_time(value) -> "wx.DateTime":
    if isinstance(value, wx.DateTime):
        return value
    if hasattr(value, "hour") and hasattr(value, "minute"):
        result = wx.DateTime.Now()
        result.SetHour(int(value.hour))
        result.SetMinute(int(value.minute))
        result.SetSecond(int(getattr(value, "second", 0) or 0))
        return result
    text = str(value).strip()
    if text in ("", "now"):
        return wx.DateTime.Now()
    parts = text.split(":")
    if len(parts) in (2, 3):
        try:
            hour, minute = int(parts[0]), int(parts[1])
            second = int(parts[2]) if len(parts) == 3 else 0
        except ValueError:
            raise TclError(f"bad time {value!r}: use HH:MM or HH:MM:SS") from None
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            raise TclError(f"bad time {value!r}: components out of range")
        result = wx.DateTime.Now()
        result.SetHour(hour)
        result.SetMinute(minute)
        result.SetSecond(second)
        return result
    raise TclError(f"bad time {value!r}: use HH:MM or HH:MM:SS")
