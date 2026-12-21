"""Markdown viewer helper: Markdown -> HTML -> ``wx.html2.WebView``.

Uses the ``markdown`` package (with tables, fenced-code and codehilite
extensions) when installed; falls back to a small built-in converter
covering headings, emphasis, lists, code blocks, quotes, links and rules
so the widget still works without optional dependencies.

Example::

    from helpers.markdown import MarkdownView

    viewer = MarkdownView(root)
    viewer.pack(fill="both", expand=True)
    viewer.load_file("README.md")
"""

from __future__ import annotations

import html as html_module
import os
import re
from typing import Optional

import wx

from framework.common import TclError
from framework.tkinter.core import BaseWidget
from framework.tkinter.widgets import Frame

try:
    import markdown as _markdown
except ImportError:
    _markdown = None

DEFAULT_CSS = """
body {
    font-family: system-ui, "Segoe UI", sans-serif;
    color: #1a1a1a;
    background-color: #fafafa;
    margin: 1.2em;
    line-height: 1.5;
}
h1, h2, h3, h4, h5, h6 { color: #24292e; margin-top: 1em; }
code, pre {
    font-family: Consolas, "Cascadia Mono", monospace;
    background-color: #f2f2f2;
    border-radius: 4px;
}
code { padding: 0.1em 0.3em; }
pre { padding: 0.7em; overflow-x: auto; }
blockquote {
    border-left: 4px solid #c0c0c0;
    margin: 0.6em 0;
    padding: 0.2em 0.9em;
    color: #555;
}
table { border-collapse: collapse; }
th, td { border: 1px solid #d0d0d0; padding: 0.35em 0.7em; }
th { background-color: #ececec; }
a { color: #0b57d0; }
img { max-width: 100%; }
hr { border: 0; border-top: 1px solid #d0d0d0; }
"""


class MarkdownView(BaseWidget):
    """Markdown viewer widget; the API mirrors the spec examples."""

    def __init__(self, master=None, cnf: Optional[dict] = None, **kw):
        BaseWidget.__init__(self, master)
        self._markdown_text = ""
        self._css = DEFAULT_CSS
        self._base_url = ""
        self._html = None
        self.configure(cnf, **kw)

    def _create_wx(self) -> None:
        self._panel = wx.Panel(self._parent_content_window())
        self._wx = self._panel
        sizer = wx.BoxSizer(wx.VERTICAL)
        self._panel.SetSizer(sizer, True)

    @property
    def content_window(self) -> wx.Window:
        return self._panel

    def _ensure_webview(self):
        if self._html is None:
            import wx.html2
            from framework.helpers.webview import WebView
            self._html = WebView(self)
            self._panel.GetSizer().Add(self._html.wx_window, 1, wx.EXPAND)
        return self._html

    # -- required API ------------------------------------------------------------

    def load_markdown(self, text: str) -> None:
        self.set_markdown(text)

    def set_markdown(self, text: str) -> None:
        if not isinstance(text, str):
            raise TclError("set_markdown requires a string")
        self._markdown_text = text
        html_body = self.to_html(text)
        self._render(html_body)

    def load_file(self, path: str) -> None:
        if not os.path.isfile(path):
            raise TclError(f"markdown file not found: {path!r}")
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        self._base_url = os.path.dirname(os.path.abspath(path))
        self.set_markdown(text)

    def get_markdown(self) -> str:
        return self._markdown_text

    def clear(self) -> None:
        self._markdown_text = ""
        self.set_markdown("")

    def refresh(self) -> None:
        if self._markdown_text:
            self.set_markdown(self._markdown_text)

    def set_custom_css(self, css: str) -> None:
        self._css = css or DEFAULT_CSS
        self.refresh()

    def get_custom_css(self) -> str:
        return self._css

    # -- conversion ---------------------------------------------------------------

    def to_html(self, text: str) -> str:
        if _markdown is not None:
            extensions = ["tables", "fenced_code", "nl2br"]
            try:
                import markdown.extensions.codehilite  # noqa: F401
                extensions.append("codehilite")
            except ImportError:
                pass
            return _markdown.markdown(text, extensions=extensions)
        return _mini_markdown(text)

    def _render(self, html_body: str) -> None:
        web = self._ensure_webview()
        base = ""
        if self._base_url:
            base = "file://" + self._base_url.replace("\\", "/") + "/"
        self._pending_document = (
            "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
            f"<style>{self._css}</style></head>"
            f"<body>{html_body}</body></html>"
        )
        self._pending_base = base
        self._schedule_render()

    def _schedule_render(self) -> None:
        if getattr(self, "_render_scheduled", False):
            return
        self._render_scheduled = True
        self._render_retries = 0
        wx.CallAfter(self._flush_render)

    def _flush_render(self) -> None:
        self._render_scheduled = False
        web = self._ensure_webview()
        window = web.wx_window
        try:
            width, height = window.GetSize().x, window.GetSize().y
        except Exception:
            width = height = 100
        forced = width <= 1 or height <= 1
        if forced and self._render_retries < 50:
            self._render_retries += 1
            self._render_scheduled = True
            wx.CallAfter(self._flush_render)
            return
        web.load_html(self._pending_document, base_url=self._pending_base)
        if forced and not getattr(self, "_size_watch", False):
            self._size_watch = True
            self._needs_reload_on_size = True
            window.Bind(wx.EVT_SIZE, self._on_size_reload)

    def _on_size_reload(self, event) -> None:
        event.Skip()
        if getattr(self, "_needs_reload_on_size", False):
            size = event.GetSize()
            if size.x > 1 and size.y > 1:
                self._needs_reload_on_size = False
                self._html.load_html(self._pending_document,
                                     base_url=self._pending_base)


def _mini_markdown(text: str) -> str:
    """Small fallback converter (headings, emphasis, lists, code, quotes)."""
    lines = text.split("\n")
    out = []
    in_code = False
    code_buffer: list = []
    list_open: Optional[str] = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                out.append("<pre><code>" + html_module.escape("\n".join(code_buffer))
                           + "</code></pre>")
                code_buffer = []
            in_code = not in_code
            continue
        if in_code:
            code_buffer.append(line)
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            out.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            continue
        if stripped in ("---", "***", "___"):
            out.append("<hr>")
            continue
        if stripped.startswith(">"):
            out.append(f"<blockquote>{_inline(stripped[1:].strip())}</blockquote>")
            continue
        bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
        number = re.match(r"^\d+\.\s+(.*)$", stripped)
        if bullet or number:
            kind = "ul" if bullet else "ol"
            if list_open != kind:
                if list_open:
                    out.append(f"</{list_open}>")
                out.append(f"<{kind}>")
                list_open = kind
            content = bullet.group(1) if bullet else number.group(1)
            out.append(f"<li>{_inline(content)}</li>")
            continue
        if list_open:
            out.append(f"</{list_open}>")
            list_open = None
        if stripped == "":
            out.append("")
        else:
            out.append(f"<p>{_inline(stripped)}</p>")
    if in_code and code_buffer:
        out.append("<pre><code>" + html_module.escape("\n".join(code_buffer)) + "</code></pre>")
    if list_open:
        out.append(f"</{list_open}>")
    return "\n".join(out)


def _inline(text: str) -> str:
    escaped = html_module.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', escaped)
    return escaped
