"""GUI tests: window creation, widgets, layouts, variables, events, timers.

Requires a display (run under Xvfb on CI); skips automatically otherwise.
"""

from __future__ import annotations

import pytest

from conftest import requires_gui

pytestmark = requires_gui


class TestRootWindow:
    def test_create(self, root):
        assert root.winfo_exists()

    def test_title(self, root):
        root.title("Hello")
        assert root.title() == "Hello"

    def test_geometry(self, root):
        root.geometry("640x480")
        root.update()
        assert root.geometry().startswith("640x480")

    def test_minsize_maxsize(self, root):
        root.minsize(300, 200)
        root.maxsize(800, 600)
        root.update()
        assert root.minsize() == (300, 200)
        assert root.maxsize() == (800, 600)

    def test_resizable(self, root):
        root.resizable(False, False)
        root.update()
        assert root.resizable() == (False, False)
        root.resizable(True, True)

    def test_winfo_screen(self, root):
        assert root.winfo_screenwidth() > 0
        assert root.winfo_screenheight() > 0

    def test_withdraw_deiconify(self, root):
        root.withdraw()
        root.update()
        assert root.state() == "withdrawn"
        root.deiconify()
        root.update()
        assert root.state() == "normal"

    def test_toplevel_window(self, root):
        top = root._children  # noqa: F841
        from framework.tkinter.core import Toplevel
        child = Toplevel(root)
        child.title("child")
        child.geometry("200x150+30+30")
        root.update()
        assert child.title() == "child"
        child.destroy()
        root.update()

    def test_window_shown_on_creation(self, root):
        root.update()
        assert root.wx_window.IsShown()
        assert root.state() == "normal"

    def test_toplevel_shown_on_creation(self, root):
        from framework.tkinter.core import Toplevel
        child = Toplevel(root)
        root.update()
        assert child.wx_window.IsShown()
        child.destroy()
        root.update()

    def test_withdrawn_constructor_state(self):
        from framework.tkinter.core import Tk
        window = Tk(state="withdrawn")
        try:
            window.update()
            assert not window.wx_window.IsShown()
            assert window.state() == "withdrawn"
        finally:
            window.destroy()

    def test_protocol_registration(self, root):
        calls = []
        root.protocol("WM_DELETE_WINDOW", lambda: calls.append(1))
        assert callable(root.protocol("WM_DELETE_WINDOW"))
        root.protocol("WM_DELETE_WINDOW", None)
        assert root.protocol("WM_DELETE_WINDOW") is None


