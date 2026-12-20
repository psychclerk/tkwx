"""Timer implementation for after()/after_cancel().

Callbacks are stored in a due-time queue that is pumped both by a periodic
wx.Timer (while the main loop runs) and by update()/update_idletasks() so
that after() works with or without a running mainloop. Callbacks scheduled
from non-GUI threads are marshalled onto the GUI thread.
"""

from __future__ import annotations

import heapq
import threading
import time
from typing import Callable, List, Optional, Tuple

import wx

from framework.backend.application import get_application

_lock = threading.Lock()
_queue: List[Tuple[float, int, str, Callable, tuple]] = []
_seq = 0
_pump_timer: Optional[wx.Timer] = None


def _next_seq() -> int:
    global _seq
    _seq += 1
    return _seq


def _schedule(milliseconds: int, callback: Callable, args: tuple) -> str:
    ms = int(milliseconds)
    if ms < 0:
        raise ValueError("milliseconds must be >= 0")
    timer_id = f"after#{_next_seq()}"
    due = time.monotonic() + ms / 1000.0
    with _lock:
        heapq.heappush(_queue, (due, _next_seq(), timer_id, callback, args))
    app = get_application()
    if not app.is_main_thread():
        wx.CallAfter(_pump)  # wake the loop so timers don't wait for other events
    else:
        _ensure_pump_timer()
    return timer_id


def after(milliseconds: int, callback: Optional[Callable], *args) -> str:
    if callback is None:
        return after_idle(callback, *args)
    return _schedule(milliseconds, callback, args)


def after_idle(callback: Optional[Callable], *args) -> str:
    return _schedule(0, callback if callback is not None else (lambda *a: None), args)


def after_cancel(timer_id: str) -> None:
    with _lock:
        for index, entry in enumerate(_queue):
            if entry[2] == timer_id:
                _queue[index] = (entry[0], entry[1], entry[2], None, entry[4])
                break


def _pump() -> None:
    """Run every callback whose due time has passed (GUI thread only)."""
    now = time.monotonic()
    while True:
        with _lock:
            if not _queue or _queue[0][0] > now:
                break
            _due, _seq_no, _timer_id, callback, args = heapq.heappop(_queue)
        if callback is None:
            continue  # cancelled
        try:
            callback(*args)
        except Exception:
            raise


def _ensure_pump_timer() -> None:
    global _pump_timer
    if _pump_timer is not None:
        return
    app = wx.GetApp()
    if app is None:
        return

    class _PumpTimer(wx.Timer):
        def __init__(self):
            super().__init__(app)
            self.Start(20)

        def Notify(self):
            _pump()

    _pump_timer = _PumpTimer()


def process_due() -> None:
    """Called by update()/update_idletasks(); must run on the GUI thread."""
    if get_application().is_main_thread():
        _pump()
    else:
        wx.CallAfter(_pump)


def run_in_main_thread(callback: Callable, *args) -> None:
    """Helper for background threads that must touch the GUI."""
    if get_application().is_main_thread():
        callback(*args)
    else:
        wx.CallAfter(callback, *args)
