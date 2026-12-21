"""PhotoImage compatibility backed by wx.Image / wx.Bitmap.

Supported sources: PNG, JPEG, BMP, GIF (first frame), ICO files, base64
data, and raw file-like objects. Images are kept in DIP space: when a DPI
scale change occurs the bitmap is re-scaled losslessly from the wx.Image
source to avoid blurry rendering.
"""

from __future__ import annotations

import base64
import io
from typing import Optional

import wx

from framework.common import TclError

_FORMATS = {
    "png": wx.BITMAP_TYPE_PNG,
    "jpeg": wx.BITMAP_TYPE_JPEG,
    "jpg": wx.BITMAP_TYPE_JPEG,
    "bmp": wx.BITMAP_TYPE_BMP,
    "gif": wx.BITMAP_TYPE_GIF,
    "ico": wx.BITMAP_TYPE_ICO,
}


class BitmapImage:
    """Tkinter-compatible XBM bitmap image backed by ``wx.Bitmap``."""

    def __init__(self, file=None, data=None, foreground="#000000",
                 background="#ffffff"):
        if file is None and data is None:
            raise TclError("BitmapImage requires either file= or data=")
        if file is not None:
            bitmap = wx.Bitmap(str(file), wx.BITMAP_TYPE_XBM)
        else:
            if isinstance(data, str):
                try:
                    data = base64.b64decode(data)
                except Exception as exc:
                    raise TclError(f"invalid bitmap data: {exc}") from None
            stream = io.BytesIO(bytes(data))
            quiet = wx.LogNull()
            bitmap = wx.Bitmap(stream, wx.BITMAP_TYPE_XBM)
            del quiet
        if not bitmap.IsOk():
            raise TclError("could not decode XBM bitmap data")
        self._bitmap = wx.Bitmap(bitmap.GetWidth(), bitmap.GetHeight(), 32)
        memory = wx.MemoryDC(self._bitmap)
        memory.SetBackground(wx.Brush(_hex_color(background)))
        memory.Clear()
        memory.DrawBitmap(bitmap, 0, 0, True)
        memory.SelectObject(wx.NullBitmap)
        self._width = bitmap.GetWidth()
        self._height = bitmap.GetHeight()

    def width(self) -> int:
        return self._width

    def height(self) -> int:
        return self._height


def _hex_color(color):
    try:
        from framework.tkinter.core import _to_wx_color
        return _to_wx_color(color)
    except Exception:
        return wx.Colour(0, 0, 0)


class PhotoImage:
    """Tkinter-compatible image object for use with Label/Button ``image=``."""

    def __init__(self, file=None, data=None, format: Optional[str] = None,
                 width: Optional[int] = None, height: Optional[int] = None):
        if file is None and data is None:
            raise TclError("PhotoImage requires either file= or data=")
        self._image: Optional[wx.Image] = None
        self._format = (format or "").lower()
        if data is not None:
            self._load_data(data, format)
        else:
            self._load_file(file, format)
        if self._image is None or not self._image.IsOk():
            raise TclError("could not decode image data")
        if width is not None or height is not None:
            self._image.Rescale(
                int(width or self._image.GetWidth()),
                int(height or self._image.GetHeight()),
                wx.IMAGE_QUALITY_HIGH,
            )
        self._zoom_x = 1
        self._zoom_y = 1
        self._subsample_x = 1
        self._subsample_y = 1

    # -- loading -------------------------------------------------------------

    def _load_file(self, file, format: Optional[str]) -> None:
        quiet = wx.LogNull()
        image = wx.Image(file)
        del quiet
        if not image.IsOk():
            raise TclError(f"could not open image file {file!r}")
        self._image = image
        self._source = str(file)

    def _load_data(self, data, format: Optional[str]) -> None:
        if isinstance(data, str):
            try:
                raw = base64.b64decode(data)
            except Exception as exc:
                raise TclError(f"invalid base64 image data: {exc}") from None
        else:
            raw = bytes(data)
        stream = io.BytesIO(raw)
        quiet = wx.LogNull()
        image = wx.Image(stream)
        del quiet
        if not image.IsOk():
            raise TclError("could not decode image data")
        self._image = image
        self._source = "<data>"

    # -- Tk-compatible API -----------------------------------------------------

    def width(self) -> int:
        return self._image.GetWidth()

    def height(self) -> int:
        return self._image.GetHeight()

    def subsample(self, x: int, y: int = 0) -> "PhotoImage":
        y = y or x
        new = self.copy()
        new._image = self._image.Copy()
        target_w = max(1, self._image.GetWidth() // max(1, x))
        target_h = max(1, self._image.GetHeight() // max(1, y))
        if hasattr(new._image, "ResampleNearest"):
            new._image.ResampleNearest(target_w, target_h)
        else:
            new._image.Rescale(target_w, target_h, wx.IMAGE_QUALITY_NEAREST)
        return new

    def zoom(self, x: int, y: int = 0) -> "PhotoImage":
        y = y or x
        new = self.copy()
        new._image = self._image.Copy()
        new._image.Rescale(self._image.GetWidth() * x, self._image.GetHeight() * y,
                           wx.IMAGE_QUALITY_HIGH)
        return new

    def copy(self) -> "PhotoImage":
        clone = object.__new__(PhotoImage)
        clone._image = self._image.Copy() if self._image else None
        clone._format = self._format
        clone._source = getattr(self, "_source", "<copy>")
        clone._zoom_x = self._zoom_x
        clone._zoom_y = self._zoom_y
        clone._subsample_x = self._subsample_x
        clone._subsample_y = self._subsample_y
        return clone

    def transparency_get(self, x: int, y: int) -> bool:
        return self._image.IsTransparent(x, y)

    def transparency_set(self, x: int, y: int, value: bool) -> None:
        if value:
            self._image.SetAlpha(x, y, 0)
        else:
            self._image.SetAlpha(x, y, 255)

    # -- backend ------------------------------------------------------------

    @property
    def image(self) -> wx.Image:
        return self._image

    def scaled_bitmap(self, scale: float = 1.0) -> wx.Bitmap:
        """Bitmap sized for the current DPI scale (DIP dimensions preserved)."""
        if self._image is None:
            raise TclError("image data is no longer available")
        img = self._image
        factor = max(1.0, float(scale))
        if factor != 1.0:
            img = img.Scale(int(img.GetWidth() * factor),
                            int(img.GetHeight() * factor),
                            wx.IMAGE_QUALITY_HIGH)
        return wx.Bitmap(img)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        size = (self._image.GetWidth(), self._image.GetHeight()) if self._image else (0, 0)
        return f"PhotoImage(source={getattr(self, '_source', '?')!r}, size={size})"
