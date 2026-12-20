"""Spreadsheet helper: an editable grid on ``wx.grid.Grid``.

CSV import/export uses the standard ``csv`` module; Excel import/export
uses ``openpyxl`` (optional dependency). Editing, selection, resizing and
read-only cells are supported; formulas are out of scope by design.
"""

from __future__ import annotations

import csv
from typing import Any, List, Optional, Sequence

import wx
import wx.grid

from framework.common import TclError
from framework.tkinter.core import BaseWidget


class SheetModel:
    """wx-free grid data model (kept separate for headless testing)."""

    def __init__(self, rows: int = 100, cols: int = 20):
        self.rows = max(1, int(rows))
        self.cols = max(1, int(cols))
        self.data: List[List[Any]] = [["" for _ in range(self.cols)]
                                      for _ in range(self.rows)]
        self.row_labels: List[Optional[str]] = [None] * self.rows
        self.col_labels: List[Optional[str]] = [None] * self.cols
        self.read_only: set = set()

    def ensure_size(self, row: int, col: int) -> None:
        if row >= self.rows or col >= self.cols:
            new_rows = max(self.rows, row + 1)
            new_cols = max(self.cols, col + 1)
            for r in self.data:
                r.extend([""] * (new_cols - self.cols))
            while len(self.data) < new_rows:
                self.data.append([""] * new_cols)
                self.row_labels.append(None)
            self.col_labels.extend([None] * (new_cols - self.cols))
            self.rows, self.cols = new_rows, new_cols

    def get_cell(self, row: int, col: int) -> Any:
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return self.data[row][col]
        return ""

    def set_cell(self, row: int, col: int, value: Any) -> None:
        if row < 0 or col < 0:
            raise TclError(f"negative cell index ({row}, {col})")
        self.ensure_size(row, col)
        self.data[row][col] = value

    def get_data(self) -> List[List[Any]]:
        return [list(row) for row in self.data]

    def set_data(self, data: Sequence[Sequence[Any]]) -> None:
        self.rows = max(1, len(data))
        self.cols = max(1, max((len(row) for row in data), default=1))
        self.data = []
        self.row_labels = [None] * self.rows
        self.col_labels = [None] * self.cols
        self.read_only = set()
        for r, row in enumerate(data):
            padded = list(row) + [""] * (self.cols - len(row))
            self.data.append(padded)

    def insert_row(self, index: Optional[int] = None) -> None:
        index = self.rows if index is None else max(0, min(int(index), self.rows))
        self.data.insert(index, [""] * self.cols)
        self.row_labels.insert(index, None)
        self.read_only = {(r + 1 if r >= index else r, c) for r, c in self.read_only}
        self.rows += 1

    def delete_row(self, index: int) -> None:
        index = int(index)
        if not 0 <= index < self.rows:
            raise TclError(f"row index {index} out of range")
        self.data.pop(index)
        self.row_labels.pop(index)
        self.read_only = {
            (r - 1 if r > index else r, c) for r, c in self.read_only if r != index
        }
        self.rows -= 1

    def insert_column(self, index: Optional[int] = None) -> None:
        index = self.cols if index is None else max(0, min(int(index), self.cols))
        for row in self.data:
            row.insert(index, "")
        self.col_labels.insert(index, None)
        self.read_only = {(r, c + 1 if c >= index else c) for r, c in self.read_only}
        self.cols += 1

    def delete_column(self, index: int) -> None:
        index = int(index)
        if not 0 <= index < self.cols:
            raise TclError(f"column index {index} out of range")
        for row in self.data:
            row.pop(index)
        self.col_labels.pop(index)
        self.read_only = {
            (r, c - 1 if c > index else c) for r, c in self.read_only if c != index
        }
        self.cols -= 1

    def clear(self) -> None:
        self.data = [["" for _ in range(self.cols)] for _ in range(self.rows)]
        self.read_only = set()

    def set_read_only(self, row: int, col: int, readonly: bool = True) -> None:
        row, col = int(row), int(col)
        if readonly:
            self.read_only.add((row, col))
        else:
            self.read_only.discard((row, col))

    def to_csv_rows(self) -> List[List[str]]:
        return [[("" if v is None else str(v)) for v in row] for row in self.data]

    @staticmethod
    def from_csv_rows(rows: List[List[str]]) -> "SheetModel":
        model = SheetModel(rows=max(1, len(rows)), cols=max(1, max((len(r) for r in rows), default=1)))
        model.set_data(rows)
        return model


def _coerce(value: str) -> Any:
    stripped = value.strip()
    if stripped == "":
        return ""
    try:
        return int(stripped)
    except ValueError:
        pass
    try:
        return float(stripped)
    except ValueError:
        pass
    return value


