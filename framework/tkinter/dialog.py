"""``tkinter.dialog`` compatibility (Tk's native-dialog base class)."""

from framework.tkinter.commondialog import Dialog  # noqa: F401

__all__ = ["Dialog", "DIALOG_ICON"]


class _Dialog(Dialog):
    """Shape-compatible stand-in for tkinter.dialog.Dialog."""

    DIALOG_ICON = "warning"


DIALOG_ICON = "warning"
