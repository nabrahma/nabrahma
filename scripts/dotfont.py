"""
A 5x7 dot-matrix font, drawn as one SVG path of square dots.

Standard library only, so the scheduled stats workflow can use it without
installing anything. Each lit pixel becomes a square `dot` wide inside a
`cell` grid. Adjacent squares are joined into runs for solid lettering.
"""

_GLYPHS = """
& 01100 10010 10100 01000 10101 10010 01101
A 01110 10001 10001 11111 10001 10001 10001
B 11110 10001 10001 11110 10001 10001 11110
C 01110 10001 10000 10000 10000 10001 01110
D 11110 10001 10001 10001 10001 10001 11110
E 11111 10000 10000 11110 10000 10000 11111
F 11111 10000 10000 11110 10000 10000 10000
G 01110 10001 10000 10111 10001 10001 01111
H 10001 10001 10001 11111 10001 10001 10001
I 01110 00100 00100 00100 00100 00100 01110
J 00111 00010 00010 00010 00010 10010 01100
K 10001 10010 10100 11000 10100 10010 10001
L 10000 10000 10000 10000 10000 10000 11111
M 10001 11011 10101 10101 10001 10001 10001
N 10001 11001 10101 10011 10001 10001 10001
O 01110 10001 10001 10001 10001 10001 01110
P 11110 10001 10001 11110 10000 10000 10000
Q 01110 10001 10001 10001 10101 10010 01101
R 11110 10001 10001 11110 10100 10010 10001
S 01111 10000 10000 01110 00001 00001 11110
T 11111 00100 00100 00100 00100 00100 00100
U 10001 10001 10001 10001 10001 10001 01110
V 10001 10001 10001 10001 10001 01010 00100
W 10001 10001 10001 10101 10101 10101 01010
X 10001 10001 01010 00100 01010 10001 10001
Y 10001 10001 01010 00100 00100 00100 00100
Z 11111 00001 00010 00100 01000 10000 11111
0 01110 10001 10011 10101 11001 10001 01110
1 00100 01100 00100 00100 00100 00100 01110
2 01110 10001 00001 00010 00100 01000 11111
3 11110 00001 00001 01110 00001 00001 11110
4 00010 00110 01010 10010 11111 00010 00010
5 11111 10000 11110 00001 00001 10001 01110
6 00110 01000 10000 11110 10001 10001 01110
7 11111 00001 00010 00100 01000 01000 01000
8 01110 10001 10001 01110 10001 10001 01110
9 01110 10001 10001 01111 00001 00010 01100
. 00000 00000 00000 00000 00000 01100 01100
, 00000 00000 00000 00000 01100 00100 01000
: 00000 01100 01100 00000 01100 01100 00000
- 00000 00000 00000 11111 00000 00000 00000
/ 00001 00010 00010 00100 01000 01000 10000
! 00100 00100 00100 00100 00100 00000 00100
? 01110 10001 00001 00010 00100 00000 00100
@ 01110 10001 10111 10101 10111 10000 01110
+ 00000 00100 00100 11111 00100 00100 00000
' 00100 00100 01000 00000 00000 00000 00000
* 00000 00100 10101 01110 10101 00100 00000
"""

FONT = {}
for _line in _GLYPHS.strip().splitlines():
    _ch, *_rows = _line.split()
    FONT[_ch] = _rows
FONT[" "] = ["00000"] * 7


def _n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s or "0"


def width(text, cell):
    """Width of a line in px: 5 cells per glyph and a 1 cell gap between."""
    return max(len(text) * 6 - 1, 0) * cell


def dots(text, x, y, cell=3, dot=None):
    """Path data for `text` with its top-left at (x, y). Unknown glyphs draw as blanks."""
    dot = cell - 1 if dot is None else dot
    out = []
    for i, ch in enumerate(text.upper()):
        rows = FONT.get(ch, FONT[" "])
        for r, bits in enumerate(rows):
            c = 0
            while c < len(bits):
                if bits[c] == "0":
                    c += 1
                    continue
                end = c + 1
                if dot == cell:
                    while end < len(bits) and bits[end] == "1":
                        end += 1
                w = _n((end - c) * dot)
                out.append(f"M{_n(x + (i * 6 + c) * cell)} {_n(y + r * cell)}h{w}v{_n(dot)}h-{w}z")
                c = end
    return "".join(out)


def bitmap(rows, x, y, cell=3, dot=None):
    """Path data for a small picture given as strings of 0/1, for pixel icons."""
    dot = cell - 1 if dot is None else dot
    return "".join(f"M{_n(x + c * cell)} {_n(y + r * cell)}h{_n(dot)}v{_n(dot)}h-{_n(dot)}z"
                   for r, bits in enumerate(rows) for c, b in enumerate(bits) if b == "1")
