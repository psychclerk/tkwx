"""Helper library tests: markdown conversion, spreadsheet IO, webview basics."""

from __future__ import annotations

import os

import pytest

from conftest import requires_gui

pytestmark = requires_gui


class TestMarkdownConversion:
    def test_headings(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("# H1\n## H2")
        assert "<h1>H1</h1>" in html
        assert "<h2>H2</h2>" in html

    def test_emphasis(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("**bold** and *italic* and `code`")
        assert "<strong>bold</strong>" in html
        assert "<em>italic</em>" in html
        assert "<code>code</code>" in html

    def test_lists(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("- one\n- two\n\n1. first\n2. second")
        assert "<ul>" in html and "<li>one</li>" in html
        assert "<ol>" in html and "<li>first</li>" in html

    def test_blockquote_and_rule(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("> quote\n\n---")
        assert "<blockquote>quote</blockquote>" in html
        assert "<hr>" in html

    def test_fenced_code(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("```python\nx = 1\n```")
        assert "<pre><code>x = 1" in html

    def test_links(self):
        from framework.helpers.markdown import _mini_markdown
        html = _mini_markdown("[click](https://example.com)")
        assert '<a href="https://example.com">click</a>' in html

    def test_markdown_package_used_when_available(self):
        markdown_mod = pytest.importorskip("markdown")
        import framework.helpers.markdown as md_module
        assert md_module._markdown is markdown_mod
        html = md_module._mini_markdown("plain")
        assert "plain" in html


class TestMarkdownView:
    def test_set_and_get(self, root):
        from framework.helpers.markdown import MarkdownView
        viewer = MarkdownView(root)
        viewer.pack(fill="both", expand=True)
        viewer.set_markdown("# Hello")
        assert viewer.get_markdown() == "# Hello"
        viewer.clear()
        assert viewer.get_markdown() == ""

    def test_load_file(self, root, tmp_path):
        from framework.helpers.markdown import MarkdownView
        path = tmp_path / "doc.md"
        path.write_text("# From file", encoding="utf-8")
        viewer = MarkdownView(root)
        viewer.pack(fill="both", expand=True)
        viewer.load_file(str(path))
        assert viewer.get_markdown() == "# From file"
        with pytest.raises(Exception):
            viewer.load_file(str(tmp_path / "missing.md"))

    def test_custom_css(self, root):
        from framework.helpers.markdown import MarkdownView
        viewer = MarkdownView(root)
        viewer.pack(fill="both", expand=True)
        viewer.set_custom_css("body { color: red; }")
        assert viewer.get_custom_css() == "body { color: red; }"
        viewer.set_custom_css("")
        assert "font-family" in viewer.get_custom_css()

    def test_refresh(self, root):
        from framework.helpers.markdown import MarkdownView
        viewer = MarkdownView(root)
        viewer.pack(fill="both", expand=True)
        viewer.set_markdown("# One")
        viewer.refresh()
        assert viewer.get_markdown() == "# One"


class TestSpreadsheetGUI:
    def test_cells(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=10, cols=5)
        sheet.pack(fill="both", expand=True)
        sheet.set_cell(0, 0, "Name")
        sheet.set_cell(1, 0, "John")
        sheet.set_cell(1, 1, 25)
        root.update()
        assert sheet.get_cell(0, 0) == "Name"
        assert sheet.get_cell(1, 1) == 25

    def test_get_set_data(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=4, cols=3)
        sheet.pack(fill="both", expand=True)
        sheet.set_data([["a", 1], ["b", 2]])
        data = sheet.get_data()
        assert data[0][0] == "a"
        assert data[1][1] == 2

    def test_rows_cols_insert_delete(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=5, cols=3)
        sheet.pack(fill="both", expand=True)
        sheet.set_cell(0, 0, "a")
        sheet.set_cell(1, 0, "b")
        sheet.set_cell(2, 0, "c")
        sheet.insert_row(1)
        assert sheet.get_cell(1, 0) == ""
        sheet.delete_row(1)
        assert sheet.get_cell(1, 0) == "b"
        sheet.insert_column()
        sheet.delete_column(sheet._model.cols - 1)

    def test_labels_and_sizes(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=4, cols=3)
        sheet.pack(fill="both", expand=True)
        sheet.set_column_label(0, "First")
        sheet.set_row_label(0, "Row0")
        sheet.set_column_width(0, 140)
        sheet.set_row_height(0, 28)
        assert sheet.grid.GetColLabelValue(0) == "First"
        assert sheet.grid.GetRowLabelValue(0) == "Row0"

    def test_read_only(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=4, cols=3)
        sheet.pack(fill="both", expand=True)
        sheet.set_read_only(1, 1, True)
        root.update()
        assert sheet.grid.IsReadOnly(1, 1)
        sheet.set_read_only(1, 1, False)
        assert not sheet.grid.IsReadOnly(1, 1)

    def test_csv_roundtrip(self, root, tmp_path):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=5, cols=4)
        sheet.pack(fill="both", expand=True)
        sheet.set_data([["Name", "Age"], ["John", 25], ["Sara", 31]])
        path = tmp_path / "out.csv"
        sheet.save_csv(str(path))
        other = Spreadsheet(root, rows=3, cols=2)
        other.load_csv(str(path))
        assert other.get_cell(0, 0) == "Name"
        assert other.get_cell(1, 1) == 25
        assert other.get_cell(2, 0) == "Sara"

    def test_excel_roundtrip(self, root, tmp_path):
        pytest.importorskip("openpyxl")
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=5, cols=4)
        sheet.pack(fill="both", expand=True)
        sheet.set_data([["Name", "Age"], ["John", 25]])
        path = tmp_path / "out.xlsx"
        sheet.save_excel(str(path))
        other = Spreadsheet(root, rows=3, cols=2)
        other.load_excel(str(path))
        assert other.get_cell(1, 1) == 25

    def test_clear(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=4, cols=3)
        sheet.pack(fill="both", expand=True)
        sheet.set_cell(0, 0, "x")
        sheet.clear()
        assert sheet.get_cell(0, 0) == ""

    def test_sort(self, root):
        from framework.helpers.spreadsheet import Spreadsheet
        sheet = Spreadsheet(root, rows=5, cols=2)
        sheet.pack(fill="both", expand=True)
        sheet.set_data([["b"], ["a"], ["c"]])
        sheet.sort_by_column(0)
        assert [row[0] for row in sheet.get_data()] == ["a", "b", "c"]


class TestWebView:
    def test_load_html(self, root):
        from framework.helpers.webview import WebView
        browser = WebView(root)
        browser.pack(fill="both", expand=True)
        browser.load_html("<h1>Hello</h1>")
        root.update()
        assert browser.get_url() is not None

    def test_navigation_methods(self, root):
        from framework.helpers.webview import WebView
        browser = WebView(root)
        browser.pack(fill="both", expand=True)
        browser.load_html("<h1>page</h1>")
        root.update()
        assert not browser.can_go_back()
        browser.back()
        browser.forward()
        browser.reload()
        browser.stop()
        browser.execute_script("document.title = 'scripted'")

    def test_bind_events(self, root):
        from framework.helpers.webview import WebView
        browser = WebView(root)
        browser.pack(fill="both", expand=True)
        events = []
        for sequence in ("<<Loaded>>", "<<Navigating>>", "<<Error>>"):
            browser.bind(
                sequence,
                (lambda seq: lambda event: events.append(seq))(sequence)
            )
        browser.event_generate("<<Loaded>>")
        assert events == ["<<Loaded>>"]

    def test_invalid_url(self, root):
        from framework.common import TclError
        from framework.helpers.webview import WebView
        browser = WebView(root)
        browser.pack(fill="both", expand=True)
        with pytest.raises(TclError):
            browser.load_url("   ")
