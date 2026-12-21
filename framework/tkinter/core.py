"""Core of the Tkinter compatibility layer: widget base, configuration
system, Tk and Toplevel windows."""

from __future__ import annotations

import warnings
from typing import Any, Callable, Dict, List, Optional, Tuple

import wx

from framework.backend.application import get_application, peek_application
from framework.backend.events import WxEventBridge
from framework.backend.layout import pad_border_flags, pad_total
from framework.backend.timers import after as _after
from framework.backend.timers import after_cancel as _after_cancel
from framework.backend.window import WxFrame
from framework.common import (
    CompatibilityWarning,
    GeometryError,
    TclError,
    parse_geometry,
)
from framework.tkinter.events import Event
from framework.tkinter.fonts import to_wx_font

_DPI_LISTENER_ATTACHED = False

_UNSET = object()


def _warn(message: str) -> None:
    warnings.warn(message, CompatibilityWarning, stacklevel=3)


class Misc:
    """Behaviour shared by all widgets: binds, winfo, and common options."""

    master: Optional["BaseWidget"] = None
    _tk: Optional["Tk"] = None

    # ------------------------------------------------------------------ bind

    def bind(self, sequence: str, func: Optional[Callable], add: str = "+") -> str:
        if getattr(self, "_bridge", None) is None:
            self._bridge = WxEventBridge(self)
        return self._bridge.bind(sequence, func, add)

    def unbind(self, sequence: str, funcid: Optional[str] = None) -> str:
        if getattr(self, "_bridge", None) is not None:
            return self._bridge.unbind(sequence, funcid)
        return sequence

    def bind_all(self, sequence: str, func: Optional[Callable], add: str = "+") -> str:
        root = self.winfo_toplevel()
        return root.bind(sequence, func, add)

    def unbind_all(self, sequence: str) -> None:
        root = self.winfo_toplevel()
        root.unbind(sequence)

    def event_generate(self, sequence: str, **kw) -> None:
        if getattr(self, "_bridge", None) is None:
            raise TclError(f"no handlers bound on {self!r}")
        self._bridge.generate(sequence, **kw)

    # ------------------------------------------------------------------ winfo

    def winfo_width(self) -> int:
        return self._wx_size().width

    def winfo_height(self) -> int:
        return self._wx_size().height

    def winfo_x(self) -> int:
        return self.wx_window.GetPosition().x

    def winfo_y(self) -> int:
        return self.wx_window.GetPosition().y

    def winfo_rootx(self) -> int:
        return self.wx_window.GetScreenPosition().x

    def winfo_rooty(self) -> int:
        return self.wx_window.GetScreenPosition().y

    def winfo_reqwidth(self) -> int:
        best = self.wx_window.GetBestSize()
        return best.width

    def winfo_reqheight(self) -> int:
        best = self.wx_window.GetBestSize()
        return best.height

    def winfo_ismapped(self) -> bool:
        return bool(self.wx_window and self.wx_window.IsShownOnScreen())

    def reset_content_sizer(self) -> None:
        from framework.backend.layout import reset_container_sizer
        content = self.content_window
        if content is not None and content:
            reset_container_sizer(content)
        self._content_sizer = None

    def set_content_sizer(self, sizer) -> None:
        content = self.content_window
        if content is None or not content:
            return
        if getattr(self, "_content_sizer", None) is not None:
            self._content_sizer.Add(sizer, 1, wx.EXPAND)
            return
        content.SetSizer(sizer, True)

    def winfo_exists(self) -> bool:
        return bool(getattr(self, "_wx", None)) and self._wx

    def winfo_children(self) -> List["BaseWidget"]:
        return list(getattr(self, "_children", []))

    def winfo_parent(self) -> Optional["BaseWidget"]:
        return self.master

    def winfo_toplevel(self) -> "Tk":
        widget = self
        while getattr(widget, "master", None) is not None:
            widget = widget.master
        return widget

    def winfo_manager(self) -> str:
        managed_by = getattr(self, "_managed_by", None)
        if managed_by is not None:
            return type(managed_by).__name__.lower().replace("manager", "")
        return getattr(self, "_manager", "")

    def winfo_screenwidth(self) -> int:
        size = wx.GetDisplaySize()
        return size.width

    def winfo_screenheight(self) -> int:
        size = wx.GetDisplaySize()
        return size.height

    def winfo_pointerx(self) -> int:
        return wx.GetMousePosition().x

    def winfo_pointery(self) -> int:
        return wx.GetMousePosition().y

    def winfo_pointerxy(self):
        position = wx.GetMousePosition()
        return (position.x, position.y)

    def winfo_containing(self, x=None, y=None) -> Optional["BaseWidget"]:
        if x is None or y is None:
            found = wx.FindWindowAtPointer()
            if isinstance(found, tuple):
                found = found[0]
        else:
            point = wx.Point(int(x), int(y))
            found = None
            for top in wx.GetTopLevelWindows():
                if top.GetScreenRect().Contains(point):
                    found = _deepest_child_at(top, point)
                    break
        while found is not None:
            widget = _WX_WIDGET_REGISTRY.get(id(found))
            if widget is not None:
                return widget
            found = found.GetParent()
        return None


    def focus_set(self) -> None:
        window = getattr(self, "_wx", None)
        if window is not None:
            window.SetFocus()

    focus_force = focus_set

    def clipboard_clear(self) -> None:
        self.winfo_toplevel().clipboard_clear()

    def clipboard_append(self, string: str) -> None:
        self.winfo_toplevel().clipboard_append(string)

    def clipboard_get(self) -> str:
        return self.winfo_toplevel().clipboard_get()

    def _wx_size(self) -> wx.Size:
        return self.wx_window.GetSize()

    # -------------------------------------------------------------- lifecycle

    def _mark_destroyed(self) -> None:
        """Bookkeeping-only teardown used when wx destroys the window tree."""
        for child in list(getattr(self, "_children", [])):
            child._mark_destroyed()
        self._children = []
        for var in list(getattr(self, "_variable_bindings", {}).values()):
            var._unregister_observer(self)
        getattr(self, "_variable_bindings", {}).clear()
        wx_window = getattr(self, "_wx", None)
        if wx_window is not None:
            _WX_WIDGET_REGISTRY.pop(id(wx_window), None)
        self._wx = None

    def destroy(self) -> None:
        for child in list(getattr(self, "_children", [])):
            child._mark_destroyed()
        self._children = []
        for var in list(getattr(self, "_variable_bindings", {}).values()):
            var._unregister_observer(self)
        self._variable_bindings = {}
        if getattr(self, "master", None) is not None:
            master = self.master
            if self in getattr(master, "_children", []):
                master._children.remove(self)
            for manager in ("_pack_manager", "_grid_manager", "_place_manager"):
                mgr = getattr(master, manager, None)
                if mgr is not None:
                    mgr.forget(self, silent=True)
        wx_window = getattr(self, "_wx", None)
        if wx_window is not None:
            _WX_WIDGET_REGISTRY.pop(id(wx_window), None)
            try:
                wx_window.Destroy()
            except RuntimeError:
                pass
            self._wx = None

    # ---------------------------------------------------------- pad helpers

    def _border_flags(self, padx, pady) -> Tuple[int, int]:
        return pad_border_flags(padx, pady), pad_total(padx, pady)

    # ------------------------------------------------------------- options

    def _option_names(self) -> Tuple[str, ...]:
        names = set()
        for klass in type(self).__mro__:
            for name in vars(klass):
                if name.startswith("_set_") and name != "_set_generic":
                    names.add(name[5:])
        return tuple(sorted(names))

    def _option_handler(self, name: str) -> Optional[Callable]:
        handler = getattr(self, f"_set_{name}", None)
        if handler is None:
            return None
        if not callable(handler):
            return None
        return handler

    def _normalize_cnf(self, cnf: Optional[dict]) -> Dict[str, Any]:
        cnf = dict(cnf or {})
        result = {}
        for key, value in cnf.items():
            if key.startswith("-"):
                key = key[1:]
            if key == "from_":
                key = "from"
            result[key] = value
        return result

    def configure(self, cnf: Optional[Dict[str, Any]] = None, **kw) -> Any:
        merged = self._normalize_cnf(cnf)
        for key, value in kw.items():
            if key == "from_":
                key = "from"
            merged[key] = value
        if cnf is None and not kw:
            return self._config_description()
        if getattr(self, "_wx", None) is None:
            raise TclError(
                f"can't configure {type(self).__name__}: widget has been destroyed"
            )
        for name, value in merged.items():
            handler = self._option_handler(name)
            if handler is None:
                raise TclError(
                    f"unknown option {name!r} for {type(self).__name__}: "
                    f"supported options are {list(self._option_names())}"
                )
            handler(value)
        return None

    config = configure

    def cget(self, key: str) -> Any:
        key = key[1:] if key.startswith("-") else key
        values = getattr(self, "_options", None)
        if values is not None and key in values:
            return values[key]
        handler = self._option_handler(key)
        if handler is None or key not in self._option_names():
            raise TclError(f"unknown option {key!r} for {type(self).__name__}")
        getter = getattr(self, f"_get_{key}", None)
        if getter is not None:
            return getter()
        return values.get(key) if values else None

    __getitem__ = cget

    def __setitem__(self, key: str, value: Any) -> None:
        self.configure({key: value})

    def keys(self) -> Tuple[str, ...]:
        return self._option_names()

    def _config_description(self) -> Dict[str, Any]:
        result = {}
        for name in self._option_names():
            try:
                result[name] = self.cget(name)
            except TclError:
                continue
        return result

    # ------------------------------------------------- common option setters

    def _set_fg(self, color) -> None:
        self._options["fg"] = color
        wx_color = _to_wx_color(color)
        if wx_color is not None:
            self.wx_window.SetForegroundColour(wx_color)
            self.wx_window.Refresh()

    _set_foreground = _set_fg

    def _set_bg(self, color) -> None:
        self._options["bg"] = color
        wx_color = _to_wx_color(color)
        if wx_color is not None:
            self.wx_window.SetBackgroundColour(wx_color)
            self.wx_window.Refresh()

    _set_background = _set_bg

    def _set_font(self, font) -> None:
        self._options["font"] = font
        wx_font = to_wx_font(font)
        if wx_font is not None:
            self.wx_window.SetFont(wx_font)
            self.wx_window.InvalidateBestSize()
            self._relayout()

    def _set_cursor(self, cursor) -> None:
        from framework.backend.controls import apply_cursor
        self._options["cursor"] = cursor
        apply_cursor(self.wx_window, cursor)

    def _set_takefocus(self, value) -> None:
        self._options["takefocus"] = bool(value)
        flags = self.wx_window.GetWindowStyle()
        if value in (0, False, ""):
            self.wx_window.SetCanFocus(False)
        else:
            self.wx_window.SetCanFocus(True)

    def _relayout(self) -> None:
        window = self.wx_window
        parent = window.GetParent() if window else None
        container = parent
        while container is not None:
            sizer = container.GetSizer()
            if sizer is not None:
                sizer.Layout()
                break
            container = container.GetParent()

    # ------------------------------------------------------------- pack/grid

    def pack(self, **kw) -> None:
        from framework.layout.pack import pack
        pack(self, **kw)

    def pack_forget(self) -> None:
        from framework.layout.pack import pack_forget
        pack_forget(self)

    def pack_info(self) -> Dict[str, Any]:
        from framework.layout.pack import pack_info
        return pack_info(self)

    def pack_propagate(self, flag: bool = True) -> None:
        from framework.layout.pack import pack_propagate
        pack_propagate(self, flag)

    def pack_configure(self, **kw) -> None:
        self.pack(**kw)

    def grid(self, **kw) -> None:
        from framework.layout.grid import grid
        grid(self, **kw)

    def grid_forget(self) -> None:
        from framework.layout.grid import grid_forget
        grid_forget(self)

    def grid_remove(self) -> None:
        from framework.layout.grid import grid_remove
        grid_remove(self)

    def grid_info(self) -> Dict[str, Any]:
        from framework.layout.grid import grid_info
        return grid_info(self)

    def grid_configure(self, **kw) -> None:
        self.grid(**kw)

    def grid_propagate(self, flag: bool = True) -> None:
        from framework.layout.grid import grid_propagate
        grid_propagate(self, flag)

    def rowconfigure(self, index, weight: int = 0, **kw) -> None:
        from framework.layout.grid import rowconfigure
        rowconfigure(self, index, weight=weight, **kw)

    def columnconfigure(self, index, weight: int = 0, **kw) -> None:
        from framework.layout.grid import columnconfigure
        columnconfigure(self, index, weight=weight, **kw)

    grid_rowconfigure = rowconfigure
    grid_columnconfigure = columnconfigure

    def place(self, **kw) -> None:
        from framework.layout.place import place
        place(self, **kw)

    def place_forget(self) -> None:
        from framework.layout.place import place_forget
        place_forget(self)

    def place_info(self) -> Dict[str, Any]:
        from framework.layout.place import place_info
        return place_info(self)

    place_configure = place

    # ----------------------------------------------------------- after/timers

    def after(self, ms: int, func: Optional[Callable] = None, *args) -> Any:
        return _after(ms, func, *args)

    def after_idle(self, func: Optional[Callable] = None, *args) -> Any:
        from framework.backend.timers import after_idle
        return after_idle(func, *args)

    def after_cancel(self, timer_id: str) -> None:
        _after_cancel(timer_id)

    def tkraise(self) -> None:
        self.wx_window.Raise()

    def focus_set(self) -> None:
        self.wx_window.SetFocus()

    focus_force = focus_set

    def focus_get(self):
        window = wx.Window.FindFocus()
        widget = _widget_for_wx_window(window)
        return widget

    def focus(self) -> None:
        self.focus_set()

    def update(self) -> None:
        self.winfo_toplevel()._root_window_update()

    def update_idletasks(self) -> None:
        self.winfo_toplevel()._root_window_update()


