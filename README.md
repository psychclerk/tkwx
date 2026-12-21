# tkwx

A **Tkinter-compatible GUI framework implemented on wxPython**. You write
applications with the familiar `tkinter` API; every window, control, layout,
event and dialog is handled natively by wxPython underneath. No Tk/Tcl
runtime is used or required.

```python
import framework
framework.activate()          # makes `import tkinter` resolve to this framework

import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title("My Application")
root.geometry("900x600")

label = tk.Label(root, text="Hello World")
label.pack(padx=10, pady=10)

button = tk.Button(root, text="Click Me")
button.pack()

root.mainloop()
```

## Architecture

```
Developer Application
        |
Tkinter-Compatible API      framework/tkinter, framework/ttk
        |
Widget Compatibility Layer  framework/tkinter/widgets.py
        |
Layout Manager              framework/layout (pack, grid, place)
        |
Event Dispatcher            framework/backend/events.py
        |
wxPython Backend            framework/backend
        |
Native Desktop Application
```

| Package | Purpose |
| --- | --- |
| `framework.tkinter` | `Tk`, `Toplevel`, all widgets, variables, events, images, fonts, dialogs |
| `framework.ttk` | `ttk` compatibility widgets and a minimal `Style` |
| `framework.layout` | `pack()`, `grid()` and `place()` managers built on wx.Sizers |
| `framework.backend` | wx.App lifecycle, wx.Frame windows, DPI, event bridge, timers, rendering |
| `framework.helpers` | `WebView`, `MarkdownView`, `Spreadsheet` extras |

## Installation

```bash
pip install wxPython>=4.2          # or: pip install tkwx[all]
pip install -e .                   # from a checkout of this repository
```

Optional extras:

```bash
pip install -e .[markdown]         # Markdown -> HTML via python-markdown
pip install -e .[excel]            # Excel import/export via openpyxl
pip install -e .[test]             # pytest for the test suite
```

## Import strategies

1. **Explicit** (always works, no path tricks):

   ```python
   import framework as tk
   from framework.ttk import Combobox
   from framework import messagebox
   ```

2. **Shadow imports** (familiar imports resolve to the framework):

   ```python
   import framework
   framework.activate()        # before importing tkinter/ttk

   import tkinter as tk        # framework.tkinter, not the stdlib
   from tkinter import ttk     # framework.ttk
   from tkinter import messagebox, filedialog, colorchooser
   from helpers.webview import WebView
   from helpers.markdown import MarkdownView
   from helpers.spreadsheet import Spreadsheet
   ```

`activate()` prepends the framework package directory to `sys.path` for the
current process so the bundled `tkinter`/`ttk` packages shadow the standard
library modules of the same name. The standard library is never modified or
monkey-patched, and no Tcl/Tk code runs.

## What is implemented

- **Windows**: `Tk`, `Toplevel`; `title`, `geometry` (including `WxH±X±Y`
  placement), `minsize`/`maxsize`, `resizable`, `attributes(-alpha/-topmost/
  -fullscreen)`, `state`, `withdraw`/`deiconify`/`iconify`, `iconbitmap`/
  `iconphoto`, `protocol("WM_DELETE_WINDOW", ...)`, `update`,
  `update_idletasks`, `after`, `after_cancel`, `quit`, `mainloop`,
  `winfo_*` queries.
- **Widgets**: Label, Message, Button, Entry, Text, Checkbutton,
  Radiobutton, Listbox, Combobox, Spinbox, Scale, Progressbar, Separator,
  LabelFrame, Canvas (rectangle/oval/line/polygon/arc/text/polygon with
  wx.GraphicsContext), Scrollbar, PanedWindow (two panes), Notebook,
  Treeview (tree and columns modes), ListView (report wx.ListCtrl), Menu
  (menubar, cascades, commands, check/radio items), Menubutton,
  OptionMenu, Frame — plus tkwx extensions: DatePicker (ISO dates,
  ``textvariable``, ``<<DateChanged>>``) and TimePicker ("HH:MM[:SS]",
  ``textvariable``, ``<<TimeChanged>>``).
