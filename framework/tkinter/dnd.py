"""``tkinter.dnd`` compatibility: drag-and-drop between tkwx widgets.

Implements the same source/target protocol as tkinter's dnd module:

- a draggable widget is wrapped in ``Icon(widget)`` or provides
  ``dnd_commit`` itself and is registered with ``Tester``-style binding
  via ``Icon``;
- drop targets implement any of ``dnd_accept(source, event)``,
  ``dnd_enter(source, event)``, ``dnd_motion(source, event)``,
  ``dnd_leave(source, event)`` and ``dnd_commit(source, event)``.

Dragging uses Button-1 press + B1-Motion + ButtonRelease, which the
tkwx event layer fully supports.
"""

from __future__ import annotations

from typing import Optional


def _widget_at(x_root: int, y_root: int):
    from framework.tkinter.core import _WX_WIDGET_REGISTRY
    import wx

    display = wx.GetTopLevelWindows()[0] if wx.GetTopLevelWindows() else None
    if display is None:
        return None
    pointer = wx.GetMousePosition()
    found = wx.FindWindowAtPointer(pointer)
    while found is not None:
        widget = _WX_WIDGET_REGISTRY.get(id(found))
        if widget is not None:
            return widget
        found = found.GetParent()
    return None


def _event_for(widget, x_root: int, y_root: int):
    from framework.tkinter.events import Event
    event = Event(widget=widget, type="DndMotion", x_root=x_root, y_root=y_root,
                  x=0, y=0, num=1)
    try:
        pos = widget.wx_window.ScreenToClient((int(x_root), int(y_root)))
        event.x, event.y = pos.x, pos.y
    except Exception:
        pass
    return event


class DndHandler:
    """Tracks one drag gesture from a press to its release."""

    def __init__(self, source, event):
        self.source = source
        self.target: Optional[object] = None
        self.x_root = event.x_root
        self.y_root = event.y_root
        source.bind("<B1-Motion>", self.on_motion, add="+")
        source.bind("<ButtonRelease-1>", self.on_release, add="+")

    def on_motion(self, event) -> Optional[str]:
        self.x_root, self.y_root = event.x_root, event.y_root
        target = _widget_at(event.x_root, event.y_root)
        if target is self.target:
            if target is not None and hasattr(target, "dnd_motion"):
                target.dnd_motion(self.source, _event_for(target, event.x_root, event.y_root))
            return None
        if self.target is not None and hasattr(self.target, "dnd_leave"):
            self.target.dnd_leave(self.source,
                                  _event_for(self.target, event.x_root, event.y_root))
        self.target = target
        if target is not None and hasattr(target, "dnd_enter"):
            target.dnd_enter(self.source, _event_for(target, event.x_root, event.y_root))
        elif target is not None and hasattr(target, "dnd_accept"):
            target.dnd_accept(self.source, _event_for(target, event.x_root, event.y_root))
        return None

    def on_release(self, event) -> Optional[str]:
        target = self.target or _widget_at(event.x_root, event.y_root)
        if target is not None and hasattr(target, "dnd_commit"):
            target.dnd_commit(self.source, _event_for(target, event.x_root, event.y_root))
        self.target = None
        return None


class Icon:
    """Registers a widget as a drag source (mirrors tkinter.dnd.Icon)."""

    def __init__(self, widget):
        self.widget = widget
        widget.bind("<Button-1>", self.on_press, add="+")

    def on_press(self, event) -> Optional[str]:
        DndHandler(self.widget, event)
        return None


class Tester:
    """Legacy tkinter.dnd helper kept for API familiarity."""

    def __init__(self, root):
        self.root = root
