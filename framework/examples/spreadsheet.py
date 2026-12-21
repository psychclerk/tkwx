"""Spreadsheet example: editing, CSV and Excel round-trips."""

import os
import sys

import framework
framework.activate()

import tkinter as tk
from tkinter import filedialog

from helpers.spreadsheet import Spreadsheet


def main():
    root = tk.Tk()
    root.title("tkwx Spreadsheet")
    root.geometry("900x560")

    sheet = Spreadsheet(root, rows=60, cols=12)
    sheet.pack(fill="both", expand=True, padx=8, pady=8)

    headers = ["Name", "Age", "City", "Score"]
    for col, header in enumerate(headers):
        sheet.set_cell(0, col, header)
        sheet.set_column_label(col, header)
        sheet.set_read_only(0, col, True)

    data = [
        ["John", 25, "Berlin", 88],
        ["Sara", 31, "Madrid", 92],
        ["Wei", 28, "Beijing", 79],
    ]
    for row, record in enumerate(data, start=1):
        for col, value in enumerate(record):
            sheet.set_cell(row, col, value)
    sheet.autosize_columns()

    toolbar = tk.Frame(root)
    toolbar.pack(fill="x", padx=8, pady=(0, 8))

    def do_load_csv():
        path = filedialog.askopenfilename(
            parent=root, title="Open CSV",
            filetypes=[("CSV files", ".csv")])
        if path:
            sheet.load_csv(path)

    def do_save_csv():
        path = filedialog.asksaveasfilename(
            parent=root, title="Save CSV", defaultextension=".csv")
        if path:
            sheet.save_csv(path)

    def do_load_excel():
        path = filedialog.askopenfilename(
            parent=root, title="Open Excel",
            filetypes=[("Excel files", ".xlsx")])
        if path:
            sheet.load_excel(path)

    def do_save_excel():
        path = filedialog.asksaveasfilename(
            parent=root, title="Save Excel", defaultextension=".xlsx")
        if path:
            sheet.save_excel(path)

    def delete_last_row():
        sheet.delete_row(len(sheet.get_data()) - 1)

    for text, command in [
        ("Open CSV", do_load_csv), ("Save CSV", do_save_csv),
        ("Open Excel", do_load_excel), ("Save Excel", do_save_excel),
        ("Add row", lambda: sheet.insert_row()),
        ("Delete row", delete_last_row),
    ]:
        tk.Button(toolbar, text=text, command=command).pack(side="left", padx=3)

    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        if sys.argv[1].lower().endswith(".xlsx"):
            sheet.load_excel(sys.argv[1])
        else:
            sheet.load_csv(sys.argv[1])

    root.mainloop()


if __name__ == "__main__":
    main()
