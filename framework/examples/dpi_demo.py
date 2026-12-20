"""DPI demo: shows the current scale factor and live font/image scaling.

Move the window between monitors with different scaling (Windows display
settings) to watch the layout re-scale; wx fires DPI-changed events and the
framework relayouts automatically.
"""

import framework
framework.activate()

import tkinter as tk


def main():
    root = tk.Tk()
    root.title("DPI Awareness Demo")
    root.geometry("560x380")

    scale_label = tk.Label(root, text="")
    scale_label.pack(pady=8)

    panel = tk.Frame(root, bd=1, relief="solid")
    panel.pack(fill="both", expand=True, padx=14, pady=8)

    tk.Label(panel, text="Scaled UI text", font=("Arial", 14, "bold")).pack(pady=6)
    tk.Label(panel, text="Buttons, padding and fonts use DIP units").pack()
    tk.Button(panel, text="A button").pack(pady=8)

    entry_row = tk.Frame(panel)
    entry_row.pack(fill="x", padx=12, pady=6)
    tk.Label(entry_row, text="Entry:").pack(side="left")
    tk.Entry(entry_row).pack(side="left", fill="x", expand=True, padx=6)

    def refresh(_event=None):
        root.update_idletasks()
        import wx
        window = root.wx_window
        scale = window.GetDPIScaleFactor()
        size = window.GetSize()
        scale_label.configure(
            text=f"Scale factor: {scale:.2f}   Window: {size.width}x{size.height}"
        )

    root.bind("<Configure>", refresh)
    root.after(200, refresh)
    root.mainloop()


if __name__ == "__main__":
    main()
