"""Markdown viewer example."""

import sys

import framework
framework.activate()

import tkinter as tk

from helpers.markdown import MarkdownView

SAMPLE = """# Markdown Viewer

Write **markdown**, see it rendered natively.

## Features

- Headings and paragraphs
- **Bold**, *italic*, and `inline code`
- Fenced code blocks

```python
print("hello from a code block")
```

> Blockquotes work too.

| Widget | Backend |
| ------ | ------- |
| Label  | wx.StaticText |
| Button | wx.Button |
"""


def main():
    root = tk.Tk()
    root.title("Markdown Viewer")
    root.geometry("860x620")

    toolbar = tk.Frame(root)
    toolbar.pack(fill="x", padx=8, pady=8)

    viewer = MarkdownView(root)
    viewer.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    entry = tk.Entry(toolbar)
    entry.pack(side="left", fill="x", expand=True)

    def load_path():
        path = entry.get().strip()
        if path:
            viewer.load_file(path)

    load_button = tk.Button(toolbar, text="Open file", command=load_path)
    load_button.pack(side="left", padx=(6, 0))

    if len(sys.argv) > 1:
        entry.insert(0, sys.argv[1])
        viewer.load_file(sys.argv[1])
    else:
        viewer.set_markdown(SAMPLE)

    root.mainloop()


if __name__ == "__main__":
    main()
