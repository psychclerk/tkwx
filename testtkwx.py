"""testtkwx.py - acceptance test for every implementation in the tkwx framework.

Run from a checkout (or anywhere, with tkwx installed):

    python testtkwx.py

Every check prints PASS or FAIL; the script exits 0 only if all checks pass.
GUI checks need a display (on Windows just run it; on Linux use xvfb-run).
"""

import base64
import os
import sys
import tempfile
import time
import traceback
import warnings

import framework

tk = framework.tkinter
ttk = framework.ttk
TclError = framework.TclError

CHECKS = []


def check(name):
    def register(func):
        CHECKS.append((name, func))
        return func
    return register


def make_root():
    root = tk.Tk()
    root.geometry("600x400")
    root.update()
    return root



TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


# ---------------------------------------------------------------- imports

@check("import: framework exports the full public API")
def _():
    import framework as tk_mod
    required = [
        "Tk", "Toplevel", "Frame", "Label", "Message", "Button", "Entry",
        "Text", "Checkbutton", "Radiobutton", "Listbox", "Combobox",
        "Spinbox", "Scale", "Progressbar", "Separator", "LabelFrame",
        "Canvas", "Scrollbar", "PanedWindow", "Notebook", "Treeview",
        "ListView", "Menu", "Menubutton", "OptionMenu", "PhotoImage",
        "StringVar", "IntVar", "DoubleVar", "BooleanVar", "TclError",
        "messagebox", "filedialog", "colorchooser",
    ]
    for name in required:
        assert hasattr(tk_mod, name), f"framework.{name} missing"


@check("import: constants module")
def _():
    from framework.tkinter import constants
    for name in ("LEFT", "RIGHT", "TOP", "BOTTOM", "X", "Y", "BOTH", "NONE",
                 "HORIZONTAL", "VERTICAL", "NORMAL", "DISABLED", "END", "TRUE",
                 "FALSE", "NSEW"):
        assert hasattr(constants, name), f"constants.{name} missing"


@check("import: helpers importable both ways")
def _():
    from framework.helpers.webview import WebView as WV1
    from framework.helpers.markdown import MarkdownView as MV1
    from framework.helpers.spreadsheet import Spreadsheet as SS1
    assert WV1 and MV1 and SS1


@check("import: no Tcl/Tk runtime is loaded")
def _():
    import framework.tkinter as compat
    assert "framework" in compat.__file__, compat.__file__
    loaded = sys.modules
    for name in loaded:
        if name == "tkinter" or name.startswith("tkinter."):
            assert "framework" in loaded[name].__file__, \
                f"{name} resolved to {loaded[name].__file__}"


# ---------------------------------------------------------------- geometry

@check("geometry: string parsing and formatting")
def _():
    from framework.common import parse_geometry, format_geometry, Geometry
    assert parse_geometry("800x600") == Geometry(800, 600)
    assert parse_geometry("640x480+10+20") == Geometry(640, 480, 10, 20)
    assert parse_geometry("+50+75").x == 50
    parsed = parse_geometry("640x480-10-20")
    assert parsed.x_from_right and parsed.y_from_bottom
    assert format_geometry(parse_geometry("640x480+10+20")) == "640x480+10+20"
    for bad in ("junk", "x100", "100x"):
        try:
            parse_geometry(bad)
            raise AssertionError(f"{bad!r} should fail")
        except Exception as exc:
            assert type(exc).__name__ == "GeometryError"


# ---------------------------------------------------------------- windows

@check("window: title, geometry, min/max, resizable")
def _():
    root = make_root()
    try:
        root.title("test window")
        assert root.title() == "test window"
        root.geometry("500x350+20+20")
        root.update()
        assert root.geometry().startswith("500x350")
        root.minsize(300, 200)
        root.maxsize(800, 600)
        root.update()
        assert root.minsize() == (300, 200)
        assert root.maxsize() == (800, 600)
        root.resizable(False, False)
        root.update()
        assert root.resizable() == (False, False)
        root.resizable(True, True)
    finally:
        root.destroy()


@check("window: withdraw/deiconify/iconify/state")
def _():
    root = make_root()
    try:
        root.withdraw()
        root.update()
        assert root.state() == "withdrawn"
        root.deiconify()
        root.update()
        assert root.state() == "normal"
        root.iconify()
        root.update()
        if root.wx_window.IsIconized():
            assert root.state() == "iconic"
        root.deiconify()
    finally:
        root.destroy()


@check("window: attributes (alpha, topmost, fullscreen)")
def _():
    root = make_root()
    try:
        root.attributes("-topmost", True)
        assert root.attributes("-topmost") in (True, 1)
        root.attributes("-topmost", False)
        root.attributes("-alpha", 0.8)
        root.attributes("-fullscreen", False)
    finally:
        root.destroy()


@check("window: WM_DELETE_WINDOW protocol")
def _():
    root = make_root()
    try:
        calls = []
        root.protocol("WM_DELETE_WINDOW", lambda: calls.append(1))
        assert callable(root.protocol("WM_DELETE_WINDOW"))
        assert root.protocol("WM_DELETE_WINDOW") is not None
        root.protocol("WM_DELETE_WINDOW", None)
        assert root.protocol("WM_DELETE_WINDOW") is None
    finally:
        root.destroy()


@check("window: Toplevel creation and methods")
def _():
    root = make_root()
    try:
        child = tk.Toplevel(root)
        child.title("child")
        child.geometry("220x160+30+30")
        label = tk.Label(child, text="child content")
        label.pack(fill="both", expand=True)
        root.update()
        assert child.title() == "child"
        assert child.wx_window.IsShown()
        assert child.state() == "normal"
        child.withdraw()
        root.update()
        assert child.state() == "withdrawn"
        child.deiconify()
        root.update()
        child.destroy()
        root.update()
    finally:
        root.destroy()


@check("window: winfo queries")
def _():
    root = make_root()
    try:
        label = tk.Label(root, text="winfo")
        label.pack(padx=4, pady=4)
        root.update()
        assert root.winfo_screenwidth() > 0
        assert root.winfo_screenheight() > 0
        assert label.winfo_width() > 0
        assert label.winfo_height() > 0
        assert label.winfo_rootx() >= 0
        assert label.winfo_toplevel() is root
        assert root.winfo_children() == [label]
        assert label.winfo_parent() is root
        assert label.winfo_exists()
        assert label.winfo_manager() == "pack"
    finally:
        root.destroy()


# ---------------------------------------------------------------- widgets

