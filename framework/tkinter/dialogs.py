"""Familiar Tkinter dialogs on wx.MessageDialog / wx.FileDialog / wx.ColourDialog."""

from __future__ import annotations

from typing import Optional, Tuple

import wx

from framework.common import CompatibilityWarning

import warnings


def _warn(message: str) -> None:
    warnings.warn(message, CompatibilityWarning, stacklevel=3)


def _parent_window(parent):
    if parent is not None:
        return parent.wx_window
    app = wx.GetApp()
    if app is not None:
        window = app.GetTopWindow()
        if window is not None:
            return window
    return None


def _icon_for(kind: str) -> int:
    return {
        "info": wx.ICON_INFORMATION,
        "warning": wx.ICON_WARNING,
        "error": wx.ICON_ERROR,
        "question": wx.ICON_QUESTION,
    }[kind]


def _buttons_for(kind: str) -> int:
    """wx.MessageDialog style flags (wxOK-style, not wx.ID_*; wxMSW asserts
    on ID_* values). 'retrycancel' reuses OK/Cancel with relabelled buttons.
    """
    return {
        "ok": wx.OK,
        "okcancel": wx.OK | wx.CANCEL,
        "yesno": wx.YES_NO,
        "yesnocancel": wx.YES_NO | wx.CANCEL,
        "retrycancel": wx.OK | wx.CANCEL,
    }[kind]


def _show(message: str, title: str = "", kind: str = "info",
          buttons: str = "ok", parent=None) -> Optional[str]:
    window = _parent_window(parent)
    dialog = wx.MessageDialog(window, message, title or "tkwx",
                              _buttons_for(buttons) | _icon_for(kind))
    try:
        if buttons == "retrycancel":
            try:
                dialog.SetOKCancelLabels("Retry", "Cancel")
            except Exception:
                try:
                    dialog.SetOKCancelLabels(wx.ID_RETRY, wx.ID_CANCEL)
                except Exception:
                    pass
        result = dialog.ShowModal()
    finally:
        dialog.Destroy()
    if result in (wx.ID_OK, wx.ID_YES):
        return "yes" if buttons == "yesno" else True
    if result == wx.ID_NO:
        return "no" if buttons == "yesno" else False
    if result == wx.ID_CANCEL:
        return None
    if result == wx.ID_RETRY:
        return True
    return True


def showinfo(title: str = "", message: str = "", parent=None, **detail) -> str:
    _reject_detail(detail)
    _show(message, title, "info", "ok", parent)
    return "ok"


def showwarning(title: str = "", message: str = "", parent=None, **detail) -> str:
    _reject_detail(detail)
    _show(message, title, "warning", "ok", parent)
    return "ok"


def showerror(title: str = "", message: str = "", parent=None, **detail) -> str:
    _reject_detail(detail)
    _show(message, title, "error", "ok", parent)
    return "ok"


def askokcancel(title: str = "", message: str = "", parent=None, **detail) -> bool:
    _reject_detail(detail)
    return bool(_show(message, title, "question", "okcancel", parent))


def askyesno(title: str = "", message: str = "", parent=None, **detail) -> bool:
    _reject_detail(detail)
    return _show(message, title, "question", "yesno", parent) is True


def askyesnocancel(title: str = "", message: str = "", parent=None, **detail):
    _reject_detail(detail)
    return _show(message, title, "question", "yesnocancel", parent)


def askretrycancel(title: str = "", message: str = "", parent=None, **detail) -> bool:
    _reject_detail(detail)
    return bool(_show(message, title, "warning", "retrycancel", parent))


def askquestion(title: str = "", message: str = "", parent=None, **detail) -> str:
    _reject_detail(detail)
    return _show(message, title, "question", "yesno", parent)


def _reject_detail(detail) -> None:
    allowed = {"detail", "icon", "default", "type"}
    unknown = set(detail) - allowed
    if unknown:
        raise ValueError(f"unsupported messagebox option(s): {sorted(unknown)}")


class messagebox:
    """Namespace exposing the familiar ``messagebox.*`` functions."""

    showinfo = staticmethod(showinfo)
    showwarning = staticmethod(showwarning)
    showerror = staticmethod(showerror)
    askokcancel = staticmethod(askokcancel)
    askyesno = staticmethod(askyesno)
    askyesnocancel = staticmethod(askyesnocancel)
    askretrycancel = staticmethod(askretrycancel)
    askquestion = staticmethod(askquestion)


