"""Tkinter-compatible variable classes (StringVar, IntVar, DoubleVar, BooleanVar).

Variables are wx-free: they hold values and notify observers. Widgets and
trace callbacks registered here are invoked synchronously in the calling
thread; widget observers are responsible for marshalling onto the GUI
thread (they are always called from it in normal use).
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from framework.common import TclError

TraceCallback = Callable[[str, str, str], Any]


class Variable:
    """Base class for Tkinter-compatible variables."""

    _count = 0
    _default: Any = ""

    def __init__(self, master=None, value=None, name: Optional[str] = None):
        self._master = master
        Variable._count += 1
        self._name = name or f"PY_VAR{Variable._count}"
        if value is not None:
            self._value = self._coerce(value)
        else:
            self._value = self._default
        self._write_traces: List[Tuple[TraceCallback, str]] = []
        self._read_traces: List[Tuple[TraceCallback, str]] = []
        self._observers: List[Any] = []

    # -- value access ------------------------------------------------------

    def _coerce(self, value: Any) -> Any:
        return value

    def get(self) -> Any:
        self._notify(self._read_traces)
        return self._value

    def set(self, value: Any) -> None:
        coerced = self._coerce(value)
        self._value = coerced
        for observer in list(self._observers):
            observer.variable_changed(self)
        self._notify(self._write_traces)

    # -- Tk aliases --------------------------------------------------------

    def initialize(self, value: Any) -> None:
        self.set(value)

    def setdefault(self, value: Any) -> Any:
        if not self._value:
            self.set(value)
        return self._value

    # -- traces ------------------------------------------------------------

    def trace_add(self, mode: str, callback: TraceCallback) -> str:
        accepted = {"r", "w", "u", "read", "write", "unset"}
        if not isinstance(mode, str) or mode not in accepted:
            raise TclError(f"bad trace mode {mode!r}: expected 'read', 'write' or 'unset'")
        name = f"trace{len(self._write_traces) + len(self._read_traces)}"
        entry = (callback, name)
        if mode in ("w", "write"):
            self._write_traces.append(entry)
        if mode in ("r", "read"):
            self._read_traces.append(entry)
        if mode in ("u", "unset"):
            raise TclError("trace mode 'unset' is not supported by this framework")
        return name

    def trace_remove(self, mode: str, cbname: str) -> None:
        if "w" in mode:
            self._write_traces = [e for e in self._write_traces if e[1] != cbname]
        if "r" in mode:
            self._read_traces = [e for e in self._read_traces if e[1] != cbname]

    def trace_variable(self, mode: str, callback: TraceCallback) -> str:
        return self.trace_add(mode, callback)

    trace = trace_variable

    def trace_vdelete(self, mode: str, cbname: str) -> None:
        self.trace_remove(mode, cbname)

    def _notify(self, traces: List[Tuple[TraceCallback, str]]) -> None:
        for callback, _name in list(traces):
            callback(self._name, "", "w" if traces is self._write_traces else "r")

    # -- observer registration (used by widgets) ----------------------------

    def _register_observer(self, observer) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def _unregister_observer(self, observer) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def __str__(self) -> str:
        return self._name

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"{type(self).__name__}({self._value!r})"


class StringVar(Variable):
    _default = ""

    def _coerce(self, value):
        if value is None:
            return ""
        return str(value)


class IntVar(Variable):
    _default = 0

    def _coerce(self, value):
        try:
            return int(int(value))
        except (TypeError, ValueError):
            raise TclError(f"expected an integer for IntVar, got {value!r}") from None


class DoubleVar(Variable):
    _default = 0.0

    def _coerce(self, value):
        try:
            return float(value)
        except (TypeError, ValueError):
            raise TclError(f"expected a number for DoubleVar, got {value!r}") from None


class BooleanVar(Variable):
    _default = False

    def _coerce(self, value):
        if isinstance(value, str):
            lowered = value.lower()
            if lowered in ("1", "true", "yes", "on", "t", "y"):
                return True
            if lowered in ("0", "false", "no", "off", "f", "n", ""):
                return False
            raise TclError(f"expected a boolean for BooleanVar, got {value!r}")
        return bool(value)
