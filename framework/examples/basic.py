"""Basic example: the spec's core scenario, unmodified."""

import framework
framework.activate()

import tkinter as tk


def main():
    root = tk.Tk()
    root.title("My Application")
    root.geometry("900x600")

    label = tk.Label(root, text="Hello World")
    label.pack(padx=10, pady=10)

    def on_click():
        label.configure(text="Clicked!")

    button = tk.Button(root, text="Click Me", command=on_click)
    button.pack()

    entry = tk.Entry(root)
    entry.pack(fill="x", padx=10)
    entry.bind("<Return>", lambda event: label.configure(text=entry.get()))

    root.mainloop()


if __name__ == "__main__":
    main()