- **ttk**: Frame, Label, Button, Entry, Combobox, Treeview, Notebook,
  Progressbar, Scrollbar, Checkbutton, Radiobutton, Separator, LabelFrame,
  Panedwindow, Scale, Menubutton, OptionMenu, Spinbox, Sizegrip — sharing
  the native wx implementations.
- **Compatibility modules**: `tkinter.font` (Font, families, nametofont),
  `tkinter.scrolledtext` (ScrolledText), `tkinter.simpledialog`
  (askstring/askinteger/askfloat), `tkinter.fontchooser` (askfont returns a
  Tk font string), `tkinter.commondialog`/`tkinter.dialog`, and
  `tkinter.dnd` (dnd_accept/enter/motion/leave/commit protocol).
- **Text extras**: `search` (incl. -regexp/-nocase/-stopindex), text tags
  (`tag_add/config/cget/bind/delete`, styled via wx.TextAttr),
  `edit_undo`/`edit_redo`, `compare`, `count`, `yview_moveto/scroll`.
- **Treeview extras**: `identify`/`identify_region`/`identify_column`,
  `set(item, column)`, `move` (subtree-preserving), `next`/`prev`/`children`,
  `open_`/`close`, `tag_configure` (item colours), `bbox`.
- **Canvas extras**: `create_image`/`create_bitmap`, `tag_raise`/`tag_lower`,
  `find_closest`/`find_overlapping`/`find_above`/`find_below`, `xview`/
  `yview` scrolling, `scan_mark`/`scan_dragto`, `scale`.
- **Window extras**: `bell`, clipboard (`clipboard_append`/`clear`/`get`),
  `option_add`/`option_get`, `report_callback_exception`, `tk_strictMotif`,
  `winfo_containing`/`winfo_pointerxy`, focus management.
- **Layout**: `pack()` (side, fill, expand, padx, pady, ipadx, ipady,
  anchor, before, after, in_), `grid()` (row, column, rowspan, columnspan,
  padx, pady, ipadx, ipady, sticky, row/columnconfigure, grid_remove,
  grid_forget, grid_info, grid_propagate), and a proportional `place()`
  subset (relx/rely/relwidth/relheight). All layouts are wx.Sizer based —
  there is no absolute positioning, and nested frames resize responsively.
- **Variables**: `StringVar`, `IntVar`, `DoubleVar`, `BooleanVar` with
  `get`/`set`/`trace_add`/`trace_remove` and automatic two-way propagation
  to and from widgets.
- **Events**: `bind`, `unbind`, `bind_all`, `event_generate` for
  `Button-1..3` (press/release/double), `Motion`, `Enter`/`Leave`,
  `FocusIn`/`FocusOut`, `Configure`, `Destroy`, `Map`/`Unmap`,
  `MouseWheel`, key press/release with keysyms (`<Return>`, `<Key-a>`,
  `<Shift-KeyPress-Return>`, ...) and virtual events (`<<ComboboxSelected>>`,
  `<<NotebookTabChanged>>`, `<<TreeviewSelect>>`, `<<ListboxSelect>>`,
  `<<DateChanged>>`, `<<TimeChanged>>`,
  `<<Modified>>`, ...). A `command=` callback convention is preserved.
  Returning `"break"` from a handler stops later handlers.
- **Dialogs**: `messagebox` (showinfo, showwarning, showerror, askyesno,
  askokcancel, askyesnocancel, askretrycancel, askquestion), `filedialog`
  (askopenfilename, askopenfilenames, asksaveasfilename, askdirectory) and
  `colorchooser.askcolor`, on wx.MessageDialog/wx.FileDialog/wx.ColourDialog.
- **Images**: `PhotoImage` from files or base64 data (PNG, JPEG, BMP, GIF,
  ICO) via wx.Image/wx.Bitmap, with `subsample`, `zoom`, `copy` and
  DPI-aware scaling done from the source image to avoid blur.
- **Fonts**: tuple specs `("Arial", 12, "bold")`, strings `"Arial 12 bold"`
  and the `framework.tkinter.fonts.Font` class, mapped to wx.Font.
