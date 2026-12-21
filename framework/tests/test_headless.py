"""Headless tests: geometry strings, event specs, variables, anchors.

These run without a display and without creating any wx window.
"""

from __future__ import annotations

import pytest

from framework.common import (
    Geometry,
    GeometryError,
    TclError,
    anchor_semantics,
    format_geometry,
    parse_event_sequence,
    parse_geometry,
    parse_pad,
    parse_sticky,
)
from framework.tkinter.variables import (
    BooleanVar,
    DoubleVar,
    IntVar,
    StringVar,
)


class TestGeometry:
    def test_size_only(self):
        assert parse_geometry("800x600") == Geometry(800, 600)

    def test_position_only(self):
        assert parse_geometry("+50+75") == Geometry(x=50, y=75)

    def test_size_and_position(self):
        assert parse_geometry("640x480+10+20") == Geometry(640, 480, 10, 20)

    def test_negative_offsets(self):
        parsed = parse_geometry("640x480-10-20")
        assert parsed.x_from_right and parsed.y_from_bottom

    def test_empty(self):
        assert parse_geometry("") == Geometry()

    @pytest.mark.parametrize("bad", ["junk", "x100", "100x", "abc+10", "10x10++"])
    def test_invalid(self, bad):
        with pytest.raises(GeometryError):
            parse_geometry(bad)

    def test_roundtrip(self):
        original = "640x480+10+20"
        assert format_geometry(parse_geometry(original)) == original


class TestEventSequences:
    @pytest.mark.parametrize("sequence,name", [
        ("<Button-1>", "button-press"),
        ("<Button-3>", "button-press"),
        ("<ButtonRelease-1>", "button-release"),
        ("<Double-Button-1>", "button-press"),
        ("<Return>", "key-press"),
        ("<Escape>", "key-press"),
        ("<Key-a>", "key-press"),
        ("<KeyRelease-a>", "key-release"),
        ("<KeyPress>", "key-press"),
        ("<Motion>", "motion"),
        ("<FocusIn>", "focus-in"),
        ("<FocusOut>", "focus-out"),
        ("<Configure>", "configure"),
        ("<Enter>", "enter"),
        ("<Leave>", "leave"),
        ("<MouseWheel>", "mousewheel"),
        ("<Destroy>", "destroy"),
        ("<<ComboboxSelected>>", "virtual"),
    ])
    def test_names(self, sequence, name):
        assert parse_event_sequence(sequence).name == name

    def test_modifiers(self):
        spec = parse_event_sequence("<Control-Button-1>")
        assert spec.modifiers == ("ctrl",)
        spec = parse_event_sequence("<Shift-KeyPress-Return>")
        assert spec.modifiers == ("shift",)
        assert spec.name == "key-press"

    @pytest.mark.parametrize("bad", ["junk", "<Foobar>", "<Button-9>", "<>",
                                     "<Bogus-1>", "<Ctrl->"])
    def test_invalid(self, bad):
        with pytest.raises(TclError):
            parse_event_sequence(bad)


class TestAnchorsAndPads:
    def test_anchor_semantics(self):
        assert anchor_semantics("nw") == ("start", "start")
        assert anchor_semantics("se") == ("end", "end")
        assert anchor_semantics("center") == ("center", "center")
        assert anchor_semantics("n") == ("center", "start")

    def test_bad_anchor(self):
        with pytest.raises(TclError):
            anchor_semantics("middle")

    def test_pad_scalar(self):
        assert parse_pad(5) == (5, 5)

    def test_pad_pair(self):
        assert parse_pad((3, 7)) == (3, 7)

    def test_pad_invalid(self):
        with pytest.raises(TclError):
            parse_pad("wide")
        with pytest.raises(TclError):
            parse_pad((1, 2, 3))

    def test_sticky(self):
        assert parse_sticky("nsew") == (True, True, True, True)
        assert parse_sticky("ew") == (False, False, True, True)
        assert parse_sticky("") == (False, False, False, False)

    def test_bad_sticky(self):
        with pytest.raises(TclError):
            parse_sticky("nxz")


