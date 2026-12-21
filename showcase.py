"""showcase.py - live demo of every widget type in the tkwx framework.

Run it from a checkout (or anywhere, with tkwx installed):

    python showcase.py

The window opens a tab per area; everything is interactive. Close the
window or press Escape to quit.
"""

import random

import framework

framework.activate()

import tkinter as tk  # noqa: E402  (shadow import set up by activate())
from tkinter import (colorchooser, filedialog, fontchooser,  # noqa: E402
                     messagebox, ttk)
from tkinter.font import families, nametofont  # noqa: E402

from helpers.markdown import MarkdownView  # noqa: E402
from helpers.spreadsheet import Spreadsheet  # noqa: E402
from helpers.webview import WebView  # noqa: E402

def _checker_png(size: int = 8) -> bytes:
    """Build a small checkerboard PNG with the stdlib only (for button icons)."""
    import struct
    import zlib

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload)))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    rows = []
    for y in range(size):
        rows.append(b"\x00")
        for x in range(size):
            bright = (x + y) % 2 == 0
            rows.append(bytes((0x30, 0x60, 0xa8) if bright else (0xf4, 0xf4, 0xf4)))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


class Showcase:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("tkwx Showcase")
        self.root.geometry("980x680")
        self.root.minsize(760, 520)
        self.event_log_lines = []
        self.build_menu()
        self.build_statusbar()
        self.build_notebook()
        self.root.bind("<Escape>", lambda event: self.root.destroy())
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

    # ------------------------------------------------------------------ shell

    def build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar)
        file_menu.add_command(label="New", accelerator="Ctrl+N", command=self.say_hello)
        file_menu.add_command(label="Open...", command=self.open_file)
        file_menu.add_command(label="Save As...", command=self.save_file)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", accelerator="Esc", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        demo_menu = tk.Menu(menubar)
        demo_menu.add_checkbutton(label="Autosave", command=lambda: self.log("menu: checkbutton"))
        demo_menu.add_radiobutton(label="Compact", command=lambda: self.log("menu: radiobutton"))
        demo_menu.add_radiobutton(label="Comfortable", command=lambda: self.log("menu: radiobutton"))
        demo_menu.add_separator()
        demo_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Demos", menu=demo_menu)

        self.root.configure(menu=menubar)
        self.root.bind("<Control-n>", lambda event: self.say_hello())

        self.context_menu = tk.Menu(self.root)
        self.context_menu.add_command(label="Cut", command=lambda: self.log("context: Cut"))
        self.context_menu.add_command(label="Copy", command=lambda: self.log("context: Copy"))
        self.context_menu.add_command(label="Paste", command=lambda: self.log("context: Paste"))
        self.root.bind("<Button-3>", self.show_context_menu)

    def build_statusbar(self) -> None:
        self.statusbar = tk.StatusBar(self.root)
        self.statusbar.pack(side="bottom", fill="x")
        self.statusbar.fields(2)
        self.statusbar.widths((-3, -1))
        self.statusbar.set("Ready - right-click anywhere for the context menu")
        self.tick_clock()

    def tick_clock(self) -> None:
        import time

        if not self.root.winfo_exists():
            return
        self.statusbar.set(time.strftime("%H:%M:%S"), 1)
        self.root.after(1000, self.tick_clock)

    def build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True)
        self.tab_buttons()
        self.tab_entry_text()
        self.tab_choices()
        self.tab_lists()
        self.tab_canvas()
        self.tab_layout()
        self.tab_dialogs()
        self.tab_variables_fonts()
        self.tab_markdown()
        self.tab_webview()
        self.tab_spreadsheet()
        self.notebook.bind("<<NotebookTabChanged>>",
                           lambda event: self.log("notebook: tab changed"))

    # ------------------------------------------------------------------- tabs

    def tab_buttons(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Buttons")

        group = tk.LabelFrame(page, text="Frame bd / relief")
        group.pack(fill="x", padx=12, pady=6)
        inner = tk.Frame(group, bd=1, relief="solid")
        inner.pack(side="left", padx=8, pady=8)
        tk.Label(inner, text="solid").pack(padx=14, pady=14)
        for relief in ("raised", "sunken"):
            box = tk.Frame(group, bd=2, relief=relief)
            box.pack(side="left", padx=8, pady=8)
            tk.Label(box, text=relief).pack(padx=14, pady=14)

        group = tk.LabelFrame(page, text="Label / Message")
        group.pack(fill="x", padx=12, pady=6)
        tk.Label(group, text="Big label", font=("Arial", 16, "bold"),
                 fg="#204060").pack(side="left", padx=8)
        tk.Message(group, text="A Message widget wraps long text automatically: "
                               "the quick brown fox jumps over the lazy dog.",
                   width=280, justify="left").pack(side="left", padx=8)

        group = tk.LabelFrame(page, text="Buttons")
        group.pack(fill="x", padx=12, pady=8)
        tk.Button(group, text="Ordinary button", command=self.say_hello).pack(side="left", padx=6)
        tk.Button(group, text="Disabled", state="disabled").pack(side="left", padx=6)
        tk.Button(group, text="With image", image=showcase_image(),
                  command=lambda: self.log("button: image clicked")).pack(side="left", padx=6)

        group = tk.LabelFrame(page, text="ttk equivalents")
        group.pack(fill="x", padx=12, pady=6)
        ttk.Label(group, text="ttk.Label").pack(side="left", padx=6)
        ttk.Button(group, text="ttk.Button", command=self.say_hello).pack(side="left", padx=6)
        ttk.Checkbutton(group, text="ttk.Checkbutton").pack(side="left", padx=6)

        group = tk.LabelFrame(page, text="Separators")
        group.pack(fill="x", padx=12, pady=8)
        tk.Separator(group, orient="horizontal").pack(fill="x", pady=2)
        row = tk.Frame(group)
        row.pack(fill="x")
        tk.Label(row, text="left").pack(side="left")
        tk.Separator(row, orient="vertical").pack(side="left", fill="y", padx=8)
        tk.Label(row, text="right").pack(side="left")

    def tab_entry_text(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Entry & Text")

        group = tk.LabelFrame(page, text="Entry")
        group.pack(fill="x", padx=12, pady=8)
        tk.Label(group, text="Name:").pack(side="left", padx=4)
        self.name_var = tk.StringVar(value="Jane Doe")
        entry = tk.Entry(group, textvariable=self.name_var)
        entry.pack(side="left", padx=4, fill="x", expand=True)
        tk.Button(group, text="Read it", command=lambda: self.log(f"entry: {entry.get()!r}")
                  ).pack(side="left", padx=4)
        secret = tk.Entry(group, show="*")
        secret.insert(0, "hunter2")
        secret.pack(side="left", padx=4)

        group = tk.LabelFrame(page, text="Text")
        group.pack(fill="both", expand=True, padx=12, pady=8)
        text = tk.Text(group, width=60, height=7, wrap="word")
        text.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(group, orient="vertical")
        sb.pack(side="left", fill="y")
        text.insert("1.0", "A Text widget with several lines.\n"
                           "Use select_range / mark_set / yview just like Tk.\n" * 6)
        tk.Button(page, text="Append a line",
                  command=lambda: text.insert("end", f"line {text.index('end').split('.')[0]}\n")
                  ).pack(pady=4)

        group = tk.LabelFrame(page, text="Spinbox / Combobox / Scale / Progressbar")
        group.pack(fill="x", padx=12, pady=8)
        spin = tk.Spinbox(group, from_=0, to=10)
        spin.pack(side="left", padx=6)
        combo = tk.Combobox(group, values=["Standard", "Pro", "Enterprise"], state="readonly")
        combo.current_set(0)
        combo.pack(side="left", padx=6)
        scale = tk.Scale(group, from_=0, to=100, orient="horizontal", length=180)
        scale.set(30)
        scale.pack(side="left", padx=6)
        bar = tk.Progressbar(group, maximum=100, value=40)
        bar.pack(side="left", padx=6, fill="x", expand=True)
        tk.Button(group, text="+10", command=lambda: bar.step(10)).pack(side="left")
        pulse = tk.Progressbar(group, mode="indeterminate")
        pulse.pack(fill="x", padx=12, pady=(0, 8))

    def tab_choices(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Choices")

        group = tk.LabelFrame(page, text="Checkbutton / Radiobutton")
        group.pack(fill="x", padx=12, pady=8)
        flag = tk.BooleanVar(value=True)
        tk.Checkbutton(group, text="Enable feature", variable=flag,
                       command=lambda: self.log(f"checkbutton: {flag.get()}")).pack(side="left", padx=6)
        size_var = tk.IntVar(value=2)
        for value, label in ((1, "Small"), (2, "Medium"), (3, "Large")):
            tk.Radiobutton(group, text=label, value=value, variable=size_var,
                           command=lambda: self.log(f"radiobutton: {size_var.get()}")).pack(side="left", padx=4)

        group = tk.LabelFrame(page, text="OptionMenu / Menubutton")
        group.pack(fill="x", padx=12, pady=8)
        choice_var = tk.StringVar(value="red")
        option = tk.OptionMenu(group, choice_var, "red", "green", "blue")
        option.pack(side="left", padx=6)
        tk.Label(group, textvariable=choice_var).pack(side="left", padx=6)
        menubutton = tk.Menubutton(group, text="Popup choices", relief="raised")
        popup = tk.Menu(menubutton)
        popup.add_command(label="One", command=lambda: self.log("menubutton: One"))
        popup.add_command(label="Two", command=lambda: self.log("menubutton: Two"))
        menubutton.configure(menu=popup)
        menubutton.pack(side="left", padx=6)

        group = tk.LabelFrame(page, text="DatePicker / TimePicker")
        group.pack(fill="x", padx=12, pady=8)
        date_var = tk.StringVar(value="2025-06-15")
        time_var = tk.StringVar(value="13:45:00")
        tk.Label(group, text="Date:").pack(side="left", padx=4)
        tk.DatePicker(group, textvariable=date_var).pack(side="left", padx=4)
        tk.Label(group, text="Time:").pack(side="left", padx=4)
        tk.TimePicker(group, textvariable=time_var).pack(side="left", padx=4)
        tk.Button(group, text="Read",
                  command=lambda: self.log(f"picker: {date_var.get()} {time_var.get()}")
                  ).pack(side="left", padx=4)

        group = tk.LabelFrame(page, text="Scale + live label (variable binding)")
        group.pack(fill="x", padx=12, pady=8)
        live = tk.IntVar(value=50)
        tk.Scale(group, from_=0, to=100, orient="horizontal", length=300,
                 variable=live).pack(side="left", fill="x", expand=True, padx=6)
        tk.Label(group, textvariable=live, width=4).pack(side="left")

    def tab_lists(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Lists & Trees")

        group = tk.LabelFrame(page, text="Listbox (extended selection)")
        group.pack(fill="x", padx=12, pady=6)
        box = tk.Listbox(group, selectmode="extended", height=4)
        box.pack(side="left", fill="both", expand=True)
        for item in ("alpha", "beta", "gamma", "delta", "epsilon"):
            box.insert("end", item)
        box.bind("<<ListboxSelect>>",
                 lambda event: self.log(f"listbox: {box.curselection()}"))

        group = tk.LabelFrame(page, text="ListView (multi-column)")
        group.pack(fill="both", expand=True, padx=12, pady=6)
        table = tk.ListView(group)
        table.configure_column(0, text="File", width=160)
        table.configure_column(1, text="Size", width=80)
        table.configure_column(2, text="Modified", width=120)
        table.pack(fill="both", expand=True)
        for name, size, modified in (("report.pdf", "220 KB", "today"),
                                     ("data.csv", "1.1 MB", "yesterday"),
                                     ("notes.txt", "4 KB", "2 days ago")):
            table.insert(text=name, values=(size, modified))

        group = tk.LabelFrame(page, text="Treeview (tree and columns)")
        group.pack(fill="both", expand=True, padx=12, pady=6)
        tree = ttk.Treeview(group, columns=("detail", "state"), show="tree headings")
        tree.heading("detail", text="Detail")
        tree.heading("state", text="State")
        tree.pack(fill="both", expand=True)
        root_item = tree.insert("", "end", text="project", open=True)
        tree.insert(root_item, "end", text="src", open=True)
        tree.insert(root_item, "end", text="docs")
        row = tree.insert("", "end", text="1", values=("widget.py", "active"))
        tree.bind("<<TreeviewSelect>>",
                  lambda event: self.log(f"tree: {tree.selection()}"))

    def tab_canvas(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Canvas")

        toolbar = tk.Frame(page)
        toolbar.pack(fill="x", padx=12, pady=6)
        canvas = tk.Canvas(page, bg="white", bd=1, relief="solid", height=360)
        canvas.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        canvas.create_rectangle(20, 20, 140, 90, fill="#cfe3ff", outline="#204060", width=2)
        canvas.create_oval(160, 20, 260, 90, outline="#204060", width=2)
        canvas.create_polygon(280, 90, 330, 20, 380, 90, fill="#ffe0b3", outline="#806020")
        canvas.create_line(20, 120, 380, 160, width=3, fill="#c04040")
        canvas.create_arc(400, 20, 520, 120, start=20, extent=120, style="arc", width=2)
        canvas.create_text(560, 60, text="canvas text", font=("Arial", 12, "bold"), anchor="w")
        target = canvas.create_rectangle(560, 100, 680, 160, fill="#e0e0ff",
                                         outline="#4040c0", width=2)
        canvas.create_text(620, 130, text="drag me")

        def start_drag(event):
            canvas._drag_origin = (event.x, event.y)

        def do_drag(event):
            if hasattr(canvas, "_drag_origin"):
                dx = event.x - canvas._drag_origin[0]
                dy = event.y - canvas._drag_origin[1]
                canvas.move(target, dx, dy)
                canvas._drag_origin = (event.x, event.y)

        canvas.tag_bind(target, "<Button-1>", start_drag)
        canvas.tag_bind(target, "<B1-Motion>", do_drag)

        counter = {"n": 0}

        def add_shape():
            counter["n"] += 1
            x, y = random.randrange(40, 700), random.randrange(40, 320)
            color = random.choice(["#e07070", "#70c070", "#7070e0", "#e0c040"])
            canvas.create_oval(x, y, x + 40, y + 40, fill=color, outline="")

        def clear_shapes():
            canvas.delete("all")

        tk.Button(toolbar, text="Add random oval", command=add_shape).pack(side="left", padx=4)
        tk.Button(toolbar, text="Clear", command=clear_shapes).pack(side="left", padx=4)

    def tab_layout(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Layout")

        group = tk.LabelFrame(page, text="PanedWindow (drag the divider)")
        group.pack(fill="both", expand=True, padx=12, pady=8)
        paned = tk.PanedWindow(group, orient="horizontal")
        paned.pack(fill="both", expand=True)
        left = tk.Frame(paned, bg="#f0f4ff")
        right = tk.Frame(paned, bg="#fff4f0")
        tk.Label(left, text="left pane", bg="#f0f4ff").pack(expand=True)
        tk.Label(right, text="right pane", bg="#fff4f0").pack(expand=True)
        paned.add(left, weight=1)
        paned.add(right, weight=2)

        group = tk.LabelFrame(page, text="grid with weights + sticky")
        group.pack(fill="x", padx=12, pady=8)
        grid_frame = tk.Frame(group)
        grid_frame.pack(fill="x")
        for label, row, col in (("row 0 col 0", 0, 0), ("col 1", 0, 1),
                                ("row 1", 1, 0), ("spanning", 1, 1)):
            item = tk.Frame(grid_frame, bd=1, relief="solid")
            item.grid(row=row, column=col, sticky="nsew", padx=3, pady=3,
                      columnspan=2 if label == "spanning" else 1)
            tk.Label(item, text=label).pack(padx=8, pady=8, expand=True)
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.columnconfigure(1, weight=1)

        group = tk.LabelFrame(page, text="pack mix (side / fill / expand / padding)")
        group.pack(fill="x", padx=12, pady=8)
        tk.Label(group, text="top", bg="#e8ffe8").pack(side="top", fill="x", pady=2)
        tk.Label(group, text="left", bg="#ffe8e8").pack(side="left", fill="y", padx=2, ipadx=8, ipady=8)
        tk.Label(group, text="right", bg="#e8e8ff").pack(side="right", fill="y", padx=2, ipadx=8, ipady=8)
        tk.Label(group, text="fills the rest", bg="#ffffe0").pack(fill="both", expand=True)

    def tab_dialogs(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Dialogs")

        group = tk.LabelFrame(page, text="messagebox")
        group.pack(fill="x", padx=12, pady=8)
        tk.Button(group, text="showinfo", command=lambda: messagebox.showinfo(
            "Info", "An informational message.", parent=self.root)).pack(side="left", padx=4)
        tk.Button(group, text="showwarning", command=lambda: messagebox.showwarning(
            "Warning", "Something looks off.", parent=self.root)).pack(side="left", padx=4)
        tk.Button(group, text="showerror", command=lambda: messagebox.showerror(
            "Error", "That did not work.", parent=self.root)).pack(side="left", padx=4)
        tk.Button(group, text="askyesno", command=lambda: self.log(
            f"askyesno -> {messagebox.askyesno('Confirm', 'Continue?', parent=self.root)}")
            ).pack(side="left", padx=4)
        tk.Button(group, text="askokcancel", command=lambda: self.log(
            f"askokcancel -> {messagebox.askokcancel('Confirm', 'Proceed?', parent=self.root)}")
            ).pack(side="left", padx=4)
        tk.Button(group, text="askretrycancel", command=lambda: self.log(
            f"askretrycancel -> {messagebox.askretrycancel('Retry?', 'Try again?', parent=self.root)}")
            ).pack(side="left", padx=4)
        tk.Button(group, text="askyesnocancel", command=lambda: self.log(
            f"askyesnocancel -> {messagebox.askyesnocancel('Three-way', 'Pick one?', parent=self.root)}")
            ).pack(side="left", padx=4)

        group = tk.LabelFrame(page, text="filedialog & colorchooser")
        group.pack(fill="x", padx=12, pady=8)
        tk.Button(group, text="Open file...", command=self.open_file).pack(side="left", padx=4)
        tk.Button(group, text="Save as...", command=self.save_file).pack(side="left", padx=4)
        tk.Button(group, text="Pick directory...", command=lambda: self.log(
            f"askdirectory -> {filedialog.askdirectory(parent=self.root)}")).pack(side="left", padx=4)
        tk.Button(group, text="Pick color...", command=lambda: self.log(
            f"askcolor -> {colorchooser.askcolor(parent=self.root)}")).pack(side="left", padx=4)
        tk.Button(group, text="Pick font...", command=lambda: self.log(
            f"askfont -> {fontchooser.askfont(parent=self.root, title='Pick a font')}")).pack(side="left", padx=4)

        group = tk.LabelFrame(page, text="Events & timers")
        group.pack(fill="x", padx=12, pady=8)
        tk.Label(group, text="Type here (key events are logged):").pack(side="left", padx=4)
        typing = tk.Entry(group)
        typing.pack(side="left", padx=4, fill="x", expand=True)
        typing.bind("<Key>", lambda event: self.log(f"key: {event.keysym}"))
        tk.Button(page, text="Log a timer tick in 1.5s",
                  command=lambda: self.root.after(1500, lambda: self.log("timer: fired"))
                  ).pack(pady=4)

    def tab_variables_fonts(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Vars & Fonts")

        group = tk.LabelFrame(page, text="Variables (DoubleVar binding)")
        group.pack(fill="x", padx=12, pady=8)
        tk.Label(group, text="Scale value:").pack(side="left", padx=(12, 4))
        slider = tk.Scale(group, from_=0, to=100, resolution=0.5, length=280,
                          orient="horizontal", variable=tk.DoubleVar(value=50))
        slider.set(50)
        slider.pack(side="left", padx=4)
        readout = tk.Label(group, text="0")
        readout.pack(side="left", padx=12)
        slider.configure(command=lambda value: readout.configure(
            text=f"{float(value):.1f} (resolution 0.5)"))

        group = tk.LabelFrame(page, text="Font objects (Font / nametofont / families)")
        group.pack(fill="x", padx=12, pady=8)
        font_state = {"family": "Arial", "size": 14, "bold": True}
        sample = tk.Label(group, text="The quick brown fox 0123",
                          font=("Arial", 14, "bold"))
        sample.pack(side="top", pady=(4, 8))

        def apply_font() -> None:
            sample.configure(font=(font_state["family"], font_state["size"], "bold"))

        def set_size(delta: int) -> None:
            font_state["size"] = max(8, min(40, font_state["size"] + delta))
            apply_font()

        tk.Button(group, text="A-", command=lambda: set_size(-2)).pack(side="left", padx=4)
        tk.Button(group, text="A+", command=lambda: set_size(+2)).pack(side="left", padx=4)
        family_box = ttk.Combobox(group, values=sorted(families()), state="readonly", width=24)
        family_box.set("Arial")
        family_box.pack(side="left", padx=12)

        def pick_family(event=None) -> None:
            font_state["family"] = family_box.get()
            apply_font()
            self.log(f"font family -> {family_box.get()}")

        family_box.bind("<<ComboboxSelected>>", pick_family)
        default_name = tk.Label(group, text="nametofont('TkDefaultFont') -> "
                                            f"{nametofont('TkDefaultFont').actual()['family']}")
        default_name.pack(side="left", padx=12)

        group = tk.LabelFrame(page, text="Toplevel windows")
        group.pack(fill="x", padx=12, pady=8)
        tk.Label(group, text="Secondary windows:").pack(side="left", padx=(12, 8))
        tk.Button(group, text="Open tool window...", command=self.open_tool_window
                  ).pack(side="left", padx=4)
        tk.Button(group, text="Open widget gallery...", command=self.open_gallery_window
                  ).pack(side="left", padx=4)

    def open_tool_window(self) -> None:
        if getattr(self, "_tool_window", None) is not None and self._tool_window.winfo_exists():
            self._tool_window.lift()
            return
        win = tk.Toplevel(self.root)
        win.title("Tool window")
        win.geometry("340x150")
        tk.Label(win, text="A secondary Toplevel window.").pack(pady=(16, 4))
        clicks = {"n": 0}

        def bump() -> None:
            clicks["n"] += 1
            plural = "s" if clicks["n"] != 1 else ""
            counter.configure(text=f"Clicked {clicks['n']} time{plural}")

        tk.Button(win, text="Count a click", command=bump).pack(pady=4)
        counter = tk.Label(win, text="Clicked 0 times")
        counter.pack(pady=4)
        tk.Button(win, text="Close", command=win.destroy).pack(pady=4)
        self._tool_window = win

    def open_gallery_window(self) -> None:
        if getattr(self, "_gallery_window", None) is not None and self._gallery_window.winfo_exists():
            self._gallery_window.lift()
            return
        win = tk.Toplevel(self.root)
        win.title("Widget gallery")
        win.geometry("640x520")

        header = tk.Frame(win)
        header.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(header, text="Widget gallery", font=("Arial", 14, "bold")).pack(side="left")
        tk.Button(header, text="Close", command=win.destroy).pack(side="right")

        form = tk.LabelFrame(win, text="Details")
        form.pack(fill="x", padx=12, pady=4)
        tk.Label(form, text="Name:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        name_entry = tk.Entry(form)
        name_entry.grid(row=0, column=1, padx=6, pady=4)
        tk.Label(form, text="Colour:").grid(row=0, column=2, sticky="w", padx=6)
        colour_box = ttk.Combobox(form, values=["Red", "Green", "Blue"],
                                  state="readonly", width=12)
        colour_box.current(0)
        colour_box.grid(row=0, column=3, padx=6, pady=4)
        tk.Label(form, text="Qty:").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        qty_spin = tk.Spinbox(form, from_=1, to=99, width=6)
        qty_spin.grid(row=1, column=1, sticky="w", padx=6, pady=4)
        express = tk.BooleanVar(value=False)
        tk.Checkbutton(form, text="Express", variable=express).grid(
            row=1, column=2, columnspan=2, sticky="w", padx=6)

        ship = tk.LabelFrame(win, text="Shipping")
        ship.pack(fill="x", padx=12, pady=4)
        ship_var = tk.StringVar(value="ground")
        for label, value in (("Ground", "ground"), ("Air", "air"), ("Sea", "sea")):
            tk.Radiobutton(ship, text=label, value=value, variable=ship_var,
                           command=lambda v=value: self.log(f"shipping -> {v}")
                           ).pack(side="left", padx=8)

        middle = tk.Frame(win)
        middle.pack(fill="both", expand=True, padx=12, pady=4)
        list_frame = tk.Frame(middle)
        list_frame.pack(side="left", fill="both", expand=True)
        tk.Label(list_frame, text="Cart items:").pack(anchor="w")
        cart = tk.Listbox(list_frame, height=6)
        cart.pack(fill="both", expand=True)
        for item in ("Widget A", "Widget B", "Gadget C"):
            cart.insert("end", item)

        side_frame = tk.LabelFrame(middle, text="Preview")
        side_frame.pack(side="right", fill="y", padx=(8, 0))
        preview = tk.Canvas(side_frame, width=170, height=90, bg="#f4f4f4")
        preview.pack(padx=6, pady=6)
        preview.create_rectangle(10, 10, 90, 60, fill="#7fb2e5", outline="")
        preview.create_oval(100, 20, 160, 60, fill="#e5c07f", outline="")
        progress = ttk.Progressbar(side_frame, maximum=100, value=40)
        progress.pack(padx=6, pady=(0, 6))

        actions = tk.Frame(win)
        actions.pack(fill="x", padx=12, pady=(4, 10))
        tk.Button(actions, text="Add item", command=lambda: (
            cart.insert("end", name_entry.get() or "Item"),
            self.log("gallery: item added"))).pack(side="left")
        tk.Button(actions, text="Clear", command=lambda: (
            cart.delete(0, "end"), self.log("gallery: cart cleared"))).pack(side="left", padx=6)
        tk.Label(actions, text="Opacity:").pack(side="left", padx=(12, 4))
        opacity = tk.Scale(actions, from_=0, to=100, orient="horizontal", length=140)
        opacity.set(80)
        opacity.pack(side="left")
        self._gallery_window = win

    def tab_markdown(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Markdown")
        viewer = MarkdownView(page)
        viewer.pack(fill="both", expand=True, padx=12, pady=8)
        viewer.set_markdown(
            "# MarkdownView\n\n"
            "Renders **bold**, *italic* and `code` with styled headings, lists,\n"
            "quotes, rules and links - no extra dependencies.\n\n"
            "## Lists\n\n"
            "- alpha\n- beta\n- gamma\n\n"
            "1. first\n2. second\n\n"
            "> blockquoted text\n\n"
            "---\n\n"
            "```python\nprint('fenced code')\n```\n\n"
            "See the [framework docs](https://example.com/docs) for details.\n"
        )

    def tab_webview(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="WebView")
        bar = tk.Frame(page)
        bar.pack(fill="x", padx=12, pady=(8, 0))
        url_entry = tk.Entry(bar)
        url_entry.pack(side="left", fill="x", expand=True)
        url_entry.insert(0, "https://example.com")
        browser = WebView(page)
        browser.pack(fill="both", expand=True, padx=12, pady=8)
        tk.Button(bar, text="Go", command=lambda: browser.load_url(
            url_entry.get().strip())).pack(side="left", padx=4)
        tk.Button(bar, text="Back", command=browser.back).pack(side="left", padx=2)
        tk.Button(bar, text="Forward", command=browser.forward).pack(side="left", padx=2)
        tk.Button(bar, text="Run script", command=lambda: browser.execute_script(
            "document.body.style.background = '#f6f9ff'")).pack(side="left", padx=2)
        browser.load_html("<h2 style='font-family:sans-serif'>Embedded HTML</h2>"
                          "<p style='font-family:sans-serif'>Use load_html / load_url / "
                          "execute_script.</p>")
        for sequence in ("<<Loaded>>", "<<Navigating>>", "<<Error>>"):
            browser.bind(sequence,
                         (lambda seq: lambda event: self.log(f"webview: {seq}"))(sequence))

    def tab_spreadsheet(self) -> None:
        page = tk.Frame(self.notebook)
        self.notebook.add(page, text="Spreadsheet")
        bar = tk.Frame(page)
        bar.pack(fill="x", padx=12, pady=(8, 0))
        sheet = Spreadsheet(page, rows=12, cols=6)
        sheet.pack(fill="both", expand=True, padx=12, pady=8)
        data = [
            ["Name", "Age", "City", "Score"],
            ["John", 25, "Berlin", 88],
            ["Sara", 31, "Madrid", 92],
            ["Wei", 28, "Beijing", 79],
        ]
        for row, record in enumerate(data):
            for col, value in enumerate(record):
                sheet.set_cell(row, col, value)
        sheet.autosize_columns()
        tk.Button(bar, text="Sort by col 0",
                  command=lambda: sheet.sort_by_column(0)).pack(side="left", padx=4)
        tk.Button(bar, text="Insert row",
                  command=lambda: sheet.insert_row(1)).pack(side="left", padx=4)
        tk.Button(bar, text="Save CSV...",
                  command=lambda: self._save_spreadsheet(sheet)).pack(side="left", padx=4)

    # -------------------------------------------------------------- utilities

    def _save_spreadsheet(self, sheet) -> None:
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")],
                                            parent=self.root)
        if path:
            sheet.save_csv(path)
            self.log(f"spreadsheet: saved {path}")

    def show_context_menu(self, event) -> None:
        self.context_menu.post(event.x_root, event.y_root)

    def say_hello(self) -> None:
        self.log(f"hello, {self.name_var.get() if hasattr(self, 'name_var') else 'world'}")

    def show_about(self) -> None:
        messagebox.showinfo("About tkwx Showcase",
                            "tkwx - a Tkinter-compatible layer over wxPython.\n"
                            "Every widget in the framework is on display here.",
                            parent=self.root)

    def open_file(self) -> None:
        self.log(f"askopenfilename -> {filedialog.askopenfilename(parent=self.root)}")

    def save_file(self) -> None:
        self.log(f"asksaveasfilename -> "
                 f"{filedialog.asksaveasfilename(defaultextension='.txt', parent=self.root)}")

    def log(self, message: str) -> None:
        self.event_log_lines.append(message)
        self.statusbar.set("last: " + message[-90:])


def showcase_image():
    from framework.tkinter.images import PhotoImage
    if not hasattr(showcase_image, "_cached"):
        source = PhotoImage(data=_checker_png())
        showcase_image._cached = source.zoom(8, 8)
    return showcase_image._cached


def main() -> None:
    app = Showcase()
    app.log("showcase ready")
    app.root.mainloop()


if __name__ == "__main__":
    main()
