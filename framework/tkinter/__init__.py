"""tkinter compatibility package (backed by wxPython).

This module shadows the standard-library tkinter when
``framework.activate()`` has been called. It exposes the familiar names:

>>> import tkinter as tk
>>> from tkinter import ttk, messagebox, filedialog, colorchooser
"""

from framework.common import TclError, CompatibilityWarning  # noqa: F401

from framework.tkinter.constants import *  # noqa: F401,F403
from framework.tkinter.constants import (  # noqa: F401
    ACTIVE, BOTTOM, BOTH, CENTER, DISABLED, END, FALSE, FLAT, HORIZONTAL,
    LEFT, NO, NONE, NORMAL, OFF, ON, RIGHT, SINGLE, SOLID, TOP, TRUE,
    VERTICAL, YES,
)
from framework.tkinter.core import (
    Tcl,
    Widget,
    BaseWidget,
    Misc,
    Tk,
    Toplevel,
    mainloop,
    _get_default_root,
)
from framework.tkinter.widgets import (
    Button,
    Canvas,
    Checkbutton,
    Combobox,
    Entry,
    Frame,
    Label,
    LabelFrame,
    DatePicker,
    TimePicker,
    Listbox,
    ListView,
    Menu,
    Menubutton,
    Message,
    Notebook,
    OptionMenu,
    PanedWindow,
    Progressbar,
    Radiobutton,
    Scale,
    Scrollbar,
    Separator,
    Spinbox,
    StatusBar,
    Text,
    Treeview,
)
from framework.tkinter.variables import (
    BooleanVar,
    DoubleVar,
    IntVar,
    StringVar,
    Variable,
)
from framework.tkinter.events import Event  # noqa: F401
from framework.tkinter.fonts import Font, families, nametofont  # noqa: F401
from framework.tkinter.images import BitmapImage, PhotoImage  # noqa: F401

image_types = ("photo", "bitmap")
OK = "ok"
CANCEL = "cancel"

from framework.tkinter.dialogs import (  # noqa: E402,F401
    colorchooser,
    filedialog,
    messagebox,
)

from framework import ttk  # noqa: E402  (exposed so `from tkinter import ttk` works)

__all__ = [
    "TclError", "Tk", "Toplevel", "mainloop", "Frame", "Label", "Button",
    "Entry", "Text", "Checkbutton", "Radiobutton", "Listbox", "Combobox",
    "Spinbox", "Scale", "Progressbar", "Separator", "LabelFrame", "Canvas",
    "StatusBar",
    "DatePicker", "TimePicker", "Font", "nametofont", "families",
    "Scrollbar", "PanedWindow", "Notebook", "Treeview", "ListView",
    "Message", "Menu", "Menubutton", "OptionMenu", "PhotoImage",
    "StringVar", "IntVar", "DoubleVar", "BooleanVar", "Event", "messagebox",
    "filedialog", "colorchooser", "Misc", "BaseWidget",
]


from framework.tkinter import fonts  # noqa: E402  (tkinter.font lives here)
font = fonts