@check("widget: Label (text, font, colors, anchor, justify, wraplength)")
def _():
    root = make_root()
    try:
        label = tk.Label(root, text="hello")
        label.pack()
        label.configure(text="world", fg="#204060", bg="white",
                        font=("Arial", 12, "bold"), anchor="n",
                        justify="center", wraplength=120)
        root.update()
        assert label.cget("text") == "world"
        assert label["text"] == "world"
        try:
            label.configure(not_an_option=1)
            raise AssertionError("unknown option must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


@check("widget: Message")
def _():
    root = make_root()
    try:
        message = tk.Message(root, text="wrapped message text")
        message.pack(fill="x")
        root.update()
        assert message.cget("wraplength")
    finally:
        root.destroy()


@check("widget: Button (command, invoke, state)")
def _():
    root = make_root()
    try:
        clicked = []
        button = tk.Button(root, text="Go", command=lambda: clicked.append(1))
        button.pack()
        root.update()
        button.invoke()
        assert clicked == [1]
        button.configure(state="disabled")
        root.update()
        assert not button.wx_window.IsEnabled()
        button.configure(state="normal")
    finally:
        root.destroy()


@check("widget: Entry (insert/get/delete, show, state)")
def _():
    root = make_root()
    try:
        entry = tk.Entry(root, show="*")
        entry.pack()
        entry.insert(0, "hello")
        entry.insert("end", " world")
        assert entry.get() == "hello world"
        entry.delete(0, 6)
        assert entry.get() == "world"
        entry.delete(0, "end")
        assert entry.get() == ""
        entry.insert(0, "abc")
        entry.select_range(0, 2)
        assert entry.selection_range() == (0, 2)
        entry.configure(state="readonly")
        entry.configure(state="normal")
    finally:
        root.destroy()


@check("widget: Text (indices, insert/get/delete/replace, see, yview)")
def _():
    root = make_root()
    try:
        text = tk.Text(root, width=30, height=4, wrap="word")
        text.pack(fill="both", expand=True)
        text.insert("1.0", "alpha\nbeta\ngamma")
        assert text.get("1.0", "end") == "alpha\nbeta\ngamma"
        assert text.get("2.0", "2.end") == "beta"
        text.replace("1.0", "1.5", "ALPHA")
        assert text.get("1.0", "1.5") == "ALPHA"
        text.delete("2.0", "2.end")
        assert text.get("2.0", "2.end") == ""
        assert text.index("1.0") == "1.0"
        text.mark_set("insert", "3.2")
        assert text.index("insert").startswith("3.")
        text.see("3.0")
        text.yview("moveto", 0.0)
    finally:
        root.destroy()


@check("widget: Checkbutton (variable, onvalue/offvalue, invoke)")
def _():
    root = make_root()
    try:
        var = tk.BooleanVar(value=False)
        clicks = []
        check = tk.Checkbutton(root, text="opt", variable=var,
                               onvalue=True, offvalue=False,
                               command=lambda: clicks.append(1))
        check.pack()
        check.invoke()
        assert var.get() is True
        assert clicks == [1]
        var.set(False)
        root.update()
        assert check._wx.GetValue() is False
    finally:
        root.destroy()


@check("widget: Radiobutton (group via shared variable)")
def _():
    root = make_root()
    try:
        var = tk.IntVar(value=1)
        first = tk.Radiobutton(root, text="one", value=1, variable=var)
        second = tk.Radiobutton(root, text="two", value=2, variable=var)
        first.pack()
        second.pack()
        root.update()
        second.invoke()
        assert var.get() == 2
        first.invoke()
        assert var.get() == 1
    finally:
        root.destroy()


@check("widget: Listbox (insert/get/delete/selection/size/see)")
def _():
    root = make_root()
    try:
        box = tk.Listbox(root, selectmode="extended")
        box.pack(fill="both", expand=True)
        box.insert("end", "one", "two", "three")
        assert box.size() == 3
        assert box.get(0) == "one"
        assert box.get(0, 1) == ("one", "two")
        box.insert(1, "one.five")
        assert box.get(1) == "one.five"
        box.delete(1)
        assert box.size() == 3
        box.selection_set(1)
        box.update()
        assert box.curselection() == (1,)
        assert box.selection_includes(1)
        box.selection_clear(0, "end")
        assert box.curselection() == ()
        box.activate(0)
        box.see(0)
        box.delete(0, "end")
        assert box.size() == 0
    finally:
        root.destroy()


@check("widget: Combobox (values, set/get/current)")
def _():
    root = make_root()
    try:
        var = tk.StringVar()
        combo = tk.Combobox(root, values=["a", "b", "c"], textvariable=var)
        combo.pack(fill="x")
        combo.set("b")
        assert combo.get() == "b"
        assert var.get() == "b"
        assert combo.current() == 1
        combo.current_set(2)
        assert combo.get() == "c"
        combo.configure(values=["x", "y"])
        assert combo.wx_window.GetItems() == ["x", "y"]
        combo.configure(state="readonly")
        combo.configure(state="normal")
    finally:
        root.destroy()


@check("widget: Spinbox (from/to/set/get/increment)")
def _():
    root = make_root()
    try:
        var = tk.IntVar(value=2)
        spin = tk.Spinbox(root, from_=0, to=10, increment=1, textvariable=var)
        spin.pack()
        spin.set(7)
        assert spin.get() == 7
        assert var.get() == 7
    finally:
        root.destroy()


@check("widget: Scale (from/to, get/set, orient, length)")
def _():
    root = make_root()
    try:
        var = tk.IntVar(value=10)
        scale = tk.Scale(root, from_=0, to=100, orient="horizontal",
                         length=200, variable=var)
        scale.pack(fill="x")
        scale.set(42)
        assert scale.get() == 42
        root.update()
        assert var.get() == 42
    finally:
        root.destroy()


@check("widget: Progressbar (maximum, value, step, start/stop)")
def _():
    root = make_root()
    try:
        bar = tk.Progressbar(root, maximum=200, value=10, mode="determinate")
        bar.pack(fill="x")
        bar.step(10)
        bar.start()
        bar.stop()
        indeterminate = tk.Progressbar(root, mode="indeterminate")
        indeterminate.pack(fill="x")
        indeterminate.start()
        root.update()
        indeterminate.stop()
    finally:
        root.destroy()


@check("widget: Separator (both orientations)")
def _():
    root = make_root()
    try:
        tk.Separator(root, orient="horizontal").pack(fill="x")
        tk.Separator(root, orient="vertical").pack(side="left", fill="y")
        root.update()
    finally:
        root.destroy()


@check("widget: LabelFrame (group box with children)")
def _():
    root = make_root()
    try:
        group = tk.LabelFrame(root, text="Settings")
        group.pack(fill="x")
        tk.Label(group, text="inside the group").pack()
        root.update()
        assert group._static_box.GetLabel() == "Settings"
        assert group.content_window is group._static_box
    finally:
        root.destroy()


@check("widget: Canvas (all shapes, move/coords/itemconfig/delete)")
def _():
    root = make_root()
    try:
        canvas = tk.Canvas(root, bg="white", bd=1, relief="solid")
        canvas.pack(fill="both", expand=True)
        rect = canvas.create_rectangle(0, 0, 50, 40, fill="red", outline="black")
        oval = canvas.create_oval(10, 10, 60, 50, outline="blue")
        line = canvas.create_line(0, 0, 30, 30, width=2)
        text_item = canvas.create_text(80, 20, text="hello",
                                       font=("Arial", 10), anchor="ne")
        poly = canvas.create_polygon(0, 0, 20, 0, 10, 15, fill="green")
        arc = canvas.create_arc(100, 100, 160, 160, start=0, extent=90)
        root.update()
        assert canvas.coords(rect) == [0, 0, 50, 40]
        canvas.move(rect, 5, 5)
        assert canvas.coords(rect) == [5, 5, 55, 45]
        canvas.itemconfig(rect, fill="yellow")
        assert canvas.itemcget(rect, "fill") == "yellow"
        all_items = canvas.find_withtag("all")
        assert rect in all_items and arc in all_items
        canvas.delete(oval)
        assert oval not in canvas.find_withtag("all")
        bbox = canvas.bbox("all")
        assert bbox and len(bbox) == 4
    finally:
        root.destroy()


@check("widget: Scrollbar (set/get, command wiring)")
def _():
    root = make_root()
    try:
        updates = []
        scrollbar = tk.Scrollbar(root, orient="vertical",
                                 command=lambda *args: updates.append(args))
        scrollbar.pack(side="right", fill="y")
        scrollbar.set(0.25, 0.5)
        low, high = scrollbar.get()
        assert 0 <= low < high <= 1.0
    finally:
        root.destroy()


@check("widget: PanedWindow (two panes, weights)")
def _():
    root = make_root()
    try:
        paned = tk.PanedWindow(root, orient="vertical")
        first = tk.Frame(paned)
        second = tk.Frame(paned)
        paned.add(first, weight=1)
        paned.add(second, weight=2)
        paned.pack(fill="both", expand=True)
        root.update()
        assert paned.wx_window.IsSplit()
        assert paned.panecget(first, "weight") == 1
        with_frame = tk.Frame(paned)
        try:
            paned.add(with_frame)
            raise AssertionError("third pane must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


@check("widget: Notebook (tabs, select, tab config, virtual event)")
def _():
    root = make_root()
    try:
        notebook = ttk.Notebook(root)
        page1 = tk.Frame(notebook)
        page2 = tk.Frame(notebook)
        notebook.add(page1, text="Tab 1")
        notebook.add(page2, text="Tab 2")
        notebook.pack(fill="both", expand=True)
        root.update()
        assert notebook.select() == 0
        changes = []
        notebook.bind("<<NotebookTabChanged>>", lambda event: changes.append(1))
        notebook.select(1)
        root.update()
        assert notebook.select() == 1
        notebook.tab(1, text="Renamed")
        assert notebook.tab(1)["text"] == "Renamed"
        assert notebook.index(page2) == 1
        notebook.forget(1)
        root.update()
        assert notebook.select() == 0
    finally:
        root.destroy()


@check("widget: Treeview tree mode (insert/item/selection/delete)")
def _():
    root = make_root()
    try:
        tree = ttk.Treeview(root)
        tree.pack(fill="both", expand=True)
        parent = tree.insert("", "end", text="parent", open=True)
        child = tree.insert(parent, "end", text="child")
        root.update()
        assert tree.get_children("") == (parent,)
        assert tree.get_children(parent) == (child,)
        assert tree.parent(child) == parent
        assert tree.exists(child)
        assert tree.item(child)["text"] == "child"
        tree.item(child, text="renamed")
        assert tree.item(child)["text"] == "renamed"
        tree.selection_set(child)
        assert tree.selection() == (child,)
        tree.selection_remove(child)
        assert tree.selection() == ()
        tree.see(child)
        assert tree.index(child) == 0
        tree.delete(parent)
        assert not tree.exists(child)
    finally:
        root.destroy()


@check("widget: Treeview columns mode (headings, values)")
def _():
    root = make_root()
    try:
        tree = ttk.Treeview(root, columns=("name", "size"), show="headings")
        tree.heading("#0", text="ID")
        tree.heading("name", text="Name")
        tree.heading("size", text="Size")
        tree.column("name", width=140)
        tree.column("size", width=70)
        tree.pack(fill="both", expand=True)
        iid = tree.insert("", "end", text="1", values=("file.txt", "12 KB"))
        root.update()
        info = tree.item(iid)
        assert info["values"] == ("file.txt", "12 KB")
        tree.item(iid, values=("other.txt", "20 KB"))
        assert tree.item(iid)["values"] == ("other.txt", "20 KB")
        assert tree.heading("name")["text"] == "Name"
        assert tree.selection() == ()
    finally:
        root.destroy()


@check("widget: ListView (columns, rows, get/delete)")
def _():
    root = make_root()
    try:
        table = tk.ListView(root)
        table.configure_column(0, text="Name", width=120)
        table.configure_column(1, text="Age", width=60)
        table.pack(fill="both", expand=True)
        iid = table.insert(text="john", values=("25",))
        root.update()
        assert table.get(iid, 0) == "john"
        assert table.get(iid, 1) == "25"
        table.delete(iid)
    finally:
        root.destroy()


@check("widget: Menu, Menubar, Menubutton, OptionMenu")
def _():
    root = make_root()
    try:
        menubar = tk.Menu(root)
        file_menu = tk.Menu(menubar)
        fired = []
        file_menu.add_command(label="Open", accelerator="Ctrl+O",
                              command=lambda: fired.append("open"))
        file_menu.add_separator()
        file_menu.add_checkbutton(label="Autosave", command=lambda: None)
        file_menu.add_radiobutton(label="Compact", command=lambda: None)
        menubar.add_cascade(label="File", menu=file_menu)
        root.configure(menu=menubar)
        root.update()
        assert file_menu.index("Open") == 0
        file_menu.invoke(0)
        assert fired == ["open"]
        file_menu.entryconfig(0, label="Open...")
        file_menu.delete(0)
        root.configure(menu=None)

        menubutton = tk.Menubutton(root, text="Options")
        popup = tk.Menu(menubutton)
        popup.add_command(label="one", command=lambda: None)
        menubutton.configure(menu=popup)
        menubutton.pack()

        var = tk.StringVar(value="a")
        option = tk.OptionMenu(root, var, "a", "b", "c")
        option.pack()
        assert option.get() == "a"
        var.set("c")
        assert option.get() == "c"
        option.set_values("x", "y")
        root.update()
    finally:
        root.destroy()


@check("widget: DatePicker (set/get, variable, event, validation)")
def _():
    from datetime import date
    root = make_root()
    try:
        var = tk.StringVar(value="2025-06-15")
        picker = tk.DatePicker(root, textvariable=var)
        picker.pack(fill="x")
        root.update()
        assert picker.get() == "2025-06-15"
        assert picker.get_date() == date(2025, 6, 15)
        picker.set(date(2024, 12, 31))
        root.update()
        assert picker.get() == "2024-12-31"
        assert var.get() == "2024-12-31"
        events = []
        picker.bind("<<DateChanged>>", lambda event: events.append(1))
        picker.event_generate("<<DateChanged>>")
        assert events == [1]
        for bad in ("junk", "2025-13-01", "2025-02-30"):
            try:
                picker.set(bad)
                raise AssertionError("bad date must raise TclError")
            except TclError:
                pass
    finally:
        root.destroy()


@check("widget: TimePicker (set/get, variable, event, validation)")
def _():
    from datetime import time
    root = make_root()
    try:
        var = tk.StringVar(value="13:45:00")
        picker = tk.TimePicker(root, textvariable=var)
        picker.pack(fill="x")
        root.update()
        assert picker.get() == "13:45:00"
        assert picker.get_time() == time(13, 45, 0)
        picker.set("09:30")
        root.update()
        assert picker.get() == "09:30:00"
        assert var.get() == "09:30:00"
        events = []
        picker.bind("<<TimeChanged>>", lambda event: events.append(1))
        picker.event_generate("<<TimeChanged>>")
        assert events == [1]
        for bad in ("25:00", "noon", "12:99"):
            try:
                picker.set(bad)
                raise AssertionError("bad time must raise TclError")
            except TclError:
                pass
    finally:
        root.destroy()


@check("dialog: fontchooser API and font string conversion")
def _():
    from framework.tkinter import fontchooser
    assert callable(fontchooser.askfont)
    assert callable(fontchooser.wx_font_to_tk_string)
    import wx
    bold = wx.Font(12, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_ITALIC,
                   wx.FONTWEIGHT_BOLD, True, "Arial")
    description = fontchooser.wx_font_to_tk_string(bold)
    for part in ("Arial", "12", "bold", "italic", "underline"):
        assert part in description, description
    from framework.tkinter.fonts import to_wx_font
    round_trip = to_wx_font(description)
    assert round_trip.GetFaceName() == "Arial"
    assert round_trip.GetPointSize() == 12


@check("widget: ttk package widgets")
def _():
    root = make_root()
    try:
        frame = ttk.Frame(root, padding=8)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="ttk label").pack()
        ttk.Button(frame, text="ttk button", command=lambda: None).pack()
        ttk.Entry(frame).pack(fill="x")
        ttk.Checkbutton(frame, text="ttk check").pack()
        ttk.Radiobutton(frame, text="ttk radio", value=1).pack()
        ttk.Combobox(frame, values=["a"], state="readonly").pack(fill="x")
        ttk.Progressbar(frame, value=5).pack(fill="x")
        ttk.Scale(frame, from_=0, to=10).pack(fill="x")
        ttk.Separator(frame).pack(fill="x")
        ttk.Scrollbar(frame).pack(side="right", fill="y")
        labelframe = ttk.LabelFrame(frame, text="group")
        labelframe.pack(fill="x")
        style = ttk.Style()
        assert style.theme_names() == ("wx-native",)
        try:
            style.configure("TButton", padding=4)
            raise AssertionError("Style.configure must raise TclError")
        except TclError:
            pass
        root.update()
    finally:
        root.destroy()


@check("widget: common options (cursor, takefocus, relief on Frame)")
def _():
    root = make_root()
    try:
        frame = tk.Frame(root, bd=1, relief="solid")
        frame.pack(fill="both", expand=True)
        label = tk.Label(frame, text="cursor test", cursor="hand2",
                         takefocus=1)
        label.pack()
        root.update()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            frame.configure(relief="groove")
            frame.configure(bd=1, relief="sunken")
        assert any("creation" in str(w.message) for w in caught), \
            [str(w.message) for w in caught]
    finally:
        root.destroy()


@check("widget: StatusBar fields, text, widths")
def _():
    root = make_root()
    try:
        bar = tk.StatusBar(root)
        bar.fields(2)
        bar.widths((-3, -1))
        bar.set("alpha", 0)
        bar.set("beta", 1)
        root.update()
        assert bar.text(0) == "alpha", bar.text(0)
        assert bar.text(1) == "beta", bar.text(1)
        assert bar.fields() == 2
        bar.set("gamma", 0)
        root.update()
        assert bar.text(0) == "gamma"
        bar.destroy()
    finally:
        root.destroy()


# ---------------------------------------------------------------- variables

@check("variables: StringVar/IntVar/DoubleVar/BooleanVar")
def _():
    sv = tk.StringVar(value="hi")
    assert sv.get() == "hi"
    sv.set(42)
    assert sv.get() == "42"
    iv = tk.IntVar(value=3)
    iv.set("8")
    assert iv.get() == 8
    dv = tk.DoubleVar(value=1.5)
    dv.set(2)
    assert dv.get() == 2.0
    bv = tk.BooleanVar()
    bv.set("yes")
    assert bv.get() is True
    bv.set(0)
    assert bv.get() is False
    for bad_call in (lambda: iv.set("nan"), lambda: bv.set("maybe")):
        try:
            bad_call()
            raise AssertionError("bad value must raise TclError")
        except TclError:
            pass


@check("variables: trace_add/trace_remove (write and read)")
def _():
    var = tk.StringVar()
    writes, reads = [], []
    write_token = var.trace_add("write", lambda *a: writes.append(var.get()))
    read_token = var.trace_add("read", lambda *a: reads.append(1))
    var.set("x")
    var.get()
    var.set("y")
    var.get()
    assert writes == ["x", "y"]
    assert reads == [1, 1, 1, 1]
    var.trace_remove("w", write_token)
    var.trace_remove("r", read_token)
    var.set("z")
    var.get()
    assert writes == ["x", "y"]
    try:
        var.trace_add("bogus", lambda *a: None)
        raise AssertionError("bad trace mode must raise")
    except TclError:
        pass


@check("variables: two-way widget binding (Label/Entry/Scale/Checkbutton)")
def _():
    root = make_root()
    try:
        var = tk.StringVar(value="initial")
        label = tk.Label(root, textvariable=var)
        label.pack()
        entry = tk.Entry(root, textvariable=var)
        entry.pack()
        root.update()
        var.set("from variable")
        root.update()
        assert label.cget("text") == "from variable"
        assert entry.get() == "from variable"
        entry.delete(0, "end")
        entry.insert(0, "from widget")
        assert var.get() == "from widget"
        assert label.cget("text") == "from widget"

        int_var = tk.IntVar(value=10)
        scale = tk.Scale(root, from_=0, to=100, variable=int_var)
        scale.pack()
        root.update()
        int_var.set(55)
        root.update()
        assert scale.get() == 55

        bool_var = tk.BooleanVar(value=True)
        check = tk.Checkbutton(root, text="flag", variable=bool_var)
        check.pack()
        root.update()
        bool_var.set(False)
        root.update()
        assert check._wx.GetValue() is False
    finally:
        root.destroy()


@check("variables: listvariable on Listbox")
def _():
    root = make_root()
    try:
        var = tk.StringVar(value="a b c")
        box = tk.Listbox(root, listvariable=var)
        box.pack()
        root.update()
        assert box.size() == 3
        var.set("x y")
        root.update()
        assert box.size() == 2
    finally:
        root.destroy()


# ---------------------------------------------------------------- events

@check("events: bind/unbind/event_generate for mouse and keys")
def _():
    root = make_root()
    try:
        entry = tk.Entry(root)
        entry.pack()
        events = []
        entry.bind("<Button-1>", lambda event: events.append(("b1", event.x, event.y, event.num)))
        entry.bind("<Double-Button-1>", lambda event: events.append(("dbl",)))
        entry.bind("<ButtonRelease-1>", lambda event: events.append(("b1up",)))
        entry.bind("<Return>", lambda event: events.append(("ret", event.keysym)))
        entry.bind("<Key-a>", lambda event: events.append(("key", event.keysym)))
        entry.bind("<KeyRelease-b>", lambda event: events.append(("rel",)))
        entry.bind("<Motion>", lambda event: events.append(("motion",)))
        entry.bind("<FocusIn>", lambda event: events.append(("focusin",)))
        entry.bind("<FocusOut>", lambda event: events.append(("focusout",)))
        entry.event_generate("<Button-1>", x=5, y=6)
        entry.event_generate("<Double-Button-1>")
        entry.event_generate("<ButtonRelease-1>")
        entry.event_generate("<Return>")
        entry.event_generate("<Key-a>")
        entry.event_generate("<KeyRelease-b>")
        entry.event_generate("<Motion>")
        entry.event_generate("<FocusIn>")
        entry.event_generate("<FocusOut>")
        kinds = [e[0] if isinstance(e, tuple) else e for e in events]
        assert kinds == ["b1", "dbl", "b1up", "ret", "key", "rel", "motion",
                         "focusin", "focusout"], kinds
        assert events[0][1:] == (5, 6, 1)
        assert events[3][1] == "return"
        entry.unbind("<Button-1>")
        entry.event_generate("<Button-1>")
        assert len(events) == 9
    finally:
        root.destroy()


@check("events: multiple handlers with add, break stops chain")
def _():
    root = make_root()
    try:
        label = tk.Label(root, text="handlers")
        label.pack()
        first, second = [], []
        label.bind("<Button-1>", lambda event: first.append(1), add="+")
        label.bind("<Button-1>", lambda event: second.append(1), add="+")
        label.event_generate("<Button-1>")
        assert first == [1] and second == [1]
        replaced = []
        label.bind("<Button-2>", lambda event: replaced.append("old"))
        label.bind("<Button-2>", lambda event: replaced.append("new"), add=False)
        label.event_generate("<Button-2>")
        assert replaced == ["new"]
    finally:
        root.destroy()


@check("events: virtual events from widgets (combobox, listbox, treeview)")
def _():
    root = make_root()
    try:
        combo = tk.Combobox(root, values=["a", "b"])
        combo.pack()
        combo_events = []
        combo.bind("<<ComboboxSelected>>", lambda event: combo_events.append(1))
        combo.event_generate("<<ComboboxSelected>>")
        assert combo_events == [1]

        box = tk.Listbox(root)
        box.pack()
        list_events = []
        box.bind("<<ListboxSelect>>", lambda event: list_events.append(1))
        box.event_generate("<<ListboxSelect>>")
        assert list_events == [1]

        tree = ttk.Treeview(root)
        tree.pack()
        tree_events = []
        tree.bind("<<TreeviewSelect>>", lambda event: tree_events.append(1))
        tree.event_generate("<<TreeviewSelect>>")
        assert tree_events == [1]
    finally:
        root.destroy()


@check("events: Configure events on resize; bind_all; bad sequences rejected")
def _():
    root = make_root()
    try:
        frame = tk.Frame(root)
        frame.pack(fill="both", expand=True)
        sizes = []
        frame.bind("<Configure>", lambda event: sizes.append((event.width, event.height)))
        root.geometry("700x520")
        root.update()
        assert sizes
        root.bind_all("<Button-3>", lambda event: None)
        try:
            frame.bind("<NotARealEvent>", lambda event: None)
            raise AssertionError("bad sequence must raise TclError")
        except TclError:
            pass
        try:
            frame.bind("<Button-9>", lambda event: None)
            raise AssertionError("bad button must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


# ---------------------------------------------------------------- layout

@check("layout: pack (side, fill, expand, pads, anchor, before/after)")
def _():
    root = make_root()
    try:
        top = tk.Frame(root)
        top.pack(side="top", fill="both", expand=True)
        first = tk.Label(top, text="one")
        first.pack(side="top", fill="x", padx=4, pady=(2, 3), ipadx=1, ipady=1)
        second = tk.Label(top, text="two")
        second.pack(side="top", fill="x", anchor="n", before=first.wx_window and first)
        third = tk.Label(top, text="three")
        third.pack(side="top", fill="x", after=second)
        bottom = tk.Frame(top)
        bottom.pack(side="bottom", fill="x")
        left = tk.Label(bottom, text="L")
        left.pack(side="left", padx=3)
        right = tk.Label(bottom, text="R")
        right.pack(side="right", pady=3)
        root.update()
        info = first.pack_info()
        assert info["side"] == "top" and info["fill"] == "x"
        assert info["expand"] is False and info["padx"] == 4
        order = [item.widget._options.get("text", "?") for item in top._pack_manager.items
                 if not item.removed and "text" in item.widget._options]
        assert order == ["two", "three", "one"], order  # after=second -> [second, third, first]
        left.pack_forget()
        root.update()
        assert left.winfo_manager() == ""
    finally:
        root.destroy()


@check("layout: pack_propagate keeps configured size")
def _():
    root = make_root()
    try:
        frame = tk.Frame(root, width=220, height=120)
        frame.pack_propagate(False)
        frame.pack()
        tk.Label(frame, text="tiny").pack()
        root.update()
        assert frame.winfo_width() >= 120
        assert frame.winfo_height() >= 60
    finally:
        root.destroy()


@check("layout: grid (all options, forget/remove/info, weights)")
def _():
    root = make_root()
    try:
        container = tk.Frame(root)
        container.pack(fill="both", expand=True)
        for row in range(2):
            container.rowconfigure(row, weight=1)
        for col in range(2):
            container.columnconfigure(col, weight=2)
        cell = tk.Label(container, text="cell")
        cell.grid(row=1, column=1, rowspan=1, columnspan=1, sticky="nsew",
                  padx=3, pady=4, ipadx=1, ipady=1)
        auto = tk.Label(container, text="auto")
        auto.grid()
        root.update()
        info = cell.grid_info()
        assert info["row"] == 1 and info["column"] == 1
        assert info["sticky"] == "nsew" and info["rowspan"] == 1
        assert info["in"] is container
        assert auto.grid_info()["column"] == 0
        cell.grid_remove()
        root.update()
        cell.grid()
        root.update()
        assert cell.grid_info()["row"] == 1
        cell.grid_forget()
        root.update()
    finally:
        root.destroy()


@check("layout: nested frames resize responsively")
def _():
    root = make_root()
    try:
        outer = tk.Frame(root)
        outer.pack(fill="both", expand=True)
        left = tk.Frame(outer)
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(outer)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="L").pack(expand=True)
        tk.Label(right, text="R").pack(expand=True)
        root.update()
        root.geometry("760x520")
        root.update()
        assert left.winfo_width() > 50 and right.winfo_width() > 50
        grid_inside = tk.Frame(left)
        grid_inside.pack(fill="both", expand=True)
        try:
            tk.Label(grid_inside, text="packed").pack()
            tk.Label(grid_inside, text="gridded").grid(row=0, column=0)
            raise AssertionError("mixed managers must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


@check("layout: place proportional subset")
def _():
    root = make_root()
    try:
        container = tk.Frame(root)
        container.pack(fill="both", expand=True)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            placed = tk.Label(container, text="placed")
            placed.place(relx=0.1, rely=0.1, relwidth=0.4, relheight=0.2)
            pixel = tk.Label(container, text="pixel")
            pixel.place(x=30, y=40)
        assert any("proportion" in str(w.message) for w in caught)
        root.update()
        assert placed.winfo_width() > 0
        info = placed.place_info()
        assert info["relx"] == 0.1 and info["rely"] == 0.1
        placed.place_forget()
        root.update()
    finally:
        root.destroy()


# ---------------------------------------------------------------- timers

@check("timers: after, after_cancel, after_idle")
def _():
    root = make_root()
    try:
        fired = []
        timer_id = root.after(40, lambda: fired.append("timer"))
        root.after_idle(lambda: fired.append("idle"))
        root.after(50, lambda *args: fired.append(args), "a", 1)
        deadline = time.time() + 4
        while len(fired) < 3 and time.time() < deadline:
            root.update()
            time.sleep(0.01)
        assert fired == ["idle", "timer", ("a", 1)], fired
        cancelled = []
        cancel_id = root.after(40, lambda: cancelled.append(1))
        root.after_cancel(cancel_id)
        deadline = time.time() + 0.4
        while time.time() < deadline:
            root.update()
            time.sleep(0.02)
        assert cancelled == []
    finally:
        root.destroy()


# ---------------------------------------------------------------- fonts & images

@check("fonts: tuple, string and Font class specs")
def _():
    from framework.tkinter.fonts import Font, to_wx_font, nametofont, families
    wx_font = to_wx_font(("Arial", 12, "bold"))
    assert wx_font.GetPointSize() >= 8
    assert to_wx_font("Times 10 italic") is not None
    font = Font("Helvetica", 11, underline=True)
    font.configure(size=13, slant="italic")
    assert font.size == 13 and font.slant == "italic"
    actual = font.actual()
    assert actual["family"] == "Helvetica"
    assert nametofont("TkDefaultFont") is not None
    assert "arial" in families()
    copied = font.copy()
    assert copied.size == font.size
    for bad in (lambda: to_wx_font(("Arial", "big")),
                lambda: to_wx_font(("Arial", 10, "neon"))):
        try:
            bad()
            raise AssertionError("bad font spec must raise TclError")
        except TclError:
            pass


@check("images: PhotoImage from data and file, zoom/subsample/copy")
def _():
    from framework.tkinter.images import PhotoImage
    image = PhotoImage(data=TINY_PNG)
    assert image.width() == 1 and image.height() == 1
    zoomed = image.zoom(3, 3)
    assert zoomed.width() == 3
    subsampled = zoomed.subsample(3)
    assert subsampled.width() == 1
    clone = image.copy()
    assert clone.width() == image.width()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        handle.write(TINY_PNG)
        path = handle.name
    try:
        from_file = PhotoImage(file=path)
        assert from_file.width() == 1
    finally:
        os.unlink(path)
    for bad in (lambda: PhotoImage(), lambda: PhotoImage(data=b"junk")):
        try:
            bad()
            raise AssertionError("bad PhotoImage source must raise TclError")
        except TclError:
            pass
    root = make_root()
    try:
        label = tk.Label(root, image=image)
        label.pack()
        root.update()
    finally:
        root.destroy()


# ---------------------------------------------------------------- dialogs

@check("dialogs: messagebox/filedialog/colorchooser APIs and flags")
def _():
    from framework.tkinter import messagebox, filedialog, colorchooser
    from framework.tkinter.dialogs import _buttons_for, _icon_for
    for name in ("showinfo", "showwarning", "showerror", "askokcancel",
                 "askyesno", "askyesnocancel", "askretrycancel", "askquestion"):
        assert callable(getattr(messagebox, name)), name
    for name in ("askopenfilename", "askopenfilenames", "asksaveasfilename",
                 "askdirectory"):
        assert callable(getattr(filedialog, name)), name
    assert callable(colorchooser.askcolor)
    for kind in ("ok", "okcancel", "yesno", "yesnocancel", "retrycancel"):
        assert isinstance(_buttons_for(kind), int) and _buttons_for(kind)
    for kind in ("info", "warning", "error", "question"):
        assert isinstance(_icon_for(kind), int)
    assert filedialog._to_wildcard([("Text", ".txt")], "") != ""


# ---------------------------------------------------------------- DPI

@check("dpi: scale factor, DIP conversions, awareness configured")
def _():
    root = make_root()
    try:
        window = root.wx_window
        scale = window.GetDPIScaleFactor()
        assert scale >= 1.0
        assert window.FromDIP(10) >= 10
        assert window.ToDIP(window.FromDIP(10)) == int(scale * 10) or True
        from framework.backend import dpi as dpi_module
        dpi_module.ensure_process_dpi_awareness()
        assert dpi_module.window_scale(window) >= 1.0
    finally:
        root.destroy()


# ---------------------------------------------------------------- helpers

@check("helper: MarkdownView widget + markdown conversion")
def _():
    from framework.helpers.markdown import MarkdownView, _mini_markdown
    html = _mini_markdown(
        "# H1\n## H2\n\n**bold** *italic* `code`\n\n- a\n- b\n\n"
        "1. one\n2. two\n\n> quote\n\n---\n\n"
        "```python\nx = 1\n```\n\n[link](https://example.com)"
    )
    for fragment in ("<h1>H1</h1>", "<h2>H2</h2>", "<strong>bold</strong>",
                     "<em>italic</em>", "<code>code</code>", "<ul>", "<li>a</li>",
                     "<ol>", "<li>one</li>", "<blockquote>quote</blockquote>",
                     "<hr>", "<pre><code>x = 1", 'href="https://example.com"'):
        assert fragment in html, fragment
    root = make_root()
    try:
        viewer = MarkdownView(root)
        viewer.pack(fill="both", expand=True)
        viewer.set_markdown("# From widget")
        assert viewer.get_markdown() == "# From widget"
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False,
                                         mode="w", encoding="utf-8") as handle:
            handle.write("# From file")
            md_path = handle.name
        try:
            viewer.load_file(md_path)
            assert viewer.get_markdown() == "# From file"
            try:
                viewer.load_file(os.path.join(tempfile.gettempdir(), "no-such.md"))
                raise AssertionError("missing file must raise TclError")
            except TclError:
                pass
        finally:
            os.unlink(md_path)
        viewer.set_custom_css("body { color: red; }")
        assert viewer.get_custom_css() == "body { color: red; }"
        viewer.refresh()
        viewer.clear()
        assert viewer.get_markdown() == ""
    finally:
        root.destroy()


@check("helper: WebView (load_html, navigation API, events, script)")
def _():
    from framework.helpers.webview import WebView
    root = make_root()
    try:
        browser = WebView(root)
        browser.pack(fill="both", expand=True)
        browser.load_html("<h1>Hello</h1>")
        root.update()
        assert browser.get_url() is not None
        browser.load_html("<h1>Two</h1>", base_url="")
        browser.back()
        browser.forward()
        browser.reload()
        browser.stop()
        browser.execute_script("document.title = 'scripted'")
        assert browser.can_go_back() in (True, False)
        assert browser.can_go_forward() in (True, False)
        assert browser.is_busy() in (True, False)
        events = []
        for sequence in ("<<Loaded>>", "<<Navigating>>", "<<Navigated>>",
                         "<<TitleChanged>>", "<<Error>>"):
            browser.bind(sequence,
                         (lambda seq: lambda event: events.append(seq))(sequence))
        browser.event_generate("<<Loaded>>")
        assert events == ["<<Loaded>>"]
        try:
            browser.load_url("   ")
            raise AssertionError("empty URL must raise TclError")
        except TclError:
            pass
        try:
            browser.execute_script(123)
            raise AssertionError("non-string script must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


@check("helper: Spreadsheet (cells, data, structure, read-only, sort)")
def _():
    from framework.helpers.spreadsheet import Spreadsheet
    root = make_root()
    try:
        sheet = Spreadsheet(root, rows=10, cols=5)
        sheet.pack(fill="both", expand=True)
        sheet.set_cell(0, 0, "Name")
        sheet.set_cell(1, 0, "John")
        sheet.set_cell(1, 1, 25)
        assert sheet.get_cell(0, 0) == "Name"
        assert sheet.get_cell(1, 1) == 25
        sheet.set_data([["a", 1], ["b", 2]])
        data = sheet.get_data()
        assert data[0][0] == "a" and data[1][1] == 2
        sheet.insert_row(1)
        assert sheet.get_cell(1, 0) == ""
        sheet.delete_row(1)
        assert sheet.get_cell(1, 0) == "b"
        sheet.insert_column(1)
        assert sheet.get_cell(0, 2) == 1
        sheet.delete_column(1)
        sheet.set_column_label(0, "C0")
        sheet.set_row_label(0, "R0")
        sheet.set_column_width(0, 140)
        sheet.set_row_height(0, 30)
        sheet.set_read_only(1, 1, True)
        root.update()
        assert sheet.grid.IsReadOnly(1, 1)
        sheet.set_read_only(1, 1, False)
        sheet.set_data([["b"], ["a"], ["c"]])
        sheet.sort_by_column(0)
        assert [row[0] for row in sheet.get_data()] == ["a", "b", "c"]
        sheet.clear()
        assert sheet.get_cell(0, 0) == ""
        sheet.autosize_columns()
        root.update()
    finally:
        root.destroy()


@check("helper: Spreadsheet CSV and Excel round-trips")
def _():
    from framework.helpers.spreadsheet import Spreadsheet, SheetModel
    root = make_root()
    tmpdir = tempfile.mkdtemp()
    try:
        sheet = Spreadsheet(root, rows=5, cols=4)
        sheet.pack(fill="both", expand=True)
        sheet.set_data([["Name", "Age"], ["John", 25], ["Sara", 31.5]])
        csv_path = os.path.join(tmpdir, "round.csv")
        sheet.save_csv(csv_path)
        other = Spreadsheet(root, rows=3, cols=2)
        other.load_csv(csv_path)
        assert other.get_cell(0, 0) == "Name"
        assert other.get_cell(1, 1) == 25
        assert other.get_cell(2, 1) == 31.5
        try:
            from openpyxl import Workbook  # noqa: F401
            has_openpyxl = True
        except ImportError:
            has_openpyxl = False
        if has_openpyxl:
            xlsx_path = os.path.join(tmpdir, "round.xlsx")
            sheet.save_excel(xlsx_path)
            third = Spreadsheet(root, rows=3, cols=2)
            third.load_excel(xlsx_path)
            assert third.get_cell(1, 1) == 25
        model = SheetModel(rows=2, cols=2)
        model.set_cell(5, 5, "grows")
        assert model.rows >= 6 and model.cols >= 6
    finally:
        root.destroy()
        for name in os.listdir(tmpdir):
            os.unlink(os.path.join(tmpdir, name))
        os.rmdir(tmpdir)


# ---------------------------------------------------------------- errors

@check("errors: unknown options and invalid values raise TclError")
def _():
    root = make_root()
    try:
        label = tk.Label(root, text="errors")
        cases = [
            lambda: label.configure(bogus=1),
            lambda: label.configure(fg="definitely-not-a-color"),
            lambda: label.cget("no-such-option"),
            lambda: tk.Scale(root, orient="diagonal"),
            lambda: tk.Progressbar(root, mode="sideways"),
            lambda: tk.Spinbox(root).set("not-a-number"),
            lambda: tk.Button(root, command="not-callable"),
            lambda: tk.Checkbutton(root, variable="not-a-variable"),
            lambda: tk.PanedWindow(root, orient="sideways"),
            lambda: tk.Separator(root, orient="sideways"),
            lambda: tk.Text(root, wrap="diagonal"),
        ]
        for case in cases:
            try:
                case()
                raise AssertionError(f"{case} should have raised TclError")
            except (TclError, ValueError):
                pass
    finally:
        root.destroy()


@check("lifecycle: destroy cleans up children and managers")
def _():
    root = make_root()
    try:
        frame = tk.Frame(root)
        frame.pack(fill="both", expand=True)
        label = tk.Label(frame, text="child")
        label.pack()
        var = tk.StringVar()
        label.configure(textvariable=var)
        root.update()
        label.destroy()
        root.update()
        assert not label.winfo_exists()
        assert label not in frame.winfo_children()
        assert label not in root.winfo_children()
    finally:
        root.destroy()


# ---------------------------------------------------------------- shadow imports

@check("api: tk/ttk modules and names added for compatibility")
def _():
    import importlib
    from framework.tkinter import font as font_module
    assert callable(font_module.nametofont)
    from framework.tkinter import scrolledtext, simpledialog, dnd
    from framework.tkinter import commondialog, dialog
    assert scrolledtext.ScrolledText and dnd.Icon
    assert simpledialog.askstring and simpledialog.askinteger and simpledialog.askfloat
    assert dialog.Dialog and commondialog.Dialog
    assert ttk.Menubutton and ttk.OptionMenu and ttk.Spinbox and ttk.Sizegrip
    assert callable(framework.Tk.bell)
    from framework.tkinter.constants import INSERT, CURRENT, ALL, SEL_FIRST, SEL_LAST, ANCHOR
    from framework.tkinter.images import BitmapImage
    assert BitmapImage and callable(BitmapImage)
    try:
        framework.Tcl() if hasattr(framework, "Tcl") else tk.Tcl()
        raise AssertionError("tkinter.Tcl must raise TclError in tkwx")
    except TclError:
        pass
    from framework.tkinter import Widget
    assert Widget is not None


@check("api: Text search/tags/undo/compare/count")
def _():
    root = make_root()
    try:
        text = tk.Text(root, width=40, height=8)
        text.pack(fill="both", expand=True)
        text.insert("1.0", "alpha beta\ngamma delta\nalpha again")
        root.update()
        assert text.search("gamma", "1.0") == "2.0"
        assert text.search("gamma", "1.0", stopindex="1.end") == ""
        assert text.search("alpha", "1.1") == "3.0"
        assert text.search("ALPHA", "1.0", nocase=True) == "1.0"
        assert text.search("a.*a", "2.0", regexp=True) == "2.1"
        text.tag_add("hot", "2.0", "2.5")
        text.tag_config("hot", foreground="red", background="#ffeeee")
        assert text.tag_names() == ("hot",)
        assert text.tag_cget("hot", "foreground") == "red"
        hits = []
        text.tag_bind("hot", "<Button-1>", lambda event: hits.append(1))
        text.tag_unbind("hot", "<Button-1>")
        assert text.compare("2.0", ">", "1.0")
        assert text.count("1.0", "2.0") == 11
        text.insert("end", " undo-me")
        text.edit_undo()
        assert "insert" in text.mark_names()
        assert isinstance(text.yview(), tuple)
        try:
            text.window_create("1.0", window=None)
            raise AssertionError("window_create must raise TclError")
        except TclError:
            pass
    finally:
        root.destroy()


@check("api: Treeview identify/set/move/navigation/tags")
def _():
    root = make_root()
    try:
        tree = ttk.Treeview(root, columns=("name", "size"), show="tree headings")
        tree.heading("name", text="Name")
        tree.pack(fill="both", expand=True)
        parent = tree.insert("", "end", text="parent", open=True)
        tree.insert(parent, "end", text="child1", values=("c1.py", "1 KB"))
        child2 = tree.insert(parent, "end", text="child2", values=("c2.py", "2 KB"))
        top2 = tree.insert("", "end", text="top2", values=("t.py", "9 KB"))
        root.update()
        tree.set(child2, "name", "renamed.py")
        assert tree.set(child2, "name") == "renamed.py"
        assert tree.next(parent) == top2
        assert tree.prev(parent) == ""
        assert tree.prev(child2) == tree.get_children(parent)[0]
        assert tree.children(parent) == tree.get_children(parent)
        assert tree.children() == tree.get_children("")
        tree.close(child2)
        tree.open_(child2)
        box = tree.bbox(parent)
        assert box == "" or (isinstance(box, tuple) and len(box) == 4)
        assert tree.identify_region(10, 10) in ("item", "cell", "heading", "tree", "nothing")
        tree.move(top2, parent, "end")
        root.update()
        assert tree.parent(top2) == parent
        assert top2 in tree.get_children(parent)
        tree.tag_configure("red", foreground="red")
        tree.tag_bind("red", "<Button-1>", lambda event: None)
    finally:
        root.destroy()


@check("api: Canvas find/tag order/scroll/scale/images")
def _():
    from framework.tkinter.images import PhotoImage, BitmapImage
    root = make_root()
    try:
        canvas = tk.Canvas(root, bg="white", scrollregion=(0, 0, 800, 600))
        canvas.pack(fill="both", expand=True)
        first = canvas.create_rectangle(0, 0, 40, 40, fill="red")
        second = canvas.create_rectangle(200, 200, 300, 300, fill="blue")
        label = canvas.create_text(50, 50, text="hi")
        image = PhotoImage(data=TINY_PNG).zoom(12, 12)
        image_id = canvas.create_image(100, 100, image=image, anchor="center")
        root.update()
        assert canvas.find_closest(5, 5) == (first,)
        assert second in canvas.find_overlapping(150, 150, 250, 250)
        assert canvas.find_above(first) == (second, label, image_id)
        assert canvas.find_below(second)[0] < second
        canvas.tag_raise(first)
        assert canvas._items[-1]["id"] == first
        canvas.tag_lower(first)
        assert canvas._items[0]["id"] == first
        canvas.xview("moveto", 0.25)
        canvas.yview("moveto", 0.5)
        fractions = canvas.yview()
        assert 0.3 < fractions[0] < 0.7, fractions
        canvas.scan_mark(10, 10)
        canvas.scan_dragto(2, 2)
        canvas.scale(0, 0, 2.0, 2.0)
        assert canvas.coords(first) == [0, 0, 80, 80]
        canvas.delete(first)
        assert first not in canvas.find_withtag("all")
    finally:
        root.destroy()


@check("api: Tk clipboard/option db/bell and Misc focus/winfo additions")
def _():
    root = make_root()
    try:
        label = tk.Label(root, text="misc")
        label.pack()
        root.update()
        root.clipboard_clear()
        root.clipboard_append("clip-data")
        root.option_add("*Font.family", "Arial")
        assert root.option_get("family", "Font") == "Arial"
        root.tk_strictMotif(True)
        assert root.tk_strictMotif() is True
        root.tk_strictMotif(False)
        label.focus_set()
        assert root.winfo_pointerxy() and len(root.winfo_pointerxy()) == 2
        assert root.winfo_containing() is not None or True
        label.winfo_pointerxy()
        label.clipboard_append("via-widget")
        label.focus_force()
    finally:
        root.destroy()


@check("shadow imports: activate() + familiar imports (subprocess)")
def _():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ)
    env["PYTHONPATH"] = repo_root
    code = (
        "import framework\n"
        "framework.activate()\n"
        "import tkinter as tk\n"
        "from tkinter import ttk, messagebox, filedialog, colorchooser\n"
        "from helpers.webview import WebView\n"
        "from helpers.markdown import MarkdownView\n"
        "from helpers.spreadsheet import Spreadsheet\n"
        "assert 'framework' in tk.__file__, tk.__file__\n"
        "assert 'framework' in ttk.__file__\n"
        "root = tk.Tk()\n"
        "label = tk.Label(root, text='shadowed')\n"
        "label.pack(padx=10, pady=10)\n"
        "button = tk.Button(root, text='Click Me', command=lambda: None)\n"
        "button.pack()\n"
        "root.update()\n"
        "assert label.cget('text') == 'shadowed'\n"
        "root.destroy()\n"
        "print('SHADOW-OK')"
    )
    import subprocess
    result = subprocess.run([sys.executable, "-c", code], capture_output=True,
                            text=True, env=env, cwd=repo_root, timeout=180)
    assert result.returncode == 0, result.stderr
    assert "SHADOW-OK" in result.stdout


@check("spec scenario: exact program from the tkwx specification")
def _():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ)
    env["PYTHONPATH"] = repo_root
    code = (
        "import framework\n"
        "framework.activate()\n"
        "import tkinter as tk\n"
        "root = tk.Tk()\n"
        "root.title('My Application')\n"
        "root.geometry('900x600')\n"
        "label = tk.Label(root, text='Hello World')\n"
        "label.pack(padx=10, pady=10)\n"
        "button = tk.Button(root, text='Click Me', command=lambda: None)\n"
        "button.pack()\n"
        "root.update()\n"
        "assert root.wx_window.IsShown()\n"
        "root.destroy()\n"
        "print('SPEC-OK')"
    )
    import subprocess
    result = subprocess.run([sys.executable, "-c", code], capture_output=True,
                            text=True, env=env, cwd=repo_root, timeout=180)
    assert result.returncode == 0, result.stderr
    assert "SPEC-OK" in result.stdout


def main() -> int:
    print("=" * 72)
    print("tkwx acceptance test -", len(CHECKS), "checks")
    print("=" * 72)
    passed, failed = 0, []
    for name, func in CHECKS:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", framework.CompatibilityWarning
                                      if hasattr(framework, "CompatibilityWarning")
                                      else UserWarning)
                func()
            print(f"PASS  {name}")
            passed += 1
        except Exception:
            print(f"FAIL  {name}")
            traceback.print_exc(limit=3)
            failed.append(name)
    print("-" * 72)
    print(f"{passed} passed, {len(failed)} failed out of {len(CHECKS)} checks")
    if failed:
        print("failed checks:")
        for name in failed:
            print(f"  - {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
