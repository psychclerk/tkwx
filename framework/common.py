"""Shared low-level utilities: errors, warnings, geometry strings, anchors,
event-spec parsing and keysym tables.

This module is intentionally free of wx imports so that layout and event
semantics can be tested without a graphical environment.
"""

from __future__ import annotations

import re
from typing import Dict, NamedTuple, Optional, Tuple


class TclError(Exception):
    """Raised for invalid options, indices, geometry strings and similar API misuse."""


class GeometryError(TclError):
    """Raised for malformed geometry strings."""


class CompatibilityWarning(UserWarning):
    """Warns about Tkinter features that are approximated or unavailable."""


# ---------------------------------------------------------------------------
# Geometry strings
# ---------------------------------------------------------------------------

_GEOMETRY_RE = re.compile(
    r"^(?:(?P<w>\d+)x(?P<h>\d+))?"
    r"(?:(?P<xs>[+-])(?P<x>\d+)(?P<ys>[+-])(?P<y>\d+))?$"
)


class Geometry(NamedTuple):
    width: Optional[int] = None
    height: Optional[int] = None
    x: Optional[int] = None
    y: Optional[int] = None
    x_from_right: bool = False
    y_from_bottom: bool = False


def parse_geometry(spec: str) -> Geometry:
    """Parse a Tk geometry string such as ``800x600``, ``+100+50`` or ``800x600+10-20``."""
    if not isinstance(spec, str):
        raise GeometryError(f"bad geometry spec {spec!r}: expected a string")
    spec = spec.strip()
    if spec == "":
        return Geometry()
    m = _GEOMETRY_RE.match(spec)
    if m is None or (m.group("w") is None and m.group("x") is None):
        raise GeometryError(f"bad geometry spec {spec!r}: expected [WIDTHxHEIGHT][±X±Y]")
    return Geometry(
        int(m.group("w")) if m.group("w") is not None else None,
        int(m.group("h")) if m.group("h") is not None else None,
        int(m.group("x")) if m.group("x") is not None else None,
        int(m.group("y")) if m.group("y") is not None else None,
        m.group("xs") == "-",
        m.group("ys") == "-",
    )


def format_geometry(g: Geometry) -> str:
    parts = []
    if g.width is not None and g.height is not None:
        parts.append(f"{g.width}x{g.height}")
    if g.x is not None and g.y is not None:
        parts.append(("-" if g.x_from_right else "+") + str(g.x))
        parts.append(("-" if g.y_from_bottom else "+") + str(g.y))
    return "".join(parts)


# ---------------------------------------------------------------------------
# Anchors, fills, sticky, pads
# ---------------------------------------------------------------------------

ANCHORS = frozenset({"n", "s", "e", "w", "ne", "nw", "se", "sw", "center", "c"})

SIDES = frozenset({"top", "bottom", "left", "right"})
FILLS = frozenset({"none", "x", "y", "both"})

_ANCHOR_SEMANTICS: Dict[str, Tuple[str, str]] = {
    # anchor -> (horizontal behaviour, vertical behaviour)
    # behaviours: "fill" (stretch), "start", "end", "center"
    "center": ("center", "center"),
    "c": ("center", "center"),
    "n": ("center", "start"),
    "s": ("center", "end"),
    "e": ("end", "center"),
    "w": ("start", "center"),
    "nw": ("start", "start"),
    "ne": ("end", "start"),
    "sw": ("start", "end"),
    "se": ("end", "end"),
}


def anchor_semantics(anchor: str) -> Tuple[str, str]:
    a = str(anchor).lower()
    if a not in _ANCHOR_SEMANTICS:
        raise TclError(f"bad anchor {anchor!r}: must be one of {sorted(ANCHORS)}")
    return _ANCHOR_SEMANTICS[a]


def parse_sticky(sticky) -> Tuple[bool, bool, bool, bool]:
    """Return (n, s, e, w) booleans for a grid ``sticky`` value."""
    s = str(sticky).replace(" ", "").lower()
    if s == "":
        return (False, False, False, False)
    unknown = set(s) - set("nsew")
    if unknown:
        raise TclError(
            f"bad sticky value {sticky!r}: unknown character(s) {''.join(sorted(unknown))!r}"
        )
    return ("n" in s, "s" in s, "e" in s, "w" in s)


def parse_pad(value, name: str = "padx") -> Tuple[int, int]:
    """Parse a Tk pad option: a single int or a (left, right)/(top, bottom) pair."""
    if isinstance(value, tuple):
        if len(value) != 2:
            raise TclError(f"bad {name} value {value!r}: expected an int or a pair of two")
        return int(value[0]), int(value[1])
    if isinstance(value, bool):
        raise TclError(f"bad {name} value {value!r}: expected an int or a pair of ints")
    if isinstance(value, (int, float)):
        return int(value), int(value)
    raise TclError(f"bad {name} value {value!r}: expected an int or a pair of ints")


# ---------------------------------------------------------------------------
# Event specifications
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Event specifications
# ---------------------------------------------------------------------------

_MODIFIER_ALIASES = {"control": "ctrl", "option": "alt"}
KNOWN_MODIFIERS = frozenset({"ctrl", "shift", "alt", "double", "triple", "command"})

KEYSYMS = frozenset({
    "return", "escape", "backspace", "tab", "space", "delete",
    "up", "down", "left", "right", "home", "end", "prior", "next",
    "insert", "begin", "break", "menu", "caps_lock", "num_lock",
    "scroll_lock", "shift_l", "shift_r", "control_l", "control_r",
    "alt_l", "alt_r",
} | {f"f{i}" for i in range(1, 25)})