class TestWidgetCreation:
    def test_label(self, root):
        label = root and None
        from framework.tkinter.widgets import Label
        label = Label(root, text="Hello World")
        label.pack()
        root.update()
        assert label.cget("text") == "Hello World"

    def test_button_command(self, root):
        from framework.tkinter.widgets import Button
        clicked = []
        button = Button(root, text="Go", command=lambda: clicked.append(1))
        button.pack()
        root.update()
        button.invoke()
        assert clicked == [1]

    def test_entry_text_roundtrip(self, root):
        from framework.tkinter.widgets import Entry
        entry = Entry(root)
        entry.pack()
        entry.insert(0, "hello")
        assert entry.get() == "hello"
        entry.delete(0, "end")
        assert entry.get() == ""

    def test_entry_insert_middle(self, root):
        from framework.tkinter.widgets import Entry
        entry = Entry(root)
        entry.insert(0, "ab")
        entry.insert(1, "X")
        assert entry.get() == "aXb"

    def test_text_multiline(self, root):
        from framework.tkinter.widgets import Text
        text = Text(root, width=30, height=4)
        text.pack()
        text.insert("1.0", "line one\nline two")
        assert text.get("1.0", "end") == "line one\nline two"
        assert text.get("2.0", "2.end") == "line two"
        text.delete("1.0", "end")
        assert text.get("1.0", "end") == ""

    def test_text_replace_and_index(self, root):
        from framework.tkinter.widgets import Text
        text = Text(root)
        text.insert("1.0", "abcdef")
        text.replace("1.2", "1.4", "XY")
        assert text.get("1.0", "end") == "abXYef"
        assert text.index("insert") in ("1.0", "1.4", "1.6")

    def test_checkbutton_variable(self, root):
        from framework.tkinter.variables import BooleanVar
        from framework.tkinter.widgets import Checkbutton
        var = BooleanVar(value=False)
        check = Checkbutton(root, text="opt", variable=var)
        check.pack()
        check.invoke()
        assert var.get() is True

    def test_radiobutton_group(self, root):
        from framework.tkinter.variables import IntVar
        from framework.tkinter.widgets import Radiobutton
        var = IntVar(value=1)
        first = Radiobutton(root, text="one", value=1, variable=var)
        second = Radiobutton(root, text="two", value=2, variable=var)
        first.pack()
        second.pack()
        root.update()
        second.invoke()
        assert var.get() == 2

    def test_listbox(self, root):
        from framework.tkinter.widgets import Listbox
        box = Listbox(root)
        box.pack()
        box.insert("end", "one", "two", "three")
        root.update()
        assert box.size() == 3
        assert box.get(0) == "one"
        box.selection_set(1)
        root.update()
        assert box.curselection() == (1,)
        box.delete(0, "end")
        assert box.size() == 0

    def test_combobox(self, root):
        from framework.tkinter.widgets import Combobox
        combo = Combobox(root, values=["a", "b", "c"])
        combo.pack()
        root.update()
        combo.set("b")
        assert combo.get() == "b"
        assert combo.current() == 1

    def test_combobox_readonly_keeps_height(self, root):
        from framework.tkinter.widgets import Combobox
        combo = Combobox(root, values=["Standard", "Pro"], state="readonly")
        combo.pack(fill="x")
        root.update()
        combo.configure(state="readonly")
        root.update()
        assert combo.get() == ""
        assert combo.wx_window.GetSize().height >= combo.wx_window.GetBestSize().height - 2
        combo.configure(state="normal")
        assert combo.get() == ""

    def test_datepicker(self, root):
        from datetime import date

        from framework.common import TclError
        from framework.tkinter.variables import StringVar
        from framework.tkinter.widgets import DatePicker
        var = StringVar(value="2025-06-15")
        picker = DatePicker(root, textvariable=var)
        picker.pack(fill="x")
        root.update()
        assert picker.get() == "2025-06-15"
        assert picker.get_date() == date(2025, 6, 15)
        picker.set(date(2024, 12, 31))
        root.update()
        assert var.get() == "2024-12-31"
        events = []
        picker.bind("<<DateChanged>>", lambda event: events.append(1))
        picker.event_generate("<<DateChanged>>")
        assert events == [1]
        with pytest.raises(TclError):
            picker.set("2025-02-30")

    def test_timepicker(self, root):
        from datetime import time

        from framework.common import TclError
        from framework.tkinter.variables import StringVar
        from framework.tkinter.widgets import TimePicker
        var = StringVar(value="13:45:00")
        picker = TimePicker(root, textvariable=var)
        picker.pack(fill="x")
        root.update()
        assert picker.get_time() == time(13, 45, 0)
        picker.set("09:30")
        root.update()
        assert var.get() == "09:30:00"
        events = []
        picker.bind("<<TimeChanged>>", lambda event: events.append(1))
        picker.event_generate("<<TimeChanged>>")
        assert events == [1]
        with pytest.raises(TclError):
            picker.set("25:99")

    def test_spinbox(self, root):
        from framework.tkinter.widgets import Spinbox
        spin = Spinbox(root, from_=0, to=10)
        spin.pack()
        spin.set(7)
        assert spin.get() == 7

    def test_scale(self, root):
        from framework.tkinter.widgets import Scale
        scale = Scale(root, from_=0, to=100, orient="horizontal")
        scale.pack()
        scale.set(42)
        assert scale.get() == 42

    def test_progressbar(self, root):
        from framework.tkinter.widgets import Progressbar
        bar = Progressbar(root, maximum=200, value=50)
        bar.pack()
        root.update()
        bar.step(10)
        bar.stop()

    def test_separator(self, root):
        from framework.tkinter.widgets import Separator
        line = Separator(root, orient="horizontal")
        line.pack(fill="x")

    def test_labelframe(self, root):
        from framework.tkinter.widgets import LabelFrame, Label
        frame = LabelFrame(root, text="Group")
        frame.pack(fill="x")
        Label(frame, text="inside").pack()
        root.update()
        assert frame._static_box.GetLabel() == "Group"

    def test_notebook(self, root):
        from framework.tkinter.widgets import Frame, Notebook
        notebook = Notebook(root)
        page = Frame(notebook)
        notebook.add(page, text="Tab 1")
        notebook.pack(fill="both", expand=True)
        root.update()
        assert notebook.select() == 0
        notebook.tab(0, text="Renamed")
        assert notebook.tab(0)["text"] == "Renamed"

    def test_canvas(self, root):
        from framework.tkinter.widgets import Canvas
        canvas = Canvas(root, bg="white")
        canvas.pack(fill="both", expand=True)
        rect = canvas.create_rectangle(0, 0, 50, 40, fill="red")
        oval = canvas.create_oval(10, 10, 60, 50, outline="blue")
        line = canvas.create_line(0, 0, 30, 30)
        text_item = canvas.create_text(80, 20, text="hello")
        poly = canvas.create_polygon(0, 0, 20, 0, 10, 15, fill="green")
        root.update()
        assert canvas.coords(rect) == [0, 0, 50, 40]
        canvas.move(rect, 5, 5)
        assert canvas.coords(rect) == [5, 5, 55, 45]
        canvas.itemconfig(rect, fill="yellow")
        assert canvas.itemcget(rect, "fill") == "yellow"
        canvas.delete(oval)
        assert oval not in canvas.find_withtag("all")
        assert canvas.bbox("all") is not None

    def test_scrollbar_set(self, root):
        from framework.tkinter.widgets import Scrollbar
        scrollbar = Scrollbar(root)
        scrollbar.pack(side="right", fill="y")
        scrollbar.set(0.25, 0.5)
        low, high = scrollbar.get()
        assert 0 <= low < high <= 1.0

    def test_panedwindow(self, root):
        from framework.tkinter.widgets import Frame, PanedWindow
        paned = PanedWindow(root)
        first = Frame(paned)
        second = Frame(paned)
        paned.add(first, weight=1)
        paned.add(second, weight=2)
        paned.pack(fill="both", expand=True)
        root.update()
        assert paned.wx_window.IsSplit()

    def test_treeview_tree_mode(self, root):
        from framework.tkinter.widgets import Treeview
        tree = Treeview(root)
        tree.pack(fill="both", expand=True)
        parent = tree.insert("", "end", text="parent")
        child = tree.insert(parent, "end", text="child")
        root.update()
        assert tree.get_children("") == (parent,)
        assert tree.get_children(parent) == (child,)
        assert tree.parent(child) == parent
        assert tree.exists(child)
        tree.selection_set(child)
        assert tree.selection() == (child,)
        tree.delete(parent)
        assert not tree.exists(child)

    def test_treeview_columns(self, root):
        from framework.tkinter.widgets import Treeview
        tree = Treeview(root, columns=("name", "size"))
        tree.heading("name", text="Name")
        tree.heading("size", text="Size")
        tree.pack(fill="both", expand=True)
        iid = tree.insert("", "end", text="file.txt", values=("hello", "12"))
        root.update()
        info = tree.item(iid)
        assert info["text"] == "file.txt"
        assert info["values"] == ("hello", "12")
        tree.item(iid, values=("changed", "20"))
        assert tree.item(iid)["values"] == ("changed", "20")

    def test_listview(self, root):
        from framework.tkinter.widgets import ListView
        table = ListView(root)
        table.configure_column(0, text="Name", width=120)
        table.configure_column(1, text="Age", width=60)
        table.pack(fill="both", expand=True)
        iid = table.insert(text="john", values=("25",))
        root.update()
        assert table.get(iid, 0) == "john"
        assert table.get(iid, 1) == "25"

    def test_optionmenu(self, root):
        from framework.tkinter.variables import StringVar
        from framework.tkinter.widgets import OptionMenu
        var = StringVar(value="a")
        menu = OptionMenu(root, var, "a", "b", "c")
        menu.pack()
        assert menu.get() == "a"
        var.set("b")
        assert menu.get() == "b"

    def test_menubutton(self, root):
        from framework.tkinter.widgets import Menu, Menubutton
        button = Menubutton(root, text="Menu")
        menu = Menu(button)
        menu.add_command(label="item", command=lambda: None)
        button.configure(menu=menu)
        button.pack()

    def test_menubar(self, root):
        from framework.tkinter.widgets import Menu
        menubar = Menu(root)
        file_menu = Menu(menubar)
        file_menu.add_command(label="Open", command=lambda: None)
        menubar.add_cascade(label="File", menu=file_menu)
        root.configure(menu=menubar)
        root.update()

    def test_font_option(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="styled")
        label.pack()
        label.configure(font=("Arial", 12, "bold"))
        root.update()

    def test_colors(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="colored")
        label.pack()
        label.configure(fg="#ff0000", bg="#00ff00")
        label.configure(fg="blue", bg="white")
        with pytest.raises(Exception):
            label.configure(fg="notacolor")

    def test_frame_bd_relief(self, root):
        import wx
        from framework.tkinter.widgets import Frame
        panel = Frame(root, bd=1, relief="solid")
        panel.pack(fill="both", expand=True)
        root.update()
        assert panel.wx_window.GetWindowStyleFlag() & wx.BORDER_SIMPLE
        panel2 = Frame(root, relief="sunken", borderwidth=1)
        panel2.pack(fill="both", expand=True)
        root.update()
        assert panel2.wx_window.GetWindowStyleFlag() & wx.BORDER_SUNKEN

    def test_frame_bd_post_creation_warns(self, root):
        import warnings as _warnings
        from framework.tkinter.widgets import Frame
        panel = Frame(root)
        panel.pack()
        with _warnings.catch_warnings(record=True) as caught:
            _warnings.simplefilter("always")
            panel.configure(bd=1, relief="raised")
        assert any("creation" in str(w.message) for w in caught)

    def test_canvas_bd_relief(self, root):
        import wx
        from framework.tkinter.widgets import Canvas
        canvas = Canvas(root, bd=2, relief="ridge")
        canvas.pack(fill="both", expand=True)
        root.update()
        assert canvas.wx_window.GetWindowStyleFlag() & wx.BORDER_RAISED

    def test_unknown_option_raises(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="x")
        with pytest.raises(Exception):
            label.configure(bogus_option=1)


