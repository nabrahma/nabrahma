"""
Street-signage parts for the link signs and the open-source billboard: a
steel beam, drooping cables, bezels, LED and stripe screens, cracks, and a
spray-paint hand for graffiti.

Standard library only, so the scheduled stats workflow can draw with it too.
Everything here returns SVG strings; nothing is animated in here, so the
callers decide what moves, and keep it to transforms and opacity.
"""

import math
import random

HAZE_TOP, HAZE_BOT = "#10303a", "#0d1117"
STEEL, STEEL_HI, RIM = "#0a0f15", "#1a2733", "#7fe8ff"


def n(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# ------------------------------------------------------------------ haze, beam, cables

def haze(w, h, gid="hz"):
    defs = (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{HAZE_TOP}"/><stop offset=".55" stop-color="#0e1c24"/>'
            f'<stop offset="1" stop-color="{HAZE_BOT}"/></linearGradient>')
    return defs, f'<rect width="{w}" height="{h}" fill="url(#{gid})"/>'


def beam(w, y=8, h=14, x0=0):
    """An I-beam across the top, rim-lit from the haze above, with rivets."""
    out = [f'<rect x="{x0}" y="{y}" width="{w}" height="{h}" fill="{STEEL}"/>',
           f'<rect x="{x0}" y="{y}" width="{w}" height="1.2" fill="{RIM}" opacity=".35"/>',
           f'<rect x="{x0}" y="{y + 3}" width="{w}" height="{h - 6}" fill="{STEEL_HI}" opacity=".55"/>',
           f'<rect x="{x0}" y="{y + h - 1}" width="{w}" height="1" fill="#000" opacity=".6"/>']
    out += [f'<circle cx="{x0 + x}" cy="{y + h / 2}" r="1.3" fill="#2c3d4b"/>' for x in range(10, int(w), 22)]
    return "".join(out)


def cable(x0, y0, x1, y1, sag, width=3.2, rim=True):
    """A heavy cable hanging between two points, with a thin rim of light on top."""
    mx, my = (x0 + x1) / 2, max(y0, y1) + sag
    d = f"M{n(x0)} {n(y0)}Q{n(mx)} {n(my)} {n(x1)} {n(y1)}"
    out = f'<path d="{d}" fill="none" stroke="#03060a" stroke-width="{width}" stroke-linecap="round"/>'
    if rim:
        out += (f'<path d="{d}" fill="none" stroke="{RIM}" stroke-width=".8" stroke-opacity=".22" '
                f'transform="translate(0 -{n(width * .35)})"/>')
    return out


def drop(x, y, dx, length, width=3, curl=0):
    """A cable falling out of a sign and out of frame."""
    d = f"M{n(x)} {n(y)}C{n(x + curl)} {n(y + length * .4)} {n(x + dx - curl)} {n(y + length * .7)} {n(x + dx)} {n(y + length)}"
    return (f'<path d="{d}" fill="none" stroke="#03060a" stroke-width="{width}" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{RIM}" stroke-width=".7" stroke-opacity=".18" transform="translate(-.8 0)"/>')


def rods(x0, x1, y_top, y_bot):
    return "".join(f'<rect x="{n(x - 1.2)}" y="{y_top}" width="2.4" height="{n(y_bot - y_top)}" fill="#05090d"/>'
                   f'<rect x="{n(x - 1.2)}" y="{y_top}" width=".8" height="{n(y_bot - y_top)}" fill="{RIM}" opacity=".25"/>'
                   for x in (x0, x1))


def bezel(x, y, w, h, b=5):
    """The case around a screen: dark metal, a lit top edge, four bolts."""
    bolts = "".join(f'<circle cx="{n(cx)}" cy="{n(cy)}" r="1.1" fill="#2a3a46"/>'
                    for cx in (x + b / 2, x + w - b / 2) for cy in (y + b / 2, y + h - b / 2))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="#080c11"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="1" fill="{RIM}" opacity=".4"/>{bolts}')


def halo(cx, cy, rx, ry, color, gid, op=.35):
    """Light the screen throws into the haze around it."""
    return (f'<radialGradient id="{gid}"><stop offset="0" stop-color="{color}" stop-opacity="{op}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>',
            f'<ellipse cx="{n(cx)}" cy="{n(cy)}" rx="{n(rx)}" ry="{n(ry)}" fill="url(#{gid})"/>')


# ------------------------------------------------------------------ screens

def led_grid(pid, x, y, off, pitch=3, dot=2):
    """An LED matrix: every pixel a lamp, the unlit ones faintly visible."""
    return (f'<pattern id="{pid}" x="{n(x)}" y="{n(y)}" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse">'
            f'<rect width="{dot}" height="{dot}" fill="{off}"/></pattern>')


def columns(pid, x, y):
    """The vertical sub-pixel stripes of a big bright panel, red, green, blue, gap."""
    return (f'<pattern id="{pid}" x="{n(x)}" y="{n(y)}" width="4" height="4" patternUnits="userSpaceOnUse">'
            f'<rect width="1" height="4" fill="#ffd9e6"/><rect x="1" width="1" height="4" fill="#e2fff0"/>'
            f'<rect x="2" width="1" height="4" fill="#dce9ff"/><rect x="3" width="1" height="4" fill="#6f93a6"/></pattern>')


def hstripes(pid, x, y, a, b, period=3):
    """Horizontal scan stripes, for the red sign."""
    return (f'<pattern id="{pid}" x="{n(x)}" y="{n(y)}" width="4" height="{period}" patternUnits="userSpaceOnUse">'
            f'<rect width="4" height="{period}" fill="{a}"/><rect width="4" height="{period / 2:.1f}" fill="{b}"/></pattern>')


def crack(x, y, rng, size=40, color="#ffffff", op=.7):
    """A shattered point with a few long branches."""
    out = []
    for _ in range(rng.randint(5, 8)):
        a = rng.uniform(0, 2 * math.pi)
        px, py = x, y
        pts = [f"{n(px)} {n(py)}"]
        ln = rng.uniform(.4, 1) * size
        for _ in range(rng.randint(2, 4)):
            a += rng.uniform(-.5, .5)
            step = ln / 3
            px, py = px + step * math.cos(a), py + step * math.sin(a)
            pts.append(f"{n(px)} {n(py)}")
        out.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width=".7" stroke-opacity="{op}"/>')
    return "".join(out)


def dead_columns(x, y, w, h, rng, k=3):
    """A few stuck pixel columns, the way a damaged panel fails."""
    cols = ["#ff5fa2", "#5fffb0", "#7fb8ff"]
    return "".join(f'<rect x="{n(x + rng.uniform(0, w))}" y="{n(y)}" width="1" height="{n(h)}" fill="{rng.choice(cols)}" opacity="{rng.uniform(.45, .85):.2f}"/>'
                   for _ in range(k))


# ------------------------------------------------------------------ spray paint

_STROKES = {
    "A": [[(0, 6), (1.8, 0), (3.6, 6)], [(.7, 3.8), (2.9, 3.8)]],
    "B": [[(0, 6), (0, 0), (2.6, 0), (3.4, .8), (3.4, 2), (2.4, 2.9), (0, 2.9)], [(2.4, 2.9), (3.6, 3.8), (3.6, 5.2), (2.6, 6), (0, 6)]],
    "C": [[(3.6, .9), (2.6, 0), (1, 0), (0, 1.5), (0, 4.5), (1, 6), (2.6, 6), (3.6, 5.1)]],
    "D": [[(0, 0), (0, 6), (2.2, 6), (3.6, 4.6), (3.6, 1.4), (2.2, 0), (0, 0)]],
    "E": [[(3.4, 0), (0, 0), (0, 6), (3.4, 6)], [(0, 2.9), (2.6, 2.9)]],
    "F": [[(0, 6), (0, 0), (3.4, 0)], [(0, 2.8), (2.6, 2.8)]],
    "G": [[(3.6, .9), (2.6, 0), (1, 0), (0, 1.5), (0, 4.5), (1, 6), (2.8, 6), (3.6, 5), (3.6, 3.4), (2, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(3.6, 0), (3.6, 6)], [(0, 3), (3.6, 3)]],
    "I": [[(.6, 0), (.6, 6)]],
    "K": [[(0, 0), (0, 6)], [(3.6, 0), (0, 3.6)], [(1.3, 2.5), (3.6, 6)]],
    "L": [[(0, 0), (0, 6), (3.2, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3.4), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (3.6, 6), (3.6, 0)]],
    "O": [[(1.8, 0), (.5, .7), (0, 3), (.5, 5.3), (1.8, 6), (3.1, 5.3), (3.6, 3), (3.1, .7), (1.8, 0)]],
    "P": [[(0, 6), (0, 0), (2.6, 0), (3.6, .8), (3.6, 2.2), (2.6, 3), (0, 3)]],
    "R": [[(0, 6), (0, 0), (2.6, 0), (3.6, .8), (3.6, 2.2), (2.6, 3), (0, 3)], [(1.6, 3), (3.8, 6)]],
    "S": [[(3.5, .8), (2.6, 0), (1, 0), (0, 1), (0, 2.2), (1, 2.9), (2.6, 3.1), (3.6, 3.9), (3.6, 5.1), (2.6, 6), (1, 6), (0, 5.2)]],
    "T": [[(-.2, 0), (3.8, 0)], [(1.8, 0), (1.8, 6)]],
    "U": [[(0, 0), (0, 4.6), (1, 6), (2.6, 6), (3.6, 4.6), (3.6, 0)]],
    "Y": [[(0, 0), (1.8, 3), (3.6, 0)], [(1.8, 3), (1.8, 6)]],
    ".": [[(.4, 5.6), (.6, 6)]],
}
_WIDE = {"I": 1.4, ".": 1.2, "M": 4.6}


def _smooth(pts):
    """A spray hand never makes corners: a quadratic through the midpoints."""
    if len(pts) < 3:
        return "M" + " L".join(f"{n(x)} {n(y)}" for x, y in pts)
    d = [f"M{n(pts[0][0])} {n(pts[0][1])}"]
    for i in range(1, len(pts) - 1):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        d.append(f"Q{n(pts[i][0])} {n(pts[i][1])} {n(mx)} {n(my)}")
    d.append(f"L{n(pts[-1][0])} {n(pts[-1][1])}")
    return "".join(d)


def spray(text, x, y, size, seed=1, lean=.22, spacing=1.15):
    """
    Graffiti: each letter from a few strokes, leaned, jittered, rounded off,
    some baselines bounced, and paint running down from the lowest points.
    Returns (stroke paths, drip paths) for the caller to colour and soften.
    """
    rng = random.Random(seed)
    s = size / 6
    cx = x
    strokes, drips = [], []
    lows = []
    for ch in text.upper():
        if ch == " ":
            cx += s * 2.4
            continue
        g = _STROKES.get(ch)
        if not g:
            continue
        k = rng.uniform(.9, 1.12)
        dy = rng.uniform(-.35, .35) * s
        for st in g:
            pts = []
            for px, py in st:
                X = cx + (px * k + (6 - py) * lean) * s + rng.gauss(0, .1) * s
                Y = y + dy + (py * k - (k - 1) * 6) * s + rng.gauss(0, .1) * s
                pts.append((X, Y))
                if py >= 5.9:
                    lows.append((X, Y))
            strokes.append(_smooth(pts))
        cx += (_WIDE.get(ch, 3.6) * k + spacing) * s
    for X, Y in rng.sample(lows, min(len(lows), max(2, len(lows) // 3))):
        ln = rng.uniform(.5, 2.2) * s
        drips.append(f"M{n(X)} {n(Y)}V{n(Y + ln)}")
        drips.append(f"M{n(X)} {n(Y + ln)}h.01")
    return strokes, drips, cx - x


def spray_svg(text, x, y, size, color, seed=1, width=None, lean=.22, blur_id=None):
    strokes, drips, w = spray(text, x, y, size, seed, lean)
    sw = width or size * .13
    d = "".join(strokes)
    dd = "".join(drips)
    soft = (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{n(sw * 2.2)}" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity=".18" filter="url(#{blur_id})"/>' if blur_id else "")
    return (soft +
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{n(sw)}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{dd}" fill="none" stroke="{color}" stroke-width="{n(sw * .45)}" stroke-linecap="round"/>'
            f'<path d="{"".join(p for p in drips if p.endswith("h.01"))}" fill="none" stroke="{color}" stroke-width="{n(sw * .9)}" stroke-linecap="round"/>'), w


# ------------------------------------------------------------------ city

def towers(w, base, rng, layer, col, ylo, yhi, wcol, wop, cw, ch):
    """
    One depth of pixel skyscrapers: tall slabs with grids of lit windows,
    broken up by two coarser masks so whole floors and columns go dark.
    Returns (defs, svg).
    """
    p = f"w{layer}"
    defs = (f'<pattern id="{p}" width="{cw}" height="{ch}" patternUnits="userSpaceOnUse">'
            f'<rect width="{cw - 2}" height="{ch - 3}" fill="{wcol}"/></pattern>')
    for m, (mw, mh, k) in enumerate(((cw * 5, ch * 7, 9), (cw * 9, ch * 4, 7))):
        rr = random.Random(layer * 10 + m)
        blocks = "".join(f'<rect x="{rr.randrange(0, mw, cw)}" y="{rr.randrange(0, mh, ch)}" width="{cw * rr.randint(1, 3)}" '
                         f'height="{ch * rr.randint(1, 2)}" fill="{col}"/>' for _ in range(k))
        defs += f'<pattern id="{p}m{m}" width="{mw}" height="{mh}" patternUnits="userSpaceOnUse">{blocks}</pattern>'
    out = []
    x = -rng.uniform(0, 30)
    while x < w:
        bw = round(rng.uniform(40, 96) / cw) * cw
        top = rng.uniform(yhi, ylo)
        out.append(f'<rect x="{n(x)}" y="{n(top)}" width="{bw}" height="{n(base - top)}" fill="{col}"/>')
        if rng.random() < .5:
            sw = round(bw * rng.uniform(.35, .6) / cw) * cw
            out.append(f'<rect x="{n(x + (bw - sw) / 2)}" y="{n(top - 16)}" width="{sw}" height="17" fill="{col}"/>')
        if rng.random() < .4:
            out.append(f'<rect x="{n(x + bw * rng.uniform(.3, .7))}" y="{n(top - 44)}" width="2" height="30" fill="{col}"/>')
        if rng.random() < .8:
            inner = f'x="{n(x + 4)}" y="{n(top + 6)}" width="{bw - 8}" height="{n(base - top - 6)}"'
            out.append(f'<g opacity="{wop * rng.uniform(.6, 1.1):.2f}"><rect {inner} fill="url(#{p})"/>'
                       f'<rect {inner} fill="url(#{p}m0)"/><rect {inner} fill="url(#{p}m1)"/></g>')
        x += bw + rng.choice([0, 4, 10, 18])
    return defs, "".join(out)