KEYSYM_TO_KEYCODE = {
    "return": 13, "escape": 27, "backspace": 8, "tab": 9, "space": 32,
    "delete": 127, "up": 315, "down": 317, "left": 314, "right": 316,
    "home": 327, "prior": 329, "pgup": 329, "next": 337, "pgdn": 337,
    "insert": 331, "begin": 322, "break": 323, "menu": 93,
    "shift_l": 304, "shift_r": 303, "control_l": 306, "control_r": 305,
    "alt_l": 307, "alt_r": 308,
    **{f"f{i}": 340 + i - 1 for i in range(1, 13)},
}

KEYCODE_TO_KEYSYM = {
    13: "return", 27: "escape", 8: "backspace", 9: "tab", 32: "space",
    127: "delete", 315: "up", 317: "down", 314: "left", 316: "right",
    327: "home", 329: "prior", 337: "next", 331: "insert",
    304: "shift_l", 303: "shift_r", 306: "control_l", 305: "control_r",
    307: "alt_l", 308: "alt_r",
}
KEYCODE_TO_KEYSYM.update({
    c: s for s, c in KEYSYM_TO_KEYCODE.items()
    if s not in ("pgup", "pgdn") and c not in KEYCODE_TO_KEYSYM
})


def _parse_modifiers(mod_segments, sequence):
    mods = []
    for mod in mod_segments:
        if not mod:
            raise TclError(f"bad event sequence {sequence!r}: empty modifier")
        mod_l = _MODIFIER_ALIASES.get(mod.lower(), mod.lower())
        if mod_l not in KNOWN_MODIFIERS:
            raise TclError(
                f"unsupported modifier {mod!r} in {sequence!r}; "
                f"known modifiers: {sorted(KNOWN_MODIFIERS)}"
            )
        mods.append(mod_l)
    return mods

def _classify_detail(detail: str, sequence: str) -> str:
    low = detail.lower()
    if low.isdigit():
        if low in ("1", "2", "3"):
            return "button-press"
        raise TclError(f"bad button number in {sequence!r} (expected 1..3)")
    if low.startswith("button"):
        rest = low[len("button"):]
        if rest.startswith("-"):
            rest = rest[1:]
        if rest == "release" or rest == "" or rest.startswith("release"):
            return "button-release"
        if rest.isdigit() and rest in ("1", "2", "3"):
            return "button-press"
        raise TclError(f"bad button detail {detail!r}: expected Button-1..3 or ButtonRelease-1..3")
    if (len(low) == len("b1-motion") and low[0] == "b"
            and low[1] in ("1", "2", "3") and low[2:] == "-motion"):
        return "button-motion"
    if low == "keyrelease" or low.startswith("keyrelease-"):
        return "key-release"
    if (low in ("key", "keypress") or low.startswith("key-")
            or low.startswith("keypress-")
            or low in KEYSYM_TO_KEYCODE or len(low) == 1):
        return "key-press"
    if low == "focusin":
        return "focus-in"
    if low == "focusout":
        return "focus-out"
    if low in {"motion", "configure", "destroy", "map", "unmap", "enter", "leave",
               "mousewheel"}:
        return low
    raise TclError(
        f"unsupported event {sequence!r}. Supported: Button-1..3, ButtonRelease-1..3, "
        "Double-Button-1, B1-Motion..B3-Motion, Motion, Key/KeyRelease and keysyms "
        "(<Return>, <Key-a>, ...), FocusIn, FocusOut, Configure, Destroy, Map, Unmap, "
        "Enter, Leave, MouseWheel."
    )


class EventSpec(NamedTuple):
    """Parsed representation of a Tk event sequence such as ``<Control-Button-1>``."""

    name: str
    modifiers: Tuple[str, ...]
    detail: str
    sequence: str


def parse_event_sequence(sequence: str) -> EventSpec:
    """Parse a Tk bind sequence; raises TclError on malformed input input."""
    if not isinstance(sequence, str) or not (sequence.startswith("<") and sequence.endswith(">")):
        raise TclError(
            f"bad event sequence {sequence!r}: expected <Detail> or <Modifier-Detail>, "
            f"e.g. <Return>, <Button-1>, <Control-KeyPress-a>"
        )
    if sequence.startswith("<<") and sequence.endswith(">>"):
        name = sequence[2:-2]
        if not name or any(not (c.isalnum() or c in "_-") for c in name):
            raise TclError(f"bad virtual event {sequence!r}")
        return EventSpec(name="virtual", modifiers=(), detail=name, sequence=sequence)
    inner = sequence[1:-1]
    if not inner:
        raise TclError(f"bad event sequence {sequence!r}")
    segments = inner.split("-")
    attempts = []
    if len(segments) >= 2:
        attempts.append((segments[:-2], "-".join(segments[-2:])))
    attempts.append((segments[:-1], segments[-1]))
    first_error = None
    for mod_segments, detail in attempts:
        try:
            mods = _parse_modifiers(mod_segments, sequence)
            name = _classify_detail(detail, sequence)
        except TclError as exc:
            if first_error is None:
                first_error = exc
            continue
        return EventSpec(name=name, modifiers=tuple(mods), detail=detail, sequence=sequence)
    raise first_error


def keysym_for_keycode(keycode: int, unicode_char: str = "") -> str:
    """Best-effort Tk keysym for a key event."""
    sym = KEYCODE_TO_KEYSYM.get(keycode)
    if sym:
        return sym
    if unicode_char:
        return unicode_char.lower()
    return "?"


def validate_relief(relief: str) -> str:
    supported = ("flat", "raised", "sunken", "groove", "ridge", "solid")
    if relief not in supported:
        raise TclError(f"bad relief {relief!r}: expected one of {list(supported)}")
    return relief