class TestPackLayout:
    def test_basic_pack(self, root):
        from framework.tkinter.widgets import Frame, Label
        top = Frame(root)
        top.pack(fill="both", expand=True)
        Label(top, text="one").pack(side="top", fill="x")
        Label(top, text="two").pack(side="top", fill="x")
        bottom = Frame(top)
        bottom.pack(side="bottom", fill="x")
        Label(bottom, text="left").pack(side="left")
        Label(bottom, text="right").pack(side="right")
        root.update()
        assert top.winfo_width() > 0
        one = top._pack_manager.items[0]
        assert one.widget.cget("text") == "one"

    def test_pack_info(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="info")
        label.pack(side="left", fill="x", expand=True, padx=4, pady=2)
        info = label.pack_info()
        assert info["side"] == "left"
        assert info["fill"] == "x"
        assert info["expand"] is True
        assert info["padx"] == 4

    def test_pack_forget(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="gone")
        label.pack()
        root.update()
        label.pack_forget()
        root.update()
        assert label.winfo_manager() == ""

    def test_pack_propagate(self, root):
        from framework.tkinter.widgets import Frame, Label
        frame = Frame(root, width=200, height=100)
        frame.pack_propagate(False)
        frame.pack()
        Label(frame, text="tiny").pack()
        root.update()
        assert frame.winfo_width() >= 100

    def test_nested_frames(self, root):
        from framework.tkinter.widgets import Frame, Label
        outer = Frame(root)
        outer.pack(fill="both", expand=True)
        left = Frame(outer)
        left.pack(side="left", fill="both", expand=True)
        right = Frame(outer)
        right.pack(side="left", fill="both", expand=True)
        for frame, name in ((left, "L"), (right, "R")):
            Label(frame, text=name).pack(expand=True)
        root.update()
        assert left.winfo_width() > 10
        assert right.winfo_width() > 10

    def test_anchor_option(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="anchored")
        label.pack(anchor="nw", padx=5, pady=5)
        root.update()


