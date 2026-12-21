"""Translation between Tk bind sequences and wxPython event bindings.

Each compat widget keeps ``_bindings: {sequence: [callbacks]}``. When a
sequence is bound, the needed wx event types are (re)bound on the backing
wx window; the handler constructs a Tk-style Event and dispatches to every
matching callback.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

import wx

from framework.common import (
    KEYSYM_TO_KEYCODE,
    EventSpec,
    TclError,
    keysym_for_keycode,
    parse_event_sequence,
)
from framework.tkinter.events import Event

def _wx_bind_types() -> Dict:
    return {
        "button-press": {
            "1": wx.EVT_LEFT_DOWN,
            "2": wx.EVT_MIDDLE_DOWN,
            "3": wx.EVT_RIGHT_DOWN,
        },
        "button-release": {
            "1": wx.EVT_LEFT_UP,
            "2": wx.EVT_MIDDLE_UP,
            "3": wx.EVT_RIGHT_UP,
        },
    }


_SINGLE_TYPE_EVENTS = {
    "motion": wx.EVT_MOTION,
    "enter": wx.EVT_ENTER_WINDOW,
    "leave": wx.EVT_LEAVE_WINDOW,
    "focus-in": wx.EVT_SET_FOCUS,
    "focus-out": wx.EVT_KILL_FOCUS,
    "configure": wx.EVT_SIZE,
    "destroy": wx.EVT_WINDOW_DESTROY,
    "mousewheel": wx.EVT_MOUSEWHEEL,
}

_KEY_EVENTS = {
    "key-press": wx.EVT_KEY_DOWN,
    "key-release": wx.EVT_KEY_UP,
}

_TYPE_NAMES = {
    "button-press": "ButtonPress",
    "button-release": "ButtonRelease",
    "motion": "Motion",
    "button-motion": "B1-Motion",
    "enter": "Enter",
    "leave": "Leave",
    "focus-in": "FocusIn",
    "focus-out": "FocusOut",
    "configure": "Configure",
    "destroy": "Destroy",
    "mousewheel": "MouseWheel",
    "key-press": "KeyPress",
    "key-release": "KeyRelease",
    "map": "Map",
    "unmap": "Unmap",
}


def button_number(spec: EventSpec) -> str:
    detail = spec.detail
    if detail.isdigit():
        return detail
    tail = detail.rsplit("-", 1)[-1]
    if tail.isdigit():
        return tail
    if spec.modifiers and spec.modifiers[-1] in ("1", "2", "3"):
        return spec.modifiers[-1]
    return "1"


def _keysym_of(spec: EventSpec) -> Optional[str]:
    """Return the keysym a key spec filters on, or None for 'any key'."""
    detail = spec.detail.lower()
    if detail in ("key", "keypress", "keyrelease"):
        return None
    for prefix in ("key-", "keypress-", "keyrelease-"):
        if detail.startswith(prefix):
            return detail[len(prefix):]
    if detail in ("return", "escape", "space", "backspace", "tab", "delete"):
        return detail
    return detail  # bare keysym such as <a> or <F1>


def make_event(wx_event, widget, type_name: str) -> Event:
    """Build a Tk-style Event from a wx event."""
    ev = Event(widget=widget, type=type_name)
    try:
        pos = wx_event.GetPosition()
        ev.x, ev.y = pos.x, pos.y
        root = wx_event.GetEventObject()
        if isinstance(root, wx.Window):
            scr = root.ClientToScreen(pos)
            ev.x_root, ev.y_root = scr.x, scr.y
    except AttributeError:
        pass
    if isinstance(wx_event, wx.KeyEvent):
        uni = wx_event.GetUnicodeKey()
        ev.keycode = wx_event.GetKeyCode()
        ev.char = chr(uni) if 32 <= uni < 0x110000 else ""
        ev.keysym = keysym_for_keycode(ev.keycode, ev.char)
    if isinstance(wx_event, wx.MouseEvent):
        ev.num = {wx.MOUSE_BTN_LEFT: 1, wx.MOUSE_BTN_MIDDLE: 2, wx.MOUSE_BTN_RIGHT: 3}.get(
            wx_event.GetButton(), 0)
    if isinstance(wx_event, wx.MouseEvent) and wx_event.GetEventType() == wx.EVT_MOUSEWHEEL.typeId:
        ev.delta = wx_event.GetWheelRotation()
    try:
        ev.state = (4 if wx_event.ControlDown() else 0)
        ev.state |= (1 if wx_event.ShiftDown() else 0)
        ev.state |= (8 if wx_event.AltDown() else 0) if hasattr(wx_event, "AltDown") else 0
    except AttributeError:
        pass
    return ev


def _modifiers_match(spec: EventSpec, wx_event) -> bool:
    need = set(spec.modifiers) & {"ctrl", "shift", "alt", "command"}
    if not need:
        return True
    try:
        checks = {
            "ctrl": wx_event.ControlDown(),
            "shift": wx_event.ShiftDown(),
            "alt": wx_event.AltDown() or (hasattr(wx_event, "MetaDown") and wx_event.MetaDown()),
            "command": hasattr(wx_event, "MetaDown") and wx_event.MetaDown(),
        }
    except AttributeError:
        return True
    return all(checks[m] for m in need)


class WxEventBridge:
    """Manages wx bindings for one compat widget."""

    def __init__(self, widget):
        self.widget = widget
        self.bindings: Dict[str, List[Callable]] = {}
        self.specs: Dict[str, EventSpec] = {}
        self._bound_wx: Dict[wx.PyEventBinder, List[EventSpec]] = {}

    # -- bind API -----------------------------------------------------------

    def bind(self, sequence: str, func: Callable, add: str = "+") -> str:
        if func is None:
            return self.unbind(sequence)
        spec = parse_event_sequence(sequence)
        if add in (None, "", "0", 0, False):
            self.bindings[spec.sequence] = []
        self.bindings.setdefault(spec.sequence, []).append(func)
        self.specs[spec.sequence] = spec
        self._ensure_wx_binding(spec)
        return sequence

    def unbind(self, sequence: str, funcid: Optional[str] = None) -> str:
        if sequence not in self.bindings:
            return sequence
        if funcid is None:
            self.bindings.pop(sequence, None)
        else:
            self.bindings[sequence] = [
                f for f in self.bindings.get(sequence, [])
                if getattr(f, "__name__", "") != funcid
            ]
            if not self.bindings[sequence]:
                self.bindings.pop(sequence)
        return sequence

    # -- wx wiring ----------------------------------------------------------

    def _ensure_wx_binding(self, spec: EventSpec) -> None:
        window = self.widget.wx_window
        if window is None:
            return
        if spec.name == "virtual":
            return
        needed = self._wx_binders(spec)
        for binder in needed:
            if binder in self._bound_wx:
                if spec not in self._bound_wx[binder]:
                    self._bound_wx[binder].append(spec)
                continue
            self._bound_wx[binder] = [spec]
            window.Bind(binder, self._make_handler(binder))

    def _wx_binders(self, spec: EventSpec) -> List[wx.PyEventBinder]:
        if spec.name == "button-press":
            if "double" in spec.modifiers:
                button = button_number(spec)
                dclick = {1: wx.EVT_LEFT_DCLICK, 2: wx.EVT_MIDDLE_DCLICK,
                          3: wx.EVT_RIGHT_DCLICK}
                return [dclick[int(button)]]
            return [_wx_bind_types()["button-press"][button_number(spec)]]
        if spec.name == "button-release":
            return [_wx_bind_types()["button-release"][button_number(spec)]]
        if spec.name == "button-motion":
            return [wx.EVT_MOTION]
        if spec.name in _KEY_EVENTS:
            return [_KEY_EVENTS[spec.name]]
        if spec.name == "map":
            return [wx.EVT_SHOW]
        if spec.name == "unmap":
            return [wx.EVT_SHOW]
        binder = _SINGLE_TYPE_EVENTS.get(spec.name)
        if binder is None:
            raise TclError(f"no wx binding available for event {spec.sequence!r}")
        return [binder]

    def _make_handler(self, binder: wx.PyEventBinder) -> Callable:
        def handler(wx_event):
            specs = self._bound_wx.get(binder, [])
            handled = False
            stop_propagation = False
            for spec in list(specs):
                callbacks = self.bindings.get(spec.sequence, [])
                if not callbacks or not self._matches(spec, wx_event):
                    continue
                type_name = _TYPE_NAMES.get(spec.name, spec.name)
                tk_event = make_event(wx_event, self.widget, type_name)
                if spec.name == "button-motion":
                    tk_event.num = int(button_number(spec))
                if spec.name in ("key-press", "key-release"):
                    tk_event.type = "2" if spec.name == "key-press" else "3"
                for callback in list(callbacks):
                    result = callback(tk_event)
                    if result == "break":
                        stop_propagation = True
                        break
                handled = True
                if stop_propagation:
                    break
            if not handled:
                wx_event.Skip()
            elif stop_propagation:
                pass
            else:
                wx_event.Skip()
        return handler

    def _matches(self, spec: EventSpec, wx_event) -> bool:
        if not _modifiers_match(spec, wx_event):
            return False
        if spec.name == "map":
            return bool(wx_event.IsShown()) if hasattr(wx_event, "IsShown") else True
        if spec.name == "unmap":
            return not wx_event.IsShown() if hasattr(wx_event, "IsShown") else True
        if spec.name in ("key-press", "key-release"):
            want = _keysym_of(spec)
            if want is None:
                return True
            try:
                uni = wx_event.GetUnicodeKey()
                char = chr(uni) if 32 <= uni < 0x110000 else ""
            except AttributeError:
                char = ""
            current = keysym_for_keycode(wx_event.GetKeyCode(), char)
            if current != want:
                return False
        if spec.name == "button-press" and "double" not in spec.modifiers:
            return True
        if spec.name == "button-motion":
            down = {1: wx_event.LeftIsDown, 2: wx_event.MiddleIsDown,
                    3: wx_event.RightIsDown}
            check = down.get(int(button_number(spec)))
            return bool(check()) if check is not None else True
        return True

    # -- event_generate -----------------------------------------------------

    def generate(self, sequence: str, **kw) -> None:
        spec = parse_event_sequence(sequence)
        callbacks = self.bindings.get(spec.sequence, [])
        if spec.name == "virtual" and not callbacks:
            return
        ev = Event(widget=self.widget, type=_TYPE_NAMES.get(spec.name, spec.name), **kw)
        if spec.name == "button-press":
            ev.num = int(button_number(spec))
        if spec.name == "button-motion":
            ev.num = int(button_number(spec))
        if spec.name in ("key-press", "key-release"):
            ev.keysym = _keysym_of(spec) or "unknown"
            ev.keycode = _KEYCODE_LOOKUP.get(ev.keysym, 0)
            if ev.keysym and len(ev.keysym) == 1:
                ev.char = ev.keysym
        for callback in list(callbacks):
            callback(ev)


_KEYCODE_LOOKUP = dict(KEYSYM_TO_KEYCODE)


def refresh_bindings(widget) -> None:
    """Re-wire wx bindings after the underlying wx window changes."""
    bridge = getattr(widget, "_bridge", None)
    if bridge is None:
        return
    for spec in list(bridge.specs.values()):
        bridge._ensure_wx_binding(spec)
