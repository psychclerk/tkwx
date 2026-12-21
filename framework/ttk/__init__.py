"""ttk compatibility package (backed by wxPython).

Shadows the standard-library ttk when ``framework.activate()`` has been
called. ttk widgets share the wx implementations used by the tkinter
compatibility layer; a minimal Style/Theme registry is provided for
familiarity.
"""

from framework.tkinter.core import TclError  # noqa: F401

from framework.tkinter.widgets import (
    Button as Button,
    Checkbutton as Checkbutton,
    Combobox as Combobox,
    Entry as Entry,
    Frame as Frame,
    Label as Label,
    LabelFrame as LabelFrame,
    Notebook as Notebook,
    Panedwindow as Panedwindow,
    Progressbar as Progressbar,
    Radiobutton as Radiobutton,
    Scale as Scale,
    Scrollbar as Scrollbar,
    Separator as Separator,
    Treeview as Treeview,
)
from framework.tkinter.widgets import (
    Menubutton as Menubutton,
    OptionMenu as OptionMenu,
    Sizegrip as Sizegrip,
    Spinbox as Spinbox,
)
from framework.tkinter.variables import (
    BooleanVar, DoubleVar, IntVar, StringVar, Variable,  # noqa: F401
)

PanedWindow = Panedwindow


class Style:
    """Minimal ttk.Style stand-in.

    Native wx controls carry their own theme; style() calls that request
    non-native visuals are rejected so applications do not rely on them.
    """

    def __init__(self, master=None):
        self._master = master
        self._layouts = {}
        self._maps = {}

    def configure(self, style: str, **kw) -> None:
        raise TclError(
            "ttk.Style.configure is not supported: widgets use native wx themes"
        )

    def map(self, style: str, **kw) -> None:
        raise TclError(
            "ttk.Style.map is not supported: widgets use native wx themes"
        )

    def theme_use(self, theme: str = None) -> str:
        if theme is not None:
            raise TclError(f"ttk theme {theme!r} is not available: native themes only")
        import wx
        return "wx-native"

    def theme_names(self):
        return ("wx-native",)

    def lookup(self, style: str, option: str, default=None):
        return default


__all__ = [
    "Button", "Checkbutton", "Combobox", "Entry", "Frame", "Label",
    "LabelFrame", "Menubutton", "Notebook", "OptionMenu", "Panedwindow",
    "Progressbar", "Radiobutton", "Scale", "Scrollbar", "Separator",
    "Sizegrip", "Spinbox", "Treeview", "Style", "TclError",
    "StringVar", "IntVar", "DoubleVar", "BooleanVar",
]
