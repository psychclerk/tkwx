"""tkwx framework: a Tkinter-compatible API implemented on wxPython.

Applications are written with the familiar ``tkinter`` interface while all
windows, controls, layout, events and rendering are handled by wxPython.
No Tk/Tcl runtime is used or required.

Import strategies
-----------------

1. Explicit (always works)::

       import framework as tk
       from framework.ttk import Combobox
       from framework import messagebox

2. Shadow imports (familiar imports resolve to this framework)::

       import framework
       framework.activate()          # must run before importing tkinter

       import tkinter as tk          # this is framework.tkinter, not stdlib
       from tkinter import ttk       # framework.ttk
       from tkinter import messagebox

``activate()`` prepends the framework package directory to ``sys.path`` so
the bundled ``tkinter`` and ``ttk`` compatibility packages shadow the
standard-library modules of the same name for this process only. The
standard library itself is never modified or monkey-patched.
"""

import os
import sys

__version__ = "0.1.0"

_ACTIVATED = False


def activate() -> None:
    """Make ``import tkinter`` / ``import ttk`` resolve to this framework.

    Call once, before importing tkinter or ttk in the application. Safe to
    call more than once.
    """
    global _ACTIVATED
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    if pkg_dir in sys.path:
        sys.path.remove(pkg_dir)
    sys.path.insert(0, pkg_dir)
    sys.modules.pop("tkinter", None)
    sys.modules.pop("ttk", None)
    _ACTIVATED = True


def activated() -> bool:
    return _ACTIVATED


from framework.tkinter.core import TclError, Tk, Toplevel, Tcl, Widget  # noqa: E402
from framework.tkinter import widgets as _widgets  # noqa: E402,F401
from framework.tkinter import (  # noqa: E402,F401
    BooleanVar,
    DoubleVar,
    IntVar,
    StringVar,
    Variable,
)
from framework.tkinter import messagebox, filedialog, colorchooser  # noqa: E402,F401
from framework.tkinter.widgets import (  # noqa: E402,F401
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
    Text,
    Treeview,
)
from framework.tkinter.events import Event  # noqa: E402,F401
from framework.tkinter.images import PhotoImage  # noqa: E402,F401