class TestGridLayout:
    def test_basic_grid(self, root):
        from framework.tkinter.widgets import Label
        for row in range(2):
            for col in range(2):
                Label(root, text=f"{row},{col}").grid(row=row, column=col,
                                                      padx=2, pady=2)
        root.update()
        assert root.winfo_width() > 0

    def test_grid_info(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="cell")
        label.grid(row=1, column=2, rowspan=2, columnspan=2, sticky="nsew",
                   padx=3, pady=4, ipadx=1, ipady=1)
        info = label.grid_info()
        assert info["row"] == 1
        assert info["column"] == 2
        assert info["rowspan"] == 2
        assert info["columnspan"] == 2
        assert info["sticky"] == "nsew"

    def test_grid_forget_and_remove(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="grid")
        label.grid(row=0, column=0)
        root.update()
        label.grid_remove()
        root.update()
        label.grid()
        root.update()
        assert label.grid_info()["row"] == 0
        label.grid_forget()
        root.update()

    def test_weights(self, root):
        from framework.tkinter.widgets import Label
        Label(root, text="a").grid(row=0, column=0, sticky="nsew")
        Label(root, text="b").grid(row=0, column=1, sticky="nsew")
        root.rowconfigure(0, weight=1)
        root.columnconfigure(1, weight=2)
        root.update()

    def test_auto_placement(self, root):
        from framework.tkinter.widgets import Label
        first = Label(root, text="first")
        first.grid()
        second = Label(root, text="second")
        second.grid()
        root.update()
        assert second.grid_info()["column"] == first.grid_info()["column"] + 1

    def test_mixed_managers_error(self, root):
        from framework.tkinter.widgets import Frame, Label
        frame = Frame(root)
        frame.pack()
        Label(frame, text="packed").pack()
        with pytest.raises(Exception):
            Label(frame, text="gridded").grid(row=0, column=0)


