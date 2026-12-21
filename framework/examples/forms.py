"""Forms example: grid layout, variables, validation."""

import framework
framework.activate()

import tkinter as tk
from tkinter import ttk, messagebox


def main():
    root = tk.Tk()
    root.title("Registration Form")
    root.geometry("520x380")

    container = ttk.Frame(root, padding=10)
    container.pack(fill="both", expand=True)

    name_var = tk.StringVar()
    age_var = tk.IntVar(value=30)
    plan_var = tk.StringVar(value="Standard")
    newsletter_var = tk.BooleanVar(value=True)
    status_var = tk.StringVar(value="Fill in the form")

    container.columnconfigure(1, weight=1)

    rows = [
        ("Name:", "entry"),
        ("Age:", "spin"),
        ("Plan:", "combo"),
    ]
    for row_index, (label_text, kind) in enumerate(rows):
        label = tk.Label(container, text=label_text)
        label.grid(row=row_index, column=0, sticky="w", padx=6, pady=6)
        if kind == "entry":
            widget = tk.Entry(container, textvariable=name_var)
        elif kind == "spin":
            widget = tk.Spinbox(container, from_=18, to=120, textvariable=age_var,
                                width=10)
        else:
            widget = ttk.Combobox(container, textvariable=plan_var,
                                  values=["Standard", "Pro", "Enterprise"],
                                  state="readonly")
        widget.grid(row=row_index, column=1, sticky="ew", padx=6, pady=6)

    check = tk.Checkbutton(container, text="Subscribe to newsletter",
                           variable=newsletter_var)
    check.grid(row=3, column=0, columnspan=2, sticky="w", padx=6, pady=6)

    def submit():
        name = name_var.get().strip()
        if not name:
            messagebox.showerror("Validation", "Please enter a name.", parent=root)
            return
        summary = (f"Name: {name}\nAge: {age_var.get()}\nPlan: {plan_var.get()}\n"
                   f"Newsletter: {newsletter_var.get()}")
        messagebox.showinfo("Registered", summary, parent=root)
        status_var.set(f"Registered {name}")

    submit_button = tk.Button(root, text="Submit", command=submit)
    submit_button.pack(fill="x", padx=10, pady=8)

    status = tk.Label(root, textvariable=status_var, anchor="w")
    status.pack(fill="x", padx=10, pady=(0, 8))

    root.mainloop()


if __name__ == "__main__":
    main()
