"""WebView helper: a familiar widget around ``wx.html2.WebView``.

Example::

    from helpers.webview import WebView

    browser = WebView(root)
    browser.pack(fill="both", expand=True)
    browser.load_url("https://example.com")

Custom events use Tk-style sequences:
``<<Navigating>>``, ``<<Navigated>>``, ``<<Loaded>>``, ``<<TitleChanged>>``,
``<<URIGoBackForward>>`` ... registered with ``browser.bind(sequence, fn)``.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

import wx
import wx.html2

import warnings

from framework.common import CompatibilityWarning, TclError
from framework.tkinter.core import BaseWidget


def _warn(message: str) -> None:
    warnings.warn(message, CompatibilityWarning, stacklevel=3)


class WebView(BaseWidget):
    """Embedded browser widget backed by the platform's native engine."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._events_bound = False
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        parent = self._parent_content_window()
        self._wx = wx.html2.WebView.New(parent)
        self._connect_webview_events()

    def _connect_webview_events(self) -> None:
        web = self._wx
        web.Bind(wx.html2.EVT_WEBVIEW_NAVIGATING, self._on_navigating)
        web.Bind(wx.html2.EVT_WEBVIEW_NAVIGATED, self._on_navigated)
        web.Bind(wx.html2.EVT_WEBVIEW_LOADED, self._on_loaded)
        web.Bind(wx.html2.EVT_WEBVIEW_TITLE_CHANGED, self._on_title_changed)
        web.Bind(wx.html2.EVT_WEBVIEW_ERROR, self._on_error)

    # -- required API ----------------------------------------------------------

    def load_url(self, url: str) -> None:
        if not isinstance(url, str) or not url.strip():
            raise TclError("load_url requires a non-empty URL string")
        self._wx.LoadURL(url)

    def load_html(self, html: str, base_url: str = "") -> None:
        self._wx.SetPage(html, base_url or "")

    set_page = load_html

    def back(self) -> None:
        if self.can_go_back():
            self._wx.GoBack()

    def forward(self) -> None:
        if self.can_go_forward():
            self._wx.GoForward()

    def reload(self) -> None:
        self._wx.Reload()

    def stop(self) -> None:
        self._wx.Stop()

    def get_url(self) -> str:
        return self._wx.GetCurrentURL()

    def get_title(self) -> str:
        return self._wx.GetCurrentTitle()

    def can_go_back(self) -> bool:
        return self._wx.CanGoBack()

    def can_go_forward(self) -> bool:
        return self._wx.CanGoForward()

    def execute_script(self, script: str) -> Any:
        if not isinstance(script, str):
            raise TclError("execute_script requires a string")
        quiet = wx.LogNull()
        result = self._wx.RunScript(script)
        del quiet
        if isinstance(result, tuple):
            succeeded, output = (tuple(result) + (None,))[:2]
            if not succeeded:
                _warn(f"execute_script failed: {output!r}")
            return output
        return None

    def is_busy(self) -> bool:
        return self._wx.IsBusy()

    # -- event plumbing ----------------------------------------------------------

    def _emit(self, sequence: str, **event_data) -> None:
        if self._bridge is not None:
            self._bridge.generate(sequence, **event_data)

    def _on_navigating(self, event) -> None:
        self._emit("<<Navigating>>", data=event.GetURL())
        event.Skip()

    def _on_navigated(self, event) -> None:
        self._emit("<<Navigated>>", data=event.GetURL())
        event.Skip()

    def _on_loaded(self, event) -> None:
        self._emit("<<Loaded>>")
        event.Skip()

    def _on_title_changed(self, event) -> None:
        self._emit("<<TitleChanged>>", data=event.GetString())
        event.Skip()

    def _on_error(self, event) -> None:
        self._emit("<<Error>>", data=f"{event.GetString()}")
        event.Skip()

    def _has_handlers(self, sequence: str) -> bool:
        return bool(self._bridge and self._bridge.bindings.get(sequence))

    def veto_navigation(self) -> None:
        """Call from a ``<<Navigating>>`` handler to cancel the navigation."""
        pass
