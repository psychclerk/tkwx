"""Tests for the import strategies (explicit and shadow)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def run(code: str) -> subprocess.CompletedProcess:
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, env=env, cwd=str(REPO_ROOT), timeout=120,
    )


class TestExplicitImports:
    def test_import_framework(self):
        result = run("import framework; print(framework.__version__)")
        assert result.returncode == 0, result.stderr

    def test_no_tkinter_interpreter(self):
        result = run(
            "import framework\n"
            "import sys\n"
            "assert 'framework.tkinter' in sys.modules\n"
            "assert not framework.tkinter.core.__file__.startswith(sys.prefix)\n"
            "print('ok')"
        )
        assert result.returncode == 0, result.stderr

    def test_names_exported(self):
        result = run(
            "import framework as tk\n"
            "for name in ('Tk', 'Toplevel', 'Label', 'Button', 'Entry', 'Frame',\n"
            "             'StringVar', 'messagebox', 'filedialog', 'colorchooser'):\n"
            "    assert hasattr(tk, name), name\n"
            "print('ok')"
        )
        assert result.returncode == 0, result.stderr


class TestShadowImports:
    def test_activate_shadows_tkinter(self):
        result = run(
            "import framework\n"
            "framework.activate()\n"
            "import tkinter\n"
            "assert 'framework' in tkinter.__file__\n"
            "from tkinter import ttk, messagebox, filedialog, colorchooser\n"
            "assert 'framework' in ttk.__file__\n"
            "print('ok')"
        )
        assert result.returncode == 0, result.stderr

    def test_activate_twice_is_safe(self):
        result = run(
            "import framework\n"
            "framework.activate()\n"
            "framework.activate()\n"
            "import tkinter\n"
            "assert 'framework' in tkinter.__file__\n"
            "print('ok')"
        )
        assert result.returncode == 0, result.stderr

    def test_helpers_import_path(self):
        result = run(
            "import framework\n"
            "framework.activate()\n"
            "from helpers.webview import WebView\n"
            "from helpers.markdown import MarkdownView\n"
            "from helpers.spreadsheet import Spreadsheet\n"
            "print('ok')"
        )
        assert result.returncode == 0, result.stderr

    def test_gui_smoke_with_familiar_imports(self):
        import os
        env = dict(__import__("os").environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        env["DISPLAY"] = env.get("DISPLAY", "")
        if not env["DISPLAY"]:
            import pytest
            pytest.skip("no display")
        code = (
            "import framework\n"
            "framework.activate()\n"
            "import tkinter as tk\n"
            "root = tk.Tk()\n"
            "root.title('shadow')\n"
            "label = tk.Label(root, text='Hello World')\n"
            "label.pack(padx=10, pady=10)\n"
            "button = tk.Button(root, text='Click Me', command=lambda: None)\n"
            "button.pack()\n"
            "root.update()\n"
            "assert label.cget('text') == 'Hello World'\n"
            "root.destroy()\n"
            "print('ok')"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True,
                                text=True, env=env, cwd=str(REPO_ROOT), timeout=120)
        assert result.returncode == 0, result.stderr
