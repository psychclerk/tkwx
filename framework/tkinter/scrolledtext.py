"""``tkinter.scrolledtext`` compatibility: Text with an attached scrollbar."""

from __future__ import annotations

import wx

from framework.tkinter.widgets import Text, Scrollbar, Frame


class ScrolledText(Frame):
    """A Text widget with a managed vertical scrollbar, like tkinter's."""

    def __init__(self, master=None, cnf=None, **kw):
        self._text = None
        self._scrollbar = None
        Frame.__init__(self, master)
        self._text = Text(self)
        self._scrollbar = Scrollbar(self, orient="vertical",
                                    command=self._text.yview)
        self._text.pack(side="left", fill="both", expand=True)
        self._scrollbar.pack(side="right", fill="y")
        self._text._wx.Bind(wx.EVT_SCROLLWIN, self._on_scroll)
        self.configure(cnf, **kw)

    def _on_scroll(self, event) -> None:
        text_ctrl = self._text._wx
        if event.GetOrientation() == wx.VERTICAL:
            range_ = max(1, text_ctrl.GetScrollRange(wx.VERTICAL))
            pos = text_ctrl.GetScrollPos(wx.VERTICAL)
            thumb = text_ctrl.GetScrollThumb(wx.VERTICAL)
            low = pos / range_
            high = min(1.0, (pos + thumb) / range_)
            self._scrollbar.set(low, high)
        event.Skip()

    def __getattr__(self, name):
        if name.startswith("_") or name in ("master", "winfo_exists"):
            raise AttributeError(name)
        return getattr(self._text, name)

    def cget(self, key):
        return self._text.cget(key)

    cget.__doc__ = Text.cget.__doc__

    def configure(self, cnf=None, **kw):
        if self._text is not None:
            return self._text.configure(cnf, **kw)
        return Frame.configure(self, cnf, **kw)

    config = configure