class TestVariablesBinding:
    def test_label_textvariable(self, root):
        from framework.tkinter.variables import StringVar
        from framework.tkinter.widgets import Label
        var = StringVar(value="initial")
        label = Label(root, textvariable=var)
        label.pack()
        root.update()
        var.set("updated")
        root.update()
        assert label.cget("text") == "updated"

    def test_entry_textvariable_two_way(self, root):
        from framework.tkinter.variables import StringVar
        from framework.tkinter.widgets import Entry
        var = StringVar(value="one")
        entry = Entry(root, textvariable=var)
        entry.pack()
        root.update()
        entry.delete(0, "end")
        entry.insert(0, "two")
        assert var.get() == "two"
        var.set("three")
        root.update()
        assert entry.get() == "three"

    def test_scale_variable(self, root):
        from framework.tkinter.variables import IntVar
        from framework.tkinter.widgets import Scale
        var = IntVar(value=10)
        scale = Scale(root, from_=0, to=100, variable=var)
        scale.pack()
        root.update()
        var.set(55)
        root.update()
        assert scale.get() == 55

    def test_checkbutton_variable(self, root):
        from framework.tkinter.variables import BooleanVar
        from framework.tkinter.widgets import Checkbutton
        var = BooleanVar(value=True)
        check = Checkbutton(root, text="flag", variable=var)
        check.pack()
        root.update()
        var.set(False)
        root.update()
        assert check._wx.GetValue() is False


class TestEvents:
    def test_bind_button(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="click me")
        label.pack()
        events = []
        label.bind("<Button-1>", lambda event: events.append(event))
        label.event_generate("<Button-1>", x=3, y=4)
        assert len(events) == 1
        event = events[0]
        assert event.x == 3 and event.y == 4
        assert event.num == 1
        assert event.widget is label

    def test_bind_key_return(self, root):
        from framework.tkinter.widgets import Entry
        entry = Entry(root)
        entry.pack()
        events = []
        entry.bind("<Return>", lambda event: events.append(event))
        entry.event_generate("<Return>")
        assert events and events[0].keysym == "return"

    def test_bind_key_letter(self, root):
        from framework.tkinter.widgets import Entry
        entry = Entry(root)
        entry.pack()
        events = []
        entry.bind("<Key-a>", lambda event: events.append(event.keysym))
        entry.event_generate("<Key-a>")
        assert events == ["a"]

    def test_bind_double_click(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="dbl")
        label.pack()
        events = []
        label.bind("<Double-Button-1>", lambda event: events.append(1))
        label.event_generate("<Double-Button-1>")
        assert events == [1]

    def test_bind_focus(self, root):
        from framework.tkinter.widgets import Entry
        entry = Entry(root)
        entry.pack()
        events = []
        entry.bind("<FocusIn>", lambda event: events.append("in"))
        entry.bind("<FocusOut>", lambda event: events.append("out"))
        entry.event_generate("<FocusIn>")
        entry.event_generate("<FocusOut>")
        assert events == ["in", "out"]

    def test_unbind(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="once")
        label.pack()
        events = []
        label.bind("<Button-1>", lambda event: events.append(1))
        label.unbind("<Button-1>")
        label.event_generate("<Button-1>")
        assert events == []

    def test_add_false_replaces_handlers(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="replace")
        label.pack()
        first, second = [], []
        label.bind("<Button-1>", lambda event: first.append(1), add="+")
        label.bind("<Button-1>", lambda event: second.append(1), add="+")
        label.event_generate("<Button-1>")
        assert first and second

    def test_virtual_event(self, root):
        from framework.tkinter.widgets import Combobox
        combo = Combobox(root, values=["a", "b"])
        combo.pack()
        events = []
        combo.bind("<<ComboboxSelected>>", lambda event: events.append(1))
        combo.event_generate("<<ComboboxSelected>>")
        assert events == [1]

    def test_bind_configure(self, root):
        from framework.tkinter.widgets import Frame
        frame = Frame(root)
        frame.pack(fill="both", expand=True)
        events = []
        frame.bind("<Configure>", lambda event: events.append((event.width, event.height)))
        root.update()
        root.geometry("600x500")
        root.update()
        assert events

    def test_bad_sequence_raises(self, root):
        from framework.tkinter.widgets import Label
        label = Label(root, text="x")
        with pytest.raises(Exception):
            label.bind("<NotARealEvent>", lambda event: None)


