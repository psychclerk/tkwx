"""Tables example: ttk.Treeview with columns plus a ListView."""

import framework
framework.activate()

import tkinter as tk
from tkinter import ttk


DATA = [
    ("Alice", "Engineering", "42"),
    ("Bob", "Design", "37"),
    ("Carol", "Engineering", "41"),
    ("Dave", "Support", "28"),
]


def main():
    root = tk.Tk()
    root.title("Employee Tables")
    root.geometry("640x440")

    columns = ("name", "department", "age")
    tree = ttk.Treeview(root, columns=columns)
    tree.heading("#0", text="ID")
    tree.heading("name", text="Name")
    tree.heading("department", text="Department")
    tree.heading("age", text="Age")
    tree.column("name", width=160)
    tree.column("department", width=160)
    tree.column("age", width=80)

    for index, (name, department, age) in enumerate(DATA, start=1):
        tree.insert("", "end", text=str(index), values=(name, department, age))

    tree.pack(fill="both", expand=True, padx=10, pady=10)

    selection_label = tk.Label(root, text="Select a row")
    selection_label.pack(fill="x", padx=10)

    def on_select(event):
        selected = tree.selection()
        if selected:
            item = tree.item(selected[0])
            selection_label.configure(
                text=f"{item['text']}: {item['values'][0]} ({item['values'][1]})"
            )

    tree.bind("<<TreeviewSelect>>", on_select)

    root.mainloop()


if __name__ == "__main__":
    main()