class TestVariables:
    def test_stringvar(self):
        var = StringVar(value="hi")
        assert var.get() == "hi"
        var.set("there")
        assert var.get() == "there"

    def test_stringvar_coercion(self):
        var = StringVar()
        var.set(42)
        assert var.get() == "42"

    def test_intvar(self):
        var = IntVar(value=3)
        var.set("8")
        assert var.get() == 8

    def test_intvar_invalid(self):
        var = IntVar()
        with pytest.raises(TclError):
            var.set("not-a-number")

    def test_doublevar(self):
        var = DoubleVar(value=1.5)
        var.set(2)
        assert var.get() == 2.0

    def test_booleanvar(self):
        var = BooleanVar()
        var.set("yes")
        assert var.get() is True
        var.set(0)
        assert var.get() is False

    def test_write_trace(self):
        var = StringVar()
        seen = []
        token = var.trace_add("write", lambda name, idx, mode: seen.append(var.get()))
        var.set("x")
        var.set("y")
        assert seen == ["x", "y"]
        var.trace_remove("w", token)
        var.set("z")
        assert seen == ["x", "y"]

    def test_read_trace(self):
        var = IntVar(value=1)
        calls = []
        var.trace_add("read", lambda *args: calls.append(1))
        var.get()
        assert calls == [1]

    def test_bad_trace_mode(self):
        with pytest.raises(TclError):
            StringVar().trace_add("bogus", lambda *a: None)

    def test_variable_names(self):
        var = StringVar()
        assert str(var).startswith("PY_VAR")


class TestSheetModel:
    def test_roundtrip_rows(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=3, cols=3)
        model.set_cell(0, 0, "Name")
        model.set_cell(1, 1, 25)
        assert model.get_cell(0, 0) == "Name"
        assert model.get_cell(1, 1) == 25
        assert model.get_cell(9, 9) == ""

    def test_grow_on_set(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=2, cols=2)
        model.set_cell(5, 5, "x")
        assert model.rows >= 6 and model.cols >= 6

    def test_insert_delete(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=3, cols=2)
        model.set_cell(0, 0, "a")
        model.set_cell(1, 0, "b")
        model.set_cell(2, 0, "c")
        model.insert_row(1)
        assert model.get_cell(1, 0) == ""
        assert model.get_cell(2, 0) == "b"
        model.delete_row(1)
        assert model.get_cell(1, 0) == "b"

    def test_columns(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=2, cols=3)
        model.set_cell(0, 0, "a")
        model.set_cell(0, 1, "b")
        model.set_cell(0, 2, "c")
        model.insert_column(1)
        assert model.get_cell(0, 2) == "b"
        model.delete_column(1)
        assert model.get_cell(0, 1) == "b"

    def test_read_only_shift(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=3, cols=2)
        model.set_read_only(1, 0, True)
        model.insert_row(0)
        assert (2, 0) in model.read_only

    def test_clear(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=2, cols=2)
        model.set_cell(0, 0, "x")
        model.clear()
        assert model.get_cell(0, 0) == ""

    def test_csv_rows(self):
        from framework.helpers.spreadsheet import SheetModel
        model = SheetModel(rows=2, cols=2)
        model.set_cell(0, 0, "a,b")
        rows = model.to_csv_rows()
        assert rows[0] == ["a,b", ""]


class TestFontchooser:
    def test_font_string_conversion(self):
        import wx
        from framework.tkinter import fontchooser
        font = wx.Font(12, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_ITALIC,
                       wx.FONTWEIGHT_BOLD, True, "Arial")
        description = fontchooser.wx_font_to_tk_string(font)
        for part in ("Arial", "12", "bold", "italic", "underline"):
            assert part in description
        from framework.tkinter.fonts import to_wx_font
        round_trip = to_wx_font(description)
        assert round_trip.GetFaceName() == "Arial"


class TestDialogFlagHelpers:
    def test_button_and_icon_flags_exist_on_any_build(self):
        from framework.tkinter.dialogs import _buttons_for, _icon_for
        for kind in ("ok", "okcancel", "yesno", "yesnocancel", "retrycancel"):
            value = _buttons_for(kind)
            assert isinstance(value, int) and value
        for kind in ("info", "warning", "error", "question"):
            assert isinstance(_icon_for(kind), int)
