"""Tkinter-compatible constants."""

from framework.common import TclError  # noqa: F401

# Widget states
ACTIVE = "active"
NORMAL = "normal"
DISABLED = "disabled"
READONLY = "readonly"

# pack() sides
TOP = "top"
BOTTOM = "bottom"
LEFT = "left"
RIGHT = "right"

# fill() values
NONE = "none"
X = "x"
Y = "y"
BOTH = "both"

# Orientation
HORIZONTAL = "horizontal"
VERTICAL = "vertical"

# Selection modes for listbox/treeview
SINGLE = "single"
BROWSE = "browse"
MULTIPLE = "multiple"
EXTENDED = "extended"

# grid() sticky direction characters
N = "n"
S = "s"
E = "e"
W = "w"
NS = "ns"
EW = "ew"
NSEW = "nsew"

# Boolean-ish constants (Tk uses 1/0; TRUE/FALSE kept for familiarity)
TRUE = 1
FALSE = 0
YES = 1
NO = 0
ON = 1
OFF = 0

# Insert/listbox specials
END = "end"
CHAR = "char"
WORD = "word"
LINE = "line"

# Variable trace modes (trace_add)
TRACE_READ = "read"
TRACE_WRITE = "write"
TRACE_UNSET = "unset"

# Anchor synonyms
CENTER = "center"
NW = "nw"
N = "n"
NE = "ne"
E = "e"
SE = "se"
S = "s"
SW = "sw"
W = "w"

# Relief values
FLAT = "flat"
RAISED = "raised"
SUNKEN = "sunken"
GROOVE = "groove"
RIDGE = "ridge"
SOLID = "solid"

# Cursor compatibility: Tk cursor names -> wx cursor identifiers handled by
# the backend; unknown names produce a CompatibilityWarning.

# Text index marks
INSERT = "insert"
CURRENT = "current"
ANCHOR = "anchor"
ALL = "all"
SEL = "sel"
SEL_FIRST = "sel.first"
SEL_LAST = "sel.last"

# Text/geometry units
PIXELS = "pixels"
LINES = "lines"
DISPLAYLINES = "displaylines"

# ttk-compatible naming used by some apps
JOIN_BEVEL = "bevel"
JOIN_ROUND = "round"
JOIN_MITER = "miter"
CAP_BUTT = "butt"
CAP_PROJECTING = "projecting"
CAP_ROUND = "round"