- **Timers**: `after`/`after_cancel`/`after_idle` work with or without a
  running mainloop; callbacks scheduled from background threads are
  marshalled to the GUI thread (`framework.backend.timers.
  run_in_main_thread` is the explicit helper).

## DPI awareness (Windows Per-Monitor V2)

Before any window is created the backend requests Per-Monitor V2 awareness
(`SetProcessDpiAwarenessContext`, falling back to `SetProcessDpiAwareness(2)`
and `SetProcessDPIAware`) via `framework/backend/dpi.py`. wxPython's DIP
facilities (`FromDIP`, `ToDIP`, `GetDPIScaleFactor`) drive all sizes: pads,
fonts, images and minimum sizes are converted per window, never multiplied by
a global factor. `wxEVT_DPI_CHANGED` is handled on every window: minimum and
maximum sizes are re-scaled, layouts recalculated and global listeners
notified, so moving a window between monitors with different scaling keeps
the UI crisp and correctly sized.

Test at 100%–200% scaling (Windows display settings) with
`python framework/examples/dpi_demo.py`, which shows the live scale factor.

## Helpers

- **WebView** (`framework/helpers/webview.py`): `wx.html2.WebView` with
  `load_url`, `load_html`/`set_page`, `back`, `forward`, `reload`, `stop`,
  `get_url`, `get_title`, `can_go_back`, `can_go_forward`, `execute_script`,
  `bind`. Events: `<<Navigating>>`, `<<Navigated>>`, `<<Loaded>>`,
  `<<TitleChanged>>`, `<<Error>>` (the event's `data` attribute carries the
  URL/title/message). The native backend (WebKit/Edge WebView2/Trident) is
  used directly — never substituted.
- **MarkdownView** (`framework/helpers/markdown.py`): Markdown → HTML
  (python-markdown with tables/fenced-code/codehilite when installed, else a
  built-in fallback converter) rendered in a WebView, with readable default
  CSS, `set_custom_css`, local image and relative link support via the file
  base URL. Methods: `load_markdown`, `set_markdown`, `load_file`,
  `get_markdown`, `clear`, `refresh`.
- **Spreadsheet** (`framework/helpers/spreadsheet.py`): `wx.grid.Grid` with
  `set_cell`/`get_cell`/`get_data`/`set_data`, row/column insert/delete,
  `clear`, CSV import/export (csv module), Excel import/export (openpyxl),
  column widths, row heights, labels, read-only cells, sorting, clipboard
  copy/paste. The underlying `SheetModel` is wx-free and covered by headless
  tests.

## Examples

```bash
python -m framework.examples.basic
python -m framework.examples.forms
python -m framework.examples.tables
python -m framework.examples.markdown_viewer
python -m framework.examples.browser
python -m framework.examples.spreadsheet
python -m framework.examples.dpi_demo
```

## Tests

```bash
pytest -m "not gui"     # headless: parsing, variables, sheet model
xvfb-run -a pytest      # full suite incl. widget/layout/event tests
```

GUI tests are marked `gui` and skip automatically without a display.
Interactive dialog tests are marked `interactive` and skipped by default.

## Documented limitations

- `pack` interleaving of sides follows submission order (a `bottom` item
  packed after a `top` item appears below it) rather than Tk's full cavity
  algorithm; typical UIs pack groups of the same side and get the expected
  result.
- `place()` supports the proportional subset (`relx`, `rely`, `relwidth`,
  `relheight`, `anchor`); pixel offsets are converted once to proportions
  with a `CompatibilityWarning`.
- `PanedWindow` supports two panes (wx.SplitterWindow); nest panedwindows
  for more.
- `ttk.Style.configure/map` raise `TclError`: widgets carry their native wx
  theme, so styling calls that request non-native visuals are rejected
  rather than silently ignored.
- Treeview heading text cannot change after items are inserted (backend
  limitation of `wx.dataview.TreeListCtrl`); set headings before inserting.
- Menu tearoff lines and `trace` mode `'u'` are rejected with clear errors.
- Unsupported widget options raise `TclError` naming the supported options;
  approximated features (cursor names, internal padding) warn via
  `CompatibilityWarning`.
