"""wx.App lifecycle management.

The backend keeps a single wx.App instance. It is created lazily the first
time a Tk/Toplevel (or any widget) is constructed, so importing the
framework has no side effects and requires no display.
"""

from __future__ import annotations

import threading
from typing import Callable, Optional

import wx

from framework.backend.dpi import ensure_process_dpi_awareness, configure_wx_high_dpi

_main_thread: Optional[threading.Thread] = None


class _WxApp(wx.App):
    def __init__(self):
        ensure_process_dpi_awareness()
        configure_wx_high_dpi()
        super().__init__(clearSigInt=True)

    def OnInit(self) -> bool:
        self.SetAppName("tkwx-app")
        return True

    def OnExit(self) -> int:
        return 0


class WxApplication:
    """Owns the wx.App and the main loop."""

    def __init__(self):
        global _main_thread
        self.app = _WxApp()
        self._mainloop_running = False
        self._root: Optional[wx.Frame] = None
        self._exit_when_root_destroyed = True
        if _main_thread is None:
            _main_thread = threading.current_thread()

    # -- top window bookkeeping --------------------------------------------

    def set_root(self, frame: wx.Frame) -> None:
        self._root = frame
        self.app.SetTopWindow(frame)

    def top_window(self):
        return self.app.GetTopWindow()

    # -- loop ---------------------------------------------------------------

    def run_mainloop(self, n: int = 0) -> None:
        from framework.backend.timers import _ensure_pump_timer
        if self._mainloop_running:
            raise RuntimeError("mainloop is already running")
        _ensure_pump_timer()
        self._mainloop_running = True
        try:
            self.app.MainLoop()
        finally:
            self._mainloop_running = False

    @property
    def mainloop_running(self) -> bool:
        return self._mainloop_running

    def quit(self) -> None:
        """Exit the main loop (equivalent to Tk's quit())."""
        if self.app and self.app.IsMainLoopRunning():
            self.app.ExitMainLoop()

    def update(self) -> None:
        """Process all currently pending events (equivalent to update())."""
        from framework.backend.timers import process_due
        app = wx.GetApp()
        if app is None:
            return
        try:
            while app.HasPendingEvents():
                app.ProcessPendingEvents()
        except RuntimeError:
            pass
        process_due()

    def update_idletasks(self) -> None:
        """Flush geometry and paint layout work."""
        from framework.backend.timers import process_due
        app = wx.GetApp()
        if app is None:
            return
        try:
            app.ProcessPendingEvents()
        except RuntimeError:
            pass
        process_due()

    def destroy(self) -> None:
        if self.app is not None:
            if self.app.IsMainLoopRunning():
                self.app.ExitMainLoop()

    def is_main_thread(self) -> bool:
        return threading.current_thread() is _main_thread


_application: Optional[WxApplication] = None


def get_application() -> WxApplication:
    """Return (creating on first use) the shared WxApplication."""
    global _application
    if _application is None or _application.app is None or not _application.app:
        _application = WxApplication()
    return _application


def peek_application() -> Optional[WxApplication]:
    return _application


def call_after(callback: Callable, *args) -> None:
    """Schedule a callback on the GUI thread (thread-safe)."""
    wx.CallAfter(callback, *args)