class filedialog:
    """Tkinter filedialog namespace."""

    @staticmethod
    def askopenfilename(parent=None, title: str = "Open", initialdir: str = "",
                        filetypes: Tuple = (), defaultextension: str = "",
                        initialfile: str = "", multiple: bool = False) -> str:
        path = filedialog._run_file_dialog("open", parent, title, initialdir,
                                           filetypes, defaultextension,
                                           initialfile, multiple)
        return path[0] if path else ""

    @staticmethod
    def askopenfilenames(parent=None, title: str = "Open", initialdir: str = "",
                         filetypes: Tuple = (), defaultextension: str = "",
                         initialfile: str = "", multiple: bool = True) -> Tuple[str, ...]:
        return filedialog._run_file_dialog("open", parent, title, initialdir,
                                           filetypes, defaultextension,
                                           initialfile, True)

    @staticmethod
    def asksaveasfilename(parent=None, title: str = "Save As", initialdir: str = "",
                          filetypes: Tuple = (), defaultextension: str = "",
                          initialfile: str = "", confirmoverwrite: bool = True) -> str:
        paths = filedialog._run_file_dialog("save", parent, title, initialdir,
                                            filetypes, defaultextension,
                                            initialfile, False)
        return paths[0] if paths else ""

    @staticmethod
    def askdirectory(parent=None, title: str = "Select Directory",
                     initialdir: str = "", mustexist: bool = False) -> str:
        window = _parent_window(parent)
        dialog = wx.DirDialog(window, title, initialdir or "",
                              wx.DD_DEFAULT_STYLE | (wx.DD_DIR_MUST_EXIST if mustexist else 0))
        try:
            result = dialog.ShowModal()
            if result == wx.ID_OK:
                return dialog.GetPath()
            return ""
        finally:
            dialog.Destroy()

    @staticmethod
    def _run_file_dialog(mode, parent, title, initialdir, filetypes,
                         defaultextension, initialfile, multiple) -> Tuple[str, ...]:
        window = _parent_window(parent)
        style = (wx.FD_OPEN | (wx.FD_MULTIPLE if multiple else 0)) if mode == "open" \
            else (wx.FD_SAVE | (wx.FD_OVERWRITE_PROMPT if True else 0))
        wildcards = filedialog._to_wildcard(filetypes, defaultextension)
        dialog = wx.FileDialog(window, title, initialdir or "",
                               initialfile or "", wildcards or wx.FileSelectorDefaultWildcardStr,
                               style)
        try:
            if dialog.ShowModal() == wx.ID_OK:
                if multiple:
                    return tuple(dialog.GetPaths())
                return (dialog.GetPath(),)
            return ()
        finally:
            dialog.Destroy()

    @staticmethod
    def _to_wildcard(filetypes, defaultextension: str) -> str:
        if not filetypes and defaultextension:
            return f"*{defaultextension}|*{defaultextension}|All files (*.*)|*.*"
        if not filetypes:
            return ""
        parts = []
        for description, patterns in filetypes:
            if isinstance(patterns, str):
                patterns = (patterns,)
            joined = ";".join(f"*{p}" if not str(p).startswith("*") else str(p)
                              for p in patterns)
            parts.append(f"{description}|{joined}")
        parts.append("All files (*.*)|*.*")
        return "|".join(parts)


class colorchooser:
    """Tkinter colorchooser namespace."""

    @staticmethod
    def askcolor(color=None, parent=None, title: str = "Color") -> Tuple[Optional[Tuple[int, int, int]], Optional[str]]:
        window = _parent_window(parent)
        initial = wx.Colour(*color) if isinstance(color, (tuple, list)) else wx.Colour(color or "white")
        dialog = wx.ColourDialog(window)
        dialog.SetTitle(title)
        dialog.GetColourData().SetColour(initial)
        try:
            if dialog.ShowModal() == wx.ID_OK:
                chosen = dialog.GetColourData().GetColour()
                rgb = (chosen.Red(), chosen.Green(), chosen.Blue())
                return rgb, f"#{chosen.Red():02x}{chosen.Green():02x}{chosen.Blue():02x}"
            return (None, None)
        finally:
            dialog.Destroy()