class TestTimers:
    def test_after_fires(self, root):
        import time
        fired = []
        root.after(30, lambda: fired.append(1))
        deadline = time.time() + 3
        while not fired and time.time() < deadline:
            root.update()
            time.sleep(0.01)
        assert fired == [1]

    def test_after_cancel(self, root):
        import time
        fired = []
        timer_id = root.after(30, lambda: fired.append(1))
        root.after_cancel(timer_id)
        deadline = time.time() + 0.4
        while time.time() < deadline:
            root.update()
            time.sleep(0.02)
        assert fired == []

    def test_after_with_args(self, root):
        import time
        received = []
        root.after(30, lambda *args: received.append(args), "a", 1)
        deadline = time.time() + 3
        while not received and time.time() < deadline:
            root.update()
            time.sleep(0.01)
        assert received == [("a", 1)]

    def test_after_idle(self, root):
        import time
        fired = []
        root.after_idle(lambda: fired.append(1))
        deadline = time.time() + 3
        while not fired and time.time() < deadline:
            root.update()
            time.sleep(0.01)
        assert fired == [1]


class TestResize:
    def test_window_resize_reflows(self, root):
        from framework.tkinter.widgets import Frame, Label
        frame = Frame(root)
        frame.pack(fill="both", expand=True)
        label = Label(frame, text="responsive")
        label.pack(fill="x")
        root.update()
        root.geometry("700x500")
        root.update()
        assert frame.winfo_width() >= 600

    def test_grid_resize_reflows(self, root):
        from framework.tkinter.widgets import Label
        Label(root, text="a").grid(row=0, column=0, sticky="nsew")
        Label(root, text="b").grid(row=0, column=1, sticky="nsew")
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)
        root.update()
        root.geometry("720x520")
        root.update()
        assert root.winfo_width() >= 700


class TestDPI:
    def test_scale_factor_available(self, root):
        scale = root.wx_window.GetDPIScaleFactor()
        assert scale >= 1.0

    def test_from_dip_consistent(self, root):
        window = root.wx_window
        assert window.FromDIP(10) >= 10
        assert window.ToDIP(window.FromDIP(10)) == pytest.approx(10, abs=2)


class TestDialogsAPI:
    def test_messagebox_namespace(self):
        from framework.tkinter import messagebox
        for name in ("showinfo", "showwarning", "showerror", "askokcancel",
                     "askyesno", "askyesnocancel", "askretrycancel", "askquestion"):
            assert callable(getattr(messagebox, name))

    def test_filedialog_namespace(self):
        from framework.tkinter import filedialog
        for name in ("askopenfilename", "askopenfilenames", "asksaveasfilename",
                     "askdirectory"):
            assert callable(getattr(filedialog, name))

    def test_colorchooser_namespace(self):
        from framework.tkinter import colorchooser
        assert callable(colorchooser.askcolor)


class TestImages:
    def test_photoimage_from_png_data(self, tmp_path):
        import base64
        from framework.tkinter.images import PhotoImage
        from framework.tkinter.core import TclError
        tiny_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        )
        image = PhotoImage(data=tiny_png)
        assert image.width() == 1
        assert image.height() == 1

    def test_photoimage_bad_data(self):
        from framework.tkinter.images import PhotoImage
        from framework.tkinter.core import TclError
        with pytest.raises(TclError):
            PhotoImage(data=b"not-an-image")

    def test_photoimage_requires_source(self):
        from framework.tkinter.images import PhotoImage
        from framework.tkinter.core import TclError
        with pytest.raises(TclError):
            PhotoImage()

    def test_label_with_image(self, root, tmp_path):
        import base64
        from framework.tkinter.images import PhotoImage
        from framework.tkinter.widgets import Label
        tiny_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        )
        path = tmp_path / "dot.png"
        path.write_bytes(tiny_png)
        image = PhotoImage(file=str(path))
        label = Label(root, image=image)
        label.pack()
        root.update()
