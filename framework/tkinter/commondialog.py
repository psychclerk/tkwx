"""``tkinter.commondialog`` / ``tkinter.dialog`` compatibility base classes.

Real Tk dialogs derive from ``commondialog.Dialog`` and implement
``_show(options)``; the same contract works here.
"""


class Dialog:
    """Base class for modal dialogs following the Tk common-dialog shape."""

    command = None

    def show(self, **options):
        return self._show(options)

    def _show(self, options):
        raise NotImplementedError(f"{type(self).__name__} must implement _show()")