class Spreadsheet(BaseWidget):
    """Spreadsheet widget on ``wx.grid.Grid``."""

    def __init__(self, master=None, cnf: Optional[dict] = None, rows: int = 100,
                 cols: int = 20, **kw):
        BaseWidget.__init__(self, master)
        self._model = SheetModel(rows=rows, cols=cols)
        self._suppress = False
        self._create_grid()
        self._refresh_grid()
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        self._panel = wx.Panel(self._parent_content_window())
        self._wx = self._panel

    def _create_grid(self) -> None:
        from framework.backend.controls import from_dip
        self._grid = wx.grid.Grid(self._panel)
        self._grid.CreateGrid(max(1, self._model.rows), max(1, self._model.cols))
        self._default_col_width = from_dip(self._panel, 100)
        self._default_row_height = from_dip(self._panel, 26)
        self._grid.SetDefaultColSize(self._default_col_width)
        self._grid.SetDefaultRowSize(self._default_row_height)
        self._grid.SetRowLabelSize(from_dip(self._panel, 44))
        self._grid.SetColLabelSize(from_dip(self._panel, 28))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self._grid, 1, wx.EXPAND)
        self._panel.SetSizer(sizer, True)

    @property
    def content_window(self) -> wx.Window:
        return self._panel

    @property
    def grid(self) -> wx.grid.Grid:
        return self._grid

    # -- model sync --------------------------------------------------------------

    def _refresh_grid(self) -> None:
        model = self._model
        current_rows = self._grid.GetNumberRows()
        current_cols = self._grid.GetNumberCols()
        if current_rows > model.rows:
            self._grid.DeleteRows(model.rows, current_rows - model.rows)
        elif current_rows < model.rows:
            self._grid.AppendRows(model.rows - current_rows)
        if current_cols > model.cols:
            self._grid.DeleteCols(model.cols, current_cols - model.cols)
        elif current_cols < model.cols:
            self._grid.AppendCols(model.cols - current_cols)
        for row in range(model.rows):
            for col in range(model.cols):
                value = model.data[row][col]
                self._grid.SetCellValue(row, col, "" if value is None else str(value))
                read_only = (row, col) in model.read_only
                self._grid.SetReadOnly(row, col, read_only)
        for col, label in enumerate(model.col_labels):
            if label is not None:
                self._grid.SetColLabelValue(col, str(label))
        for row, label in enumerate(model.row_labels):
            if label is not None:
                self._grid.SetRowLabelValue(row, str(label))
        for col in range(model.cols):
            if self._grid.GetColSize(col) < self._default_col_width:
                self._grid.SetColSize(col, self._default_col_width)

    def _on_grid_change(self, event) -> None:
        event.Skip()

    # -- required API ----------------------------------------------------------------

    def set_cell(self, row: int, col: int, value: Any) -> None:
        self._model.set_cell(int(row), int(col), value)
        self._grid.SetCellValue(int(row), int(col), "" if value is None else str(value))

    def get_cell(self, row: int, col: int) -> Any:
        return self._model.get_cell(int(row), int(col))

    def get_data(self) -> List[List[Any]]:
        self._pull_edits()
        return self._model.get_data()

    def set_data(self, data: Sequence[Sequence[Any]]) -> None:
        self._model.set_data(data)
        self._refresh_grid()
        self.autosize_columns()

    def insert_row(self, index: Optional[int] = None) -> None:
        self._pull_edits()
        self._model.insert_row(index)
        self._refresh_grid()

    def delete_row(self, index: int) -> None:
        self._pull_edits()
        self._model.delete_row(index)
        self._refresh_grid()

    def insert_column(self, index: Optional[int] = None) -> None:
        self._pull_edits()
        self._model.insert_column(index)
        self._refresh_grid()

    def delete_column(self, index: int) -> None:
        self._pull_edits()
        self._model.delete_column(index)
        self._refresh_grid()

    def clear(self) -> None:
        self._model.clear()
        self._refresh_grid()

    # -- file IO ---------------------------------------------------------------------

    def load_csv(self, path: str) -> None:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            rows = [row for row in csv.reader(handle)]
        coerced = [[_coerce(cell) for cell in row] for row in rows]
        self.set_data(coerced)

    def save_csv(self, path: str) -> None:
        self._pull_edits()
        with open(path, "w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerows(self._model.to_csv_rows())

    def load_excel(self, path: str) -> None:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise TclError(
                "openpyxl is required for Excel support: pip install openpyxl"
            ) from exc
        workbook = load_workbook(path, data_only=True, read_only=True)
        sheet = workbook.active
        rows = []
        for row in sheet.iter_rows(values_only=True):
            rows.append(["" if v is None else v for v in row])
        workbook.close()
        self.set_data(rows)

    def save_excel(self, path: str) -> None:
        try:
            from openpyxl import Workbook
        except ImportError as exc:
            raise TclError(
                "openpyxl is required for Excel support: pip install openpyxl"
            ) from exc
        self._pull_edits()
        workbook = Workbook()
        sheet = workbook.active
        for row in self._model.data:
            sheet.append(["" if v is None else v for v in row])
        workbook.save(path)

    # -- formatting & structure --------------------------------------------------------

    def set_column_width(self, col: int, width: int) -> None:
        self._grid.SetColSize(int(col), int(width))

    def set_row_height(self, row: int, height: int) -> None:
        self._grid.SetRowSize(int(row), int(height))

    def set_column_label(self, col: int, label: str) -> None:
        self._grid.SetColLabelValue(int(col), str(label))
        self._model.col_labels[int(col)] = str(label)
        self._grid.AutoSizeColumn(int(col))
        if self._grid.GetColSize(int(col)) < self._default_col_width:
            self._grid.SetColSize(int(col), self._default_col_width)

    def set_row_label(self, row: int, label: str) -> None:
        self._model.row_labels[int(row)] = str(label)
        self._grid.SetRowLabelValue(int(row), str(label))

    def set_read_only(self, row: int, col: int, readonly: bool = True) -> None:
        row, col = int(row), int(col)
        if readonly:
            self._model.read_only.add((row, col))
        else:
            self._model.read_only.discard((row, col))
        self._grid.SetReadOnly(row, col, bool(readonly))

    def autosize_columns(self) -> None:
        """Size each column to its contents, never below the default width."""
        for col in range(self._grid.GetNumberCols()):
            self._grid.AutoSizeColumn(col)
            if self._grid.GetColSize(col) < self._default_col_width:
                self._grid.SetColSize(col, self._default_col_width)

    def sort_by_column(self, col: int, reverse: bool = False) -> None:
        self._pull_edits()
        data = self._model.get_data()
        try:
            data.sort(key=lambda r: (r[int(col)] == "", r[int(col)]), reverse=reverse)
        except TypeError:
            data.sort(key=lambda r: str(r[int(col)]), reverse=reverse)
        self.set_data(data)

    # -- selection & clipboard -----------------------------------------------------------

    def get_selection(self) -> Optional[wx.grid.GridBlockCoords]:
        if self._grid.IsInSelection(*(self._grid.GetGridCursorRow(),
                                      self._grid.GetGridCursorCol())):
            return (self._grid.GetSelectedBlocks())
        return None

    def copy_selection(self) -> str:
        text = ""
        rows = sorted(self._grid.GetSelectedRows())
        cols = sorted(self._grid.GetSelectedCols())
        if rows:
            lines = ["\t".join(str(self._grid.GetCellValue(r, c))
                               for c in range(self._grid.GetNumberCols()))
                     for r in rows]
            text = "\n".join(lines)
        elif cols:
            lines = ["\t".join(str(self._grid.GetCellValue(r, c))
                               for c in cols)
                     for r in range(self._grid.GetNumberRows())]
            text = "\n".join(lines)
        else:
            text = self._grid.GetCellValue(self._grid.GetGridCursorRow(),
                                           self._grid.GetGridCursorCol())
        if wx.TheClipboard.Open():
            try:
                wx.TheClipboard.SetData(wx.TextDataObject(text))
            finally:
                wx.TheClipboard.Close()
        return text

    def paste_clipboard(self) -> None:
        if not wx.TheClipboard.Open():
            return
        try:
            data = wx.TextDataObject()
            if not wx.TheClipboard.GetData(data):
                return
            text = data.GetText()
        finally:
            wx.TheClipboard.Close()
        row = self._grid.GetGridCursorRow()
        col = self._grid.GetGridCursorCol()
        for r_offset, line in enumerate(text.rstrip("\n").split("\n")):
            for c_offset, cell in enumerate(line.split("\t")):
                if self._grid.GetNumberRows() <= row + r_offset:
                    self._grid.AppendRows()
                if self._grid.GetNumberCols() <= col + c_offset:
                    self._grid.AppendCols()
                self._grid.SetCellValue(row + r_offset, col + c_offset, cell)

    # -- internals -----------------------------------------------------------------------

    def _pull_edits(self) -> None:
        if self._model is None or not self._grid:
            return
        if self._grid.GetNumberRows() != self._model.rows or \
                self._grid.GetNumberCols() != self._model.cols:
            return
        for row in range(self._model.rows):
            for col in range(self._model.cols):
                text = self._grid.GetCellValue(row, col)
                current = self._model.data[row][col]
                if str(current) != str(text):
                    self._model.data[row][col] = _coerce(str(text))