def _widget_for_wx_window(window):
    from framework.tkinter.core import _WX_WIDGET_REGISTRY
    if window is None:
        return None
    target = window
    while target is not None:
        widget = _WX_WIDGET_REGISTRY.get(id(target))
        if widget is not None:
            return widget
        target = target.GetParent()
    return None


_COLOR_NAMES = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "lightgray": (211, 211, 211),
    "lightgrey": (211, 211, 211), "darkgray": (169, 169, 169),
    "darkgrey": (169, 169, 169), "orange": (255, 165, 0),
    "purple": (128, 0, 128), "brown": (165, 42, 42), "pink": (255, 192, 203),
    "navy": (0, 0, 128), "teal": (0, 128, 128), "olive": (128, 128, 0),
    "maroon": (128, 0, 0), "silver": (192, 192, 192), "lime": (0, 255, 0),
    "aqua": (0, 255, 255), "fuchsia": (255, 0, 255), "gold": (255, 215, 0),
    "indigo": (75, 0, 130), "violet": (238, 130, 238),
    "systembuttonface": (240, 240, 240), "systemwindowtext": (0, 0, 0),
}


def _to_wx_color(color):
    if color is None:
        return None
    if isinstance(color, wx.Colour):
        return color
    if isinstance(color, str):
        name = color.strip().lower().replace(" ", "")
        if name in _COLOR_NAMES:
            rgb = _COLOR_NAMES[name]
        elif name.startswith("#"):
            hex_part = name[1:]
            if len(hex_part) == 3:
                hex_part = "".join(c * 2 for c in hex_part)
            if len(hex_part) not in (6, 8) or any(
                c not in "0123456789abcdef" for c in hex_part
            ):
                raise TclError(f"unknown color {color!r}")
            rgb = tuple(int(hex_part[i:i + 2], 16) for i in range(0, 6, 2))
        else:
            raise TclError(
                f"unknown color {color!r}: use '#rrggbb' or a common color name"
            )
    elif isinstance(color, (tuple, list)) and len(color) == 3:
        rgb = tuple(int(c) for c in color)
        if any(c < 0 or c > 255 for c in rgb):
            raise TclError(f"color components out of range in {color!r}")
    else:
        raise TclError(f"unknown color {color!r}")
    return wx.Colour(*rgb)


