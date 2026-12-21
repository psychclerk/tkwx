"""contacts1.py - procedural version of the contacts manager (no classes).

Same behaviour as contacts.py: sqlite3 storage, searchable list, add/edit/
delete. Run it with:

    python contacts1.py
"""

import os
import sqlite3

import framework

framework.activate()

import tkinter as tk  # noqa: E402  (shadow import set up by activate())
from tkinter import messagebox, ttk  # noqa: E402

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.db")


def load_selection():
    selection = table.selection()
    if not selection:
        return
    row = connection.execute(
        "SELECT name, email, phone, notes FROM contacts WHERE id = ?",
        (selection[0],)).fetchone()
    if row is None:
        return
    name_entry.delete(0, "end")
    name_entry.insert(0, row[0])
    email_entry.delete(0, "end")
    email_entry.insert(0, row[1])
    phone_entry.delete(0, "end")
    phone_entry.insert(0, row[2])
    notes_entry.delete(0, "end")
    notes_entry.insert(0, row[3])


def reload_table(search=""):
    table.delete(*table.get_children())
    if search:
        pattern = f"%{search}%"
        rows = connection.execute(
            "SELECT id, name, email, phone FROM contacts "
            "WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? "
            "ORDER BY name COLLATE NOCASE", (pattern, pattern, pattern)).fetchall()
    else:
        rows = connection.execute(
            "SELECT id, name, email, phone FROM contacts ORDER BY name COLLATE NOCASE"
        ).fetchall()
    for row in rows:
        table.insert("", "end", iid=str(row[0]), values=row[1:])
    statusbar.set(f"{len(rows)} contact(s)")


def on_save():
    name = name_entry.get().strip()
    if not name:
        messagebox.showerror("Validation", "Name is required.", parent=root)
        return
    values = (name, email_entry.get().strip(),
              phone_entry.get().strip(), notes_entry.get().strip())
    if current_id[0] is not None:
        connection.execute(
            "UPDATE contacts SET name = ?, email = ?, phone = ?, notes = ? WHERE id = ?",
            values + (current_id[0],))
    else:
        connection.execute(
            "INSERT INTO contacts (name, email, phone, notes) VALUES (?, ?, ?, ?)", values)
    connection.commit()
    reload_table(search_var.get())


def on_new():
    clear_editor()


def on_delete():
    selection = table.selection()
    if not selection:
        messagebox.showinfo("Delete", "Select a contact first.", parent=root)
        return
    if not messagebox.askyesno("Delete", "Delete the selected contact?", parent=root):
        return
    connection.execute("DELETE FROM contacts WHERE id = ?", (selection[0],))
    connection.commit()
    reload_table(search_var.get())


def clear_editor():
    name_entry.delete(0, "end")
    email_entry.delete(0, "end")
    phone_entry.delete(0, "end")
    notes_entry.delete(0, "end")
    current_id[0] = None


def build_toolbar():
    tk.Label(toolbar, text="Search:").pack(side="left")
    search_entry = tk.Entry(toolbar, textvariable=search_var, width=32)
    search_entry.pack(side="left", padx=(4, 12), fill="x", expand=True)
    tk.Button(toolbar, text="New contact...", command=on_new).pack(side="left")
    tk.Button(toolbar, text="Edit...", command=on_edit).pack(side="left", padx=6)
    tk.Button(toolbar, text="Delete", command=on_delete).pack(side="left")


def on_edit():
    selection = table.selection()
    if not selection:
        messagebox.showinfo("Edit", "Select a contact first.", parent=root)
        return
    load_selection()


def build_table():
    global table
    table = ttk.Treeview(root, columns=("name", "email", "phone"), show="headings")
    table.heading("name", text="Name")
    table.heading("email", text="Email")
    table.heading("phone", text="Phone")
    table.column("name", width=180)
    table.column("email", width=220)
    table.column("phone", width=150)
    table.pack(side="top", fill="both", expand=True, padx=10, pady=4)
    table.bind("<<TreeviewSelect>>", lambda event: load_selection())


def build_editor():
    tk.Label(editor, text="Name:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
    name_entry.grid(row=0, column=1, sticky="ew", padx=(6, 12), pady=4)
    tk.Label(editor, text="Email:").grid(row=0, column=2, sticky="w", padx=6)
    email_entry.grid(row=0, column=3, sticky="ew", padx=(6, 12), pady=4)
    tk.Label(editor, text="Phone:").grid(row=1, column=0, sticky="w", padx=6, pady=4)
    phone_entry.grid(row=1, column=1, sticky="ew", padx=(6, 12), pady=4)
    tk.Label(editor, text="Notes:").grid(row=1, column=2, sticky="w", padx=6)
    notes_entry.grid(row=1, column=3, sticky="ew", padx=(6, 12), pady=4)
    tk.Button(editor, text="Save", width=8, command=on_save).grid(
        row=0, column=4, rowspan=2, padx=(4, 10), pady=4)


current_id = [None]
search_var = tk.StringVar()
root = tk.Tk()
root.title("Contacts")
root.geometry("760x480")
root.minsize(640, 400)

connection = sqlite3.connect(DB_PATH)
connection.execute(
    "CREATE TABLE IF NOT EXISTS contacts ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "name TEXT NOT NULL, "
    "email TEXT NOT NULL DEFAULT '', "
    "phone TEXT NOT NULL DEFAULT '', "
    "notes TEXT NOT NULL DEFAULT '')")
connection.commit()

table = None
name_entry = tk.Entry(root)
email_entry = tk.Entry(root)
phone_entry = tk.Entry(root)
notes_entry = tk.Entry(root)
toolbar = tk.Frame(root)
toolbar.pack(fill="x", padx=10, pady=(10, 4))
editor = tk.LabelFrame(root, text="Contact details")
editor.pack(fill="x", padx=10, pady=4)
editor.columnconfigure(1, weight=1)
editor.columnconfigure(3, weight=1)

build_table()
build_toolbar()
search_var.trace_add("write", lambda *_: reload_table(search_var.get()))

statusbar = tk.StatusBar(root)
statusbar.pack(side="bottom", fill="x")

root.bind("<Escape>", lambda event: root.destroy())
root.protocol("WM_DELETE_WINDOW", root.destroy)
if __name__ == "__main__":
    root.mainloop()
