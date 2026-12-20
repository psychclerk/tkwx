"""Web browser example using the WebView helper."""

import framework
framework.activate()

import tkinter as tk

from helpers.webview import WebView


def main():
    root = tk.Tk()
    root.title("tkwx Browser")
    root.geometry("1024x720")

    toolbar = tk.Frame(root)
    toolbar.pack(fill="x", padx=6, pady=6)

    browser = WebView(root)
    browser.pack(fill="both", expand=True)

    url_entry = tk.Entry(toolbar)
    url_entry.pack(side="left", fill="x", expand=True)
    url_entry.insert(0, "https://www.mistral.ai")

    status = tk.Label(root, text="Ready", anchor="w")
    status.pack(fill="x", side="bottom")

    def navigate(event=None):
        url = url_entry.get().strip()
        if url:
            if "://" not in url:
                url = "https://" + url
                url_entry.delete(0, "end")
                url_entry.insert(0, url)
            browser.load_url(url)

    go = tk.Button(toolbar, text="Go", command=navigate)
    go.pack(side="left", padx=4)
    url_entry.bind("<Return>", navigate)

    back = tk.Button(toolbar, text="<", command=browser.back)
    back.pack(side="left", padx=2)
    forward = tk.Button(toolbar, text=">", command=browser.forward)
    forward.pack(side="left", padx=2)
    reload_button = tk.Button(toolbar, text="Reload", command=browser.reload)
    reload_button.pack(side="left", padx=2)

    def on_navigated(event):
        status.configure(text=f"Loading {event.data}")

    def on_loaded(event):
        status.configure(text=f"{browser.get_title()} - {browser.get_url()}")

    browser.bind("<<Navigated>>", on_navigated)
    browser.bind("<<Loaded>>", on_loaded)
    browser.bind("<<Error>>", lambda event: status.configure(text=f"Error: {event.data}"))

    navigate()

    root.mainloop()


if __name__ == "__main__":
    main()