class BaseWidget(Misc):
    """Base class for all compat widgets; owns one wx window."""

    def __init__(self, master: Optional["BaseWidget"] = None):
        self.master = master
        self._children: List["BaseWidget"] = []
        self._options: Dict[str, Any] = {}
        self._variable_bindings: Dict[str, Any] = {}
        self._bridge: Optional[WxEventBridge] = None
        self._manager = ""
        self._pack_manager = None
        self._grid_manager = None
        self._place_manager = None
        if master is not None:
            master._children.append(self)
        self._wx = None
        self._create_wx()
        if self._wx is None:
            raise TclError(f"{type(self).__name__} did not create a wx window")
        _WX_WIDGET_REGISTRY[id(self._wx)] = self

    @property
    def wx_window(self) -> wx.Window:
        return self._wx

    def _create_wx(self) -> None:
        raise NotImplementedError

    def _parent_content_window(self) -> wx.Window:
        if self.master is None:
            return None
        return getattr(self.master, "content_window", None) or self.master.wx_window

    def _register_manager(self, attr: str, manager) -> None:
        setattr(self.master, attr, manager)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{type(self).__name__} at {id(self):#x}>"


Widget = BaseWidget


class Tcl:
    """Placeholder mirroring ``tkinter.Tcl``.

    tkwx never embeds a raw Tcl interpreter, so instantiation raises a
    clear TclError instead of failing later with cryptic errors.
    """

    def __init__(self, *args, **kwargs):
        raise TclError(
            "tkwx does not provide a raw Tcl interpreter (tkinter.Tcl); "
            "use tk.Tk() for a windowing application"
        )


_WX_WIDGET_REGISTRY: Dict[int, BaseWidget] = {}


class Toplevel(Misc):
    """A secondary top-level window (wx.Frame)."""

    def __init__(self, master: Optional["BaseWidget"] = None, cnf: Optional[dict] = None, **kw):
        self.master = master
        self._children: List["BaseWidget"] = []
        self._options: Dict[str, Any] = {}
        self._protocols: Dict[str, Callable] = {}
        self._bridge: Optional[WxEventBridge] = None
        self._manager = ""
        self._pack_manager = None
        self._grid_manager = None
        self._place_manager = None
        self._variable_bindings: Dict[str, Any] = {}
        self._root_frame = WxFrame(parent=None, title="")
        self._root_frame._compat_window = self
        _WX_WIDGET_REGISTRY[id(self._root_frame)] = self
        self._wx = self._root_frame
        app = get_application()
        if app.top_window() is None:
            app.set_root(self._root_frame)
        options = dict(cnf or {})
        options.update(kw)
        self._apply_toplevel_options(options)
        if self._options.get("state") != "withdrawn":
            self._root_frame.Show()

    @property
    def wx_window(self) -> wx.Window:
        return self._root_frame

    @property
    def content_window(self) -> wx.Window:
        return self._root_frame.panel

    def _apply_toplevel_options(self, options: Dict[str, Any]) -> None:
        for name, value in options.items():
            handler = self._option_handler(name)
            if handler is None:
                raise TclError(
                    f"unknown option {name!r} for Toplevel: supported options are "
                    f"{list(self._option_names())}"
                )
            handler(value)

    def _set_title(self, value) -> None:
        self._options["title"] = str(value)
        self._root_frame.SetTitle(str(value))

    def _set_state(self, value) -> None:
        value = str(value).lower()
        self._options["state"] = value
        self.state(value)

    def _set_menu(self, menu) -> None:
        from framework.tkinter.widgets import Menu
        if menu is None:
            self._root_frame.SetMenuBar(None)
            self._options["menu"] = None
            return
        if not isinstance(menu, Menu):
            raise TclError("menu must be a tk.Menu instance")
        if not menu._is_menubar:
            raise TclError("a menubar menu must be created with the window as its master")
        self._root_frame.SetMenuBar(menu._menubar)
        self._options["menu"] = menu

    def title(self, text: Optional[str] = None) -> str:
        if text is not None:
            self._set_title(text)
        return self._root_frame.GetTitle()

    def geometry(self, spec: Optional[str] = None) -> str:
        if spec is not None:
            try:
                self._root_frame.apply_geometry(spec)
            except GeometryError as exc:
                raise TclError(str(exc)) from None
        self._root_frame.Layout()
        return self._root_frame.current_geometry()

    def minsize(self, width: Optional[int] = None, height: Optional[int] = None):
        if width is not None and height is not None:
            self._root_frame.set_minsize(int(width), int(height))
            return
        size = self._root_frame.GetMinSize()
        if size == wx.DefaultSize:
            return ()
        return (size.x, size.y)

    def maxsize(self, width: Optional[int] = None, height: Optional[int] = None):
        if width is not None and height is not None:
            self._root_frame.set_maxsize(int(width), int(height))
            return
        size = self._root_frame.GetMaxSize()
        if size == wx.DefaultSize:
            return ()
        return (size.x, size.y)

    def resizable(self, width: Optional[bool] = None, height: Optional[bool] = None):
        if width is not None and height is not None:
            self._root_frame.set_resizable(bool(width), bool(height))
            return
        return (self._root_frame._resizable_horiz, self._root_frame._resizable_vert)

    def attributes(self, attribute: str, value=None):
        if attribute in ("-alpha", "alpha"):
            if value is not None:
                self._root_frame.SetTransparent(int((1.0 - float(value)) * 255))
                return None
            alpha = self._root_frame.GetTransparent()
            return 1.0 if alpha == 255 else 1.0 - alpha / 255.0
        if attribute in ("-topmost", "topmost"):
            if value is not None:
                self._root_frame.SetWindowStyleFlag(
                    self._root_frame.GetWindowStyleFlag()
                    | (wx.STAY_ON_TOP if value else 0)
                )
                return None
            return bool(self._root_frame.GetWindowStyleFlag() & wx.STAY_ON_TOP)
        if attribute in ("-fullscreen", "fullscreen"):
            if value is not None:
                self._root_frame.ShowFullScreen(bool(value))
                return None
            return self._root_frame.IsFullScreen()
        if attribute in ("-toolwindow", "toolwindow"):
            _warn("attribute '-toolwindow' is not supported on this platform")
            return None
        raise TclError(f"unsupported window attribute {attribute!r}")

    def state(self, newstate: Optional[str] = None) -> str:
        if newstate is not None:
            if newstate == "withdrawn":
                self.withdraw()
            elif newstate == "normal":
                self.deiconify()
            elif newstate == "iconic":
                self.iconify()
            elif newstate == "zoomed":
                self._root_frame.Maximize(True)
            else:
                raise TclError(f"bad state {newstate!r}")
        if not self._root_frame.IsShown():
            return "withdrawn"
        if self._root_frame.IsIconized():
            return "iconic"
        if self._root_frame.IsMaximized():
            return "zoomed"
        return "normal"

    def withdraw(self) -> None:
        self._root_frame.Hide()

    def deiconify(self) -> None:
        self._root_frame.Show()
        self._root_frame.Iconize(False)
        self._root_frame.Raise()

    def iconify(self) -> None:
        self._root_frame.Iconize(True)

    def lift(self, above=None) -> None:
        self._root_frame.Raise()

    def lower(self, below=None) -> None:
        self._root_frame.Lower()

    def protocol(self, name: Optional[str] = None, func=_UNSET):
        if name is None:
            return list(self._protocols)
        if func is _UNSET:
            return self._protocols.get(name)
        if func is None:
            self._protocols.pop(name, None)
            return None
        if name != "WM_DELETE_WINDOW":
            _warn(f"protocol {name!r} is not supported; only WM_DELETE_WINDOW is handled")
        self._protocols[name] = func
        return None

    def iconbitmap(self, path: Optional[str] = None, default=None) -> None:
        if path is None:
            return
        icon = wx.Icon(path, wx.BITMAP_TYPE_ICO)
        if not icon.IsOk():
            icon.LoadFile(path)
        if icon.IsOk():
            self._root_frame.SetIcon(icon)
        else:
            _warn(f"could not load icon from {path!r}")

    def iconphoto(self, *images) -> None:
        if not images:
            return
        image = images[0]
        bitmap = getattr(image, "_bitmap", None)
        if bitmap is not None and bitmap.IsOk():
            icon = wx.Icon(bitmap)
            self._root_frame.SetIcon(icon)

    def transient(self, master=None) -> None:
        pass

    def grab_set(self) -> None:
        self._root_frame.CaptureMouse()

    def grab_release(self) -> None:
        try:
            self._root_frame.ReleaseMouse()
        except Exception:
            pass

    def focus_force(self) -> None:
        self._root_frame.Raise()
        self._root_frame.SetFocus()

    def _root_window_update(self) -> None:
        get_application().update()

    def destroy(self) -> None:
        for child in list(self._children):
            child._mark_destroyed()
        self._children = []
        self._root_frame.Destroy()

    wm_title = title
    wm_geometry = geometry
    wm_protocol = protocol
    wm_state = state
    wm_withdraw = withdraw
    wm_iconbitmap = iconbitmap
    wm_iconphoto = iconphoto
    wm_deiconify = deiconify
    wm_iconify = iconify
    wm_maxsize = maxsize
    wm_minsize = minsize
    wm_resizable = resizable
    wm_attributes = attributes


class Tk(Toplevel):
    """The root application window."""

    def __init__(self, screenName: str = "", baseName: str = "", className: str = "Tk",
                 useTk: bool = True, cnf: Optional[dict] = None, **kw):
        self.master = None
        self._children: List["BaseWidget"] = []
        self._options: Dict[str, Any] = {}
        self._protocols: Dict[str, Callable] = {}
        self._bridge: Optional[WxEventBridge] = None
        self._manager = ""
        self._pack_manager = None
        self._grid_manager = None
        self._place_manager = None
        self._variable_bindings: Dict[str, Any] = {}
        if useTk is False:
            raise TclError("Tk(useTk=False) is not supported by this framework")
        app = get_application()
        self._root_frame = WxFrame(parent=None, title=className)
        self._root_frame._compat_window = self
        _WX_WIDGET_REGISTRY[id(self._root_frame)] = self
        self._wx = self._root_frame
        app.set_root(self._root_frame)
        global _default_root
        if _default_root is None:
            _default_root = self
        self._option_db: Dict[str, str] = {}
        self._strict_motif = False
        options = dict(cnf or {})
        options.update(kw)
        self._apply_toplevel_options(options)
        if self._options.get("state") != "withdrawn":
            self._root_frame.Show()

    def mainloop(self, n: int = 0) -> None:
        get_application().run_mainloop(n)

    def quit(self) -> None:
        get_application().quit()

    def bell(self, displayof=None) -> None:
        try:
            wx.Bell()
        except Exception:
            pass

    def clipboard_clear(self) -> None:
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.Clear()
            finally:
                wx.TheClipboard.Close()

    def clipboard_append(self, string: str) -> None:
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(str(string)))
            finally:
                wx.TheClipboard.Close()

    def clipboard_get(self) -> str:
        if not wx.TheClipboard.Open():
            return ""
        try:
            data = wx.TextDataObject()
            if wx.TheClipboard.GetData(data):
                return data.GetText()
            return ""
        finally:
            wx.TheClipboard.Close()

    def option_add(self, pattern: str, value, priority=None) -> None:
        self._option_db[str(pattern)] = str(value)

    def option_get(self, name: str, klass: str) -> str:
        for pattern, value in self._option_db.items():
            tail = pattern.split(".")[-1].strip("*!")
            if tail.lower() in (str(name).lower(), str(klass).lower()):
                return value
        return ""

    def option_clear(self) -> None:
        self._option_db.clear()

    def report_callback_exception(self, exc, val, tb) -> None:
        import sys
        import traceback
        sys.stderr.write("Exception in Tk callback:\n")
        traceback.print_exception(exc, val, tb)

    def tk_strictMotif(self, value=None):
        if value is None:
            return self._strict_motif
        self._strict_motif = bool(value)
        return None

    def focus_set(self) -> None:
        self._root_frame.SetFocus()

    focus_force = focus_set
    focus_get = lambda self: self._root_frame.FindFocus()

    def destroy(self) -> None:
        global _default_root
        if _default_root is self:
            _default_root = None
        super().destroy()
        get_application().destroy()

    def _root_window_update(self) -> None:
        get_application().update()


_default_root: Optional[Tk] = None


def _get_default_root() -> Tk:
    if _default_root is not None:
        return _default_root
    if peek_application() is not None and get_application().top_window() is not None:
        frame = get_application().top_window()
        widget = _WX_WIDGET_REGISTRY.get(id(frame))
        if widget is not None:
            return widget
    raise TclError("no default root window: create a Tk() instance first")


def mainloop(n: int = 0) -> None:
    """Module-level mainloop using the default root, as in Tkinter."""
    _get_default_root().mainloop(n)


def _deepest_child_at(window, point) -> "wx.Window":
    """Deepest wx window under a screen point within a top-level's tree."""
    result = window
    stack = list(window.GetChildren())
    while stack:
        child = stack.pop()
        if child.GetScreenRect().Contains(point):
            result = child
            stack.extend(child.GetChildren())
    return result
