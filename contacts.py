"""contacts.py - a contacts manager built on the tkwx framework and sqlite3.

Run it with:

    python contacts.py

The database is created next to this script (contacts.db) on first run.
"""

import os
import sqlite3

import framework

framework.activate()

import tkinter as tk  # noqa: E402  (shadow import set up by activate())
from tkinter import messagebox, ttk  # noqa: E402

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    name   TEXT NOT NULL,
    email  TEXT NOT NULL DEFAULT '',
    phone  TEXT NOT NULL DEFAULT '',
    notes  TEXT NOT NULL DEFAULT ''
)
"""


class ContactsApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Contacts")
        self.geometry("760x480")
        self.minsize(640, 400)

        self.connection = sqlite3.connect(DB_PATH)
        self.connection.execute(SCHEMA)
        self.connection.commit()

        self.selected_id = None
        self.build_toolbar()
        self.build_table()
        self.build_editor()
        self.build_statusbar()
        self.reload(search="")
        self.bind("<Escape>", lambda event: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    # ------------------------------------------------------------- layout

    def build_toolbar(self) -> None:
        bar = tk.Frame(self)
        bar.pack(fill="x", padx=10, pady=(10, 4))

        tk.Label(bar, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.reload(self.search_var.get()))
        self.search_entry = tk.Entry(bar, textvariable=self.search_var, width=32)
        self.search_entry.pack(side="left", padx=(4, 12), fill="x", expand=True)

        tk.Button(bar, text="New contact...", command=self.on_new).pack(side="left")
        tk.Button(bar, text="Edit...", command=self.on_edit).pack(side="left", padx=6)
        tk.Button(bar, text="Delete", command=self.on_delete).pack(side="left")

    def build_table(self) -> None:
        holder = tk.Frame(self)
        holder.pack(fill="both", expand=True, padx=10, pady=4)

        columns = ("name", "email", "phone")
        self.table = ttk.Treeview(holder, columns=columns, show="headings")
        self.table.heading("name", text="Name")
        self.table.heading("email", text="Email")
        self.table.heading("phone", text="Phone")
        self.table.column("name", width=180)
        self.table.column("email", width=220)
        self.table.column("phone", width=150)
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", self.on_select)

    def build_editor(self) -> None:
        editor = tk.LabelFrame(self, text="Contact details")
        editor.pack(fill="x", padx=10, pady=4)
        editor.columnconfigure(1, weight=1)
        editor.columnconfigure(3, weight=1)

        tk.Label(editor, text="Name:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.name_entry = tk.Entry(editor)
        self.name_entry.grid(row=0, column=1, sticky="ew", padx=(6, 12), pady=4)

        tk.Label(editor, text="Email:").grid(row=0, column=2, sticky="w", padx=6)
        self.email_entry = tk.Entry(editor)
        self.email_entry.grid(row=0, column=3, sticky="ew", padx=(6, 12), pady=4)

        tk.Label(editor, text="Phone:").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        self.phone_entry = tk.Entry(editor)
        self.phone_entry.grid(row=1, column=1, sticky="ew", padx=(6, 12), pady=4)

        tk.Label(editor, text="Notes:").grid(row=1, column=2, sticky="w", padx=6)
        self.notes_entry = tk.Entry(editor)
        self.notes_entry.grid(row=1, column=3, sticky="ew", padx=(6, 12), pady=4)

        tk.Button(editor, text="Save", width=8, command=self.on_save).grid(
            row=0, column=4, rowspan=2, padx=(4, 10), pady=4)

        self.tab_chain = [self.name_entry, self.email_entry,
                          self.phone_entry, self.notes_entry]
        for index, widget in enumerate(self.tab_chain):
            target = self.tab_chain[(index + 1) % len(self.tab_chain)]
            widget.bind("<Tab>", lambda event, target=target: (
                target.focus_set(), "break")[1])

    def build_statusbar(self) -> None:
        self.statusbar = tk.StatusBar(self)
        self.statusbar.pack(side="bottom", fill="x")
        self.statusbar.set("Ready")

    # -------------------------------------------------------------- state

    def reload(self, search: str = "") -> None:
        self.table.delete(*self.table.get_children())
        if search:
            pattern = f"%{search}%"
            rows = self.connection.execute(
                "SELECT id, name, email, phone FROM contacts "
                "WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? "
                "ORDER BY name COLLATE NOCASE", (pattern, pattern, pattern)).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT id, name, email, phone FROM contacts ORDER BY name COLLATE NOCASE"
            ).fetchall()
        for row in rows:
            self.table.insert("", "end", iid=str(row[0]), values=row[1:])
        self.statusbar.set(f"{len(rows)} contact(s)")

    def clear_editor(self) -> None:
        self.name_entry.delete(0, "end")
        self.email_entry.delete(0, "end")
        self.phone_entry.delete(0, "end")
        self.notes_entry.delete(0, "end")
        self.selected_id = None

    def load_selection(self) -> None:
        selection = self.table.selection()
        if not selection:
            return
        row = self.connection.execute(
            "SELECT name, email, phone, notes FROM contacts WHERE id = ?",
            (selection[0],)).fetchone()
        if row is None:
            return
        self.selected_id = selection[0]
        if row is None:
            return
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, row[0])
        self.email_entry.delete(0, "end")
        self.email_entry.insert(0, row[1])
        self.phone_entry.delete(0, "end")
        self.phone_entry.insert(0, row[2])
        self.notes_entry.delete(0, "end")
        self.notes_entry.insert(0, row[3])

    # ------------------------------------------------------------ actions

    def on_select(self, event=None) -> None:
        self.load_selection()

    def on_new(self) -> None:
        self.clear_editor()
        self.statusbar.set("New contact - fill in and press Save")

    def on_edit(self) -> None:
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Edit", "Select a contact first.", parent=self)
            return
        self.load_selection()

    def on_delete(self) -> None:
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Delete", "Select a contact first.", parent=self)
            return
        if not messagebox.askyesno("Delete", "Delete the selected contact?", parent=self):
            return
        self.connection.execute("DELETE FROM contacts WHERE id = ?", (selection[0],))
        self.connection.commit()
        self.reload(self.search_var.get())

    def on_save(self) -> None:
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Validation", "Name is required.", parent=self)
            return
        values = (name, self.email_entry.get().strip(),
                  self.phone_entry.get().strip(), self.notes_entry.get().strip())
        if self.selected_id is not None:
            self.connection.execute(
                "UPDATE contacts SET name = ?, email = ?, phone = ?, notes = ? WHERE id = ?",
                values + (self.selected_id,))
        else:
            self.connection.execute(
                "INSERT INTO contacts (name, email, phone, notes) VALUES (?, ?, ?, ?)", values)
        self.connection.commit()
        self.clear_editor()
        self.reload(self.search_var.get())


if __name__ == "__main__":
    ContactsApp().mainloop()
