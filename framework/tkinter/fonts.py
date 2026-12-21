"""Font handling: Tk font tuples/strings to wx.Font with DIP-aware sizing."""

from __future__ import annotations

from typing import Optional, Tuple, Union

import wx

from framework.common import TclError

_WEIGHTS = {"normal": wx.FONTWEIGHT_NORMAL, "bold": wx.FONTWEIGHT_BOLD,
            "light": wx.FONTWEIGHT_LIGHT}
_SLANTS = {"roman": wx.FONTSTYLE_NORMAL, "italic": wx.FONTSTYLE_ITALIC,
           "oblique": wx.FONTSTYLE_SLANT}

_FAMILIES = {
    "tkdefaultfont": wx.FONTFAMILY_DEFAULT,
    "arial": wx.FONTFAMILY_SWISS,
    "helvetica": wx.FONTFAMILY_SWISS,
    "times": wx.FONTFAMILY_ROMAN,
    "courier": wx.FONTFAMILY_TELETYPE,
    "serif": wx.FONTFAMILY_ROMAN,
    "sans-serif": wx.FONTFAMILY_SWISS,
    "sans": wx.FONTFAMILY_SWISS,
    "monospace": wx.FONTFAMILY_TELETYPE,
    "system": wx.FONTFAMILY_DEFAULT,
}

FontSpec = Union[str, Tuple, "Font", wx.Font]


class Font:
    """A Tkinter-style font descriptor wrapping a wx.Font."""

    def __init__(self, family: str = "TkDefaultFont", size: int = 10,
                 weight: str = "normal", slant: str = "roman",
                 underline: bool = False, overstrike: bool = False,
                 name: Optional[str] = None):
        self._family = family
        self._size = int(size)
        self._weight = weight
        self._slant = slant
        self._underline = bool(underline)
        self._overstrike = bool(overstrike)
        self._name = name or f"font{Font._next_id()}"
        self._wx_font: Optional[wx.Font] = None

    _ids = [0]

    @staticmethod
    def _next_id() -> int:
        Font._ids[0] += 1
        return Font._ids[0]

    # -- attributes ----------------------------------------------------------

    @property
    def family(self) -> str:
        return self._family

    @property
    def size(self) -> int:
        return self._size

    @property
    def weight(self) -> str:
        return self._weight

    @property
    def slant(self) -> str:
        return self._slant

    def actual(self, option: Optional[str] = None):
        spec = {
            "family": self._family, "size": self._size, "weight": self._weight,
            "slant": self._slant, "underline": self._underline,
            "overstrike": self._overstrike,
        }
        if option is not None:
            try:
                return spec[option.lstrip("-")]
            except KeyError:
                raise TclError(f"unknown font option {option!r}") from None
        return spec

    def configure(self, cnf=None, **kw):
        if cnf is None and not kw:
            return self.actual()
        merged = dict(cnf or {})
        merged.update(kw)
        for key, value in merged.items():
            key = key.lstrip("-")
            if key == "family":
                self._family = value
            elif key == "size":
                self._size = int(value)
            elif key == "weight":
                if value not in _WEIGHTS:
                    raise TclError(f"bad weight {value!r}: expected 'normal' or 'bold'")
                self._weight = value
            elif key == "slant":
                if value not in _SLANTS:
                    raise TclError(f"bad slant {value!r}: expected 'roman' or 'italic'")
                self._slant = value
            elif key == "underline":
                self._underline = bool(value)
            elif key == "overstrike":
                self._overstrike = bool(value)
            else:
                raise TclError(f"unknown font option {key!r}")
        self._wx_font = None

    config = configure

    def measure(self, text: str) -> int:
        font = self.to_wx()
        return font.GetPixelSize().x * max(1, len(text)) if font else len(text)

    def metrics(self, option: Optional[str] = None):
        font = self.to_wx()
        metrics = {"linespace": font.GetPixelSize().y if font else 16}
        if option is not None:
            try:
                return metrics[option.lstrip("-")]
            except KeyError:
                raise TclError(f"unknown font metric {option!r}") from None
        return metrics

    def copy(self) -> "Font":
        return Font(self._family, self._size, self._weight, self._slant,
                    self._underline, self._overstrike, self._name)

    def to_wx(self) -> wx.Font:
        if self._wx_font is not None:
            return self._wx_font
        family = _FAMILIES.get(str(self._family).lower(), wx.FONTFAMILY_DEFAULT)
        weight = _WEIGHTS.get(self._weight, wx.FONTWEIGHT_NORMAL)
        style = _SLANTS.get(self._slant, wx.FONTSTYLE_NORMAL)
        size = abs(self._size) if self._size != 0 else 10
        font = wx.Font(wx.FontInfo(size).Family(family).Style(style).Weight(weight)
                       .Underlined(self._underline).Strikethrough(self._overstrike)
                       .FaceName(self._family if self._family not in _FAMILIES else ""))
        self._wx_font = font
        return font

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Font({self._family!r}, {self._size}, {self._weight!r})"


def nametofont(name: str) -> Font:
    return Font("TkDefaultFont", 10)


def families() -> Tuple[str, ...]:
    return tuple(sorted(_FAMILIES.keys()))


def to_wx_font(spec: FontSpec, base: Optional[wx.Font] = None) -> Optional[wx.Font]:
    """Convert any Tk font specification to a wx.Font."""
    if spec is None:
        return None
    if isinstance(spec, Font):
        return spec.to_wx()
    if isinstance(spec, wx.Font):
        return spec
    if isinstance(spec, str):
        lowered = spec.strip().lower()
        if lowered in ("tkdefaultfont", "default"):
            return Font("TkDefaultFont", 10).to_wx()
        try:
            family, size, *rest = spec.split()
        except ValueError:
            raise TclError(f"bad font string {spec!r}: expected 'Family Size [Style...]'") from None
        weight, slant = "normal", "roman"
        underline = overstrike = False
        for token in rest:
            t = token.lower()
            if t in _WEIGHTS:
                weight = t
            elif t in _SLANTS:
                slant = t
            elif t == "underline":
                underline = True
            elif t == "overstrike":
                overstrike = True
            else:
                raise TclError(f"unknown font style {token!r} in {spec!r}")
        return Font(family, int(size), weight, slant, underline, overstrike).to_wx()
    if isinstance(spec, (tuple, list)):
        if not 2 <= len(spec) <= 6:
            raise TclError(
                f"bad font tuple {spec!r}: expected (family, size[, style...])"
            )
        family = spec[0]
        size = spec[1]
        weight, slant = "normal", "roman"
        underline = overstrike = False
        for token in spec[2:]:
            if not isinstance(token, str):
                raise TclError(f"bad font style {token!r}: expected a string")
            t = token.lower()
            if t in _WEIGHTS:
                weight = t
            elif t in _SLANTS:
                slant = t
            elif t == "underline":
                underline = True
            elif t == "overstrike":
                overstrike = True
            else:
                raise TclError(f"unknown font style {token!r}")
        if isinstance(size, str):
            try:
                size = int(size)
            except ValueError:
                raise TclError(f"bad font size {spec[1]!r}") from None
        return Font(str(family), int(size), weight, slant, underline, overstrike).to_wx()
    raise TclError(f"bad font specification {spec!r}")
