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


# ------------------------------------------------------------------ city and crowd

# ------------------------------------------------------------------ pixel sprites

def png_uri(grid, palette, scale):
    """
    A paletted PNG from a grid of palette indices (0 is transparent), every
    sprite pixel blown up to scale x scale, written with zlib alone.
    """
    import base64
    import struct
    import zlib
    h, w = len(grid), len(grid[0])
    rows = []
    for r in grid:
        line = bytes(v for v in r for _ in range(scale))
        rows += [b"\x00" + line] * scale

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)

    plte = b"".join(bytes(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in palette)
    trns = bytes([0] + [255] * (len(palette) - 1))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 3, 0, 0, 0))
           + chunk(b"PLTE", plte) + chunk(b"tRNS", trns) + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


# palette slots for a figure
EMPTY, BODY, SHADE, GOLD, LED, SCREEN, RIM, RIM2, CLOTH = range(9)


def figure(rng, kind, height, light_side=1):
    """
    A pixel character seen from behind, standing, looking up at the screens.
    Built from simple shapes on a small grid, then rim-lit where its edges face
    the light. Returns (grid, LED pixel positions, screen box or None).
    """
    W = 34
    H = height + 14
    g = [[EMPTY] * W for _ in range(H)]
    cx = W // 2
    ground = H - 1

    def put(x, y, v):
        if 0 <= x < W and 0 <= y < H:
            g[y][x] = v

    def rect(x0, y0, x1, y1, v):
        for y in range(min(y0, y1), max(y0, y1) + 1):
            for x in range(min(x0, x1), max(x0, x1) + 1):
                put(x, y, v)

    def ellipse(ex, ey, rx, ry, v):
        for y in range(int(ey - ry - 1), int(ey + ry + 2)):
            for x in range(int(ex - rx - 1), int(ex + rx + 2)):
                if ((x + .5 - ex) / rx) ** 2 + ((y + .5 - ey) / ry) ** 2 <= 1:
                    put(x, y, v)

    def line(x0, y0, x1, y1, v, t=2):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(steps + 1):
            x = round(x0 + (x1 - x0) * i / steps)
            y = round(y0 + (y1 - y0) * i / steps)
            rect(x, y, x + t - 1, y, v)

    leg = round(height * .38)
    torso = round(height * .36)
    hip = ground - leg
    sh = hip - torso
    sw = rng.choice([14, 15, 16]) + (2 if kind == "armor" else 0)
    lean = rng.choice([-1, 0, 1])          # weight on one leg
    # legs, the weighted one straight under the hip, boots at the bottom
    rect(cx - 4 + lean, hip, cx - 1 + lean, ground, BODY)
    rect(cx + 1 + lean, hip, cx + 4, ground, BODY)
    rect(cx - 5 + lean, ground - 1, cx - 1 + lean, ground, BODY)
    rect(cx + 1 + lean, ground - 1, cx + 5, ground, BODY)
    rect(cx + lean, hip + 2, cx + lean, ground - 2, EMPTY)
    # torso, broad at the shoulders, rounded off at the top
    for y in range(sh, hip + 1):
        t = (y - sh) / max(torso, 1)
        half = sw / 2 - t * 2
        if y == sh:
            half -= 2.5
        elif y == sh + 1:
            half -= .8
        rect(round(cx - half), y, round(cx + half) - 1, y, BODY)
    # a long coat, flaring to the calf, split at the back
    if kind in ("coat", "phone"):
        hem = ground - 4
        for y in range(hip - 2, hem + 1):
            t = (y - hip + 2) / max(hem - hip + 2, 1)
            half = sw / 2 - 2 + t * 3.5
            rect(round(cx - half), y, round(cx + half) - 1, y, BODY)
        rect(cx, hip + 1, cx, hem, SHADE)
        rect(cx - 3, hip - 2, cx + 2, hip - 2, SHADE)           # the belt
    # arms down the sides, hands at the hip, or one in a pocket
    for side in (-1, 1):
        if kind == "phone" and side == 1:
            continue
        ax = cx + side * (sw // 2 - 3) - (1 if side > 0 else 0)
        rect(ax, sh + 3, ax, hip, SHADE)
        if not (kind == "hoodie" and side == -1):
            hx = cx + side * (sw // 2 - 1) - (1 if side > 0 else 0)
            rect(hx - 1, hip + 1, hx + 1, hip + 2, BODY)
    # head, hood or hair, tipped back a little to look up
    hy = sh - 3
    tilt = rng.choice([-1, 0, 0, 1])
    if kind in ("coat", "hoodie", "phone"):
        ellipse(cx + tilt * .5, hy, 4.3, 4.6, BODY)
        put(cx - 1 + tilt, hy - 5, BODY)
        rect(cx - 6, sh - 1, cx + 5, sh, BODY)
        rect(cx - 1 + tilt, hy - 2, cx - 1 + tilt, hy + 3, SHADE)
    else:
        ellipse(cx + tilt * .5, hy - .5, 3.2, 3.6, BODY)
        rect(cx - 1, sh - 1, cx, sh, BODY)
        if kind == "bun":
            ellipse(cx + tilt * .5, hy - 4.6, 1.7, 1.5, BODY)
            rect(cx - 4, sh + 1, cx - 3, sh + 6, BODY)          # hair down the back
        if kind == "cap":
            rect(cx - 4, hy - 2, cx + 3, hy - 2, SHADE)
    leds, screen = [], None
    # gear on the back: a pack with lights, or armour with gold edges
    if kind in ("armor", "pack"):
        rect(cx - 5, sh + 2, cx + 4, sh + 10, SHADE)
        rect(cx - 4, sh + 3, cx + 3, sh + 9, BODY)
        rect(cx - 4, sh + 6, cx + 3, sh + 6, SHADE)
        for x, y in ((cx - 3, sh + 4), (cx + 2, sh + 8)):
            put(x, y, LED)
            leds.append((x, y))
    if kind == "armor":
        rect(cx - sw // 2 + 1, sh + 1, cx - 5, sh + 1, GOLD)
        rect(cx + 4, sh + 1, cx + sw // 2 - 2, sh + 1, GOLD)
        rect(cx - 4, hip, cx + 3, hip, GOLD)
        put(cx - sw // 2 + 2, hip - 4, LED)
        leds.append((cx - sw // 2 + 2, hip - 4))
    # one arm up, filming: shoulder, elbow out, hand over the head
    if kind == "phone":
        s0 = (cx + sw // 2 - 3, sh + 2)
        el = (cx + sw // 2 + 1, sh - 4)
        hd = (cx + sw // 2 - 1, hy - 9)
        line(*s0, *el, BODY)
        line(*el, *hd, BODY)
        rect(hd[0] - 1, hd[1] - 6, hd[0] + 2, hd[1] - 1, BODY)
        rect(hd[0], hd[1] - 5, hd[0] + 1, hd[1] - 2, SCREEN)
        screen = (hd[0], hd[1] - 5, 2, 4)
    # an umbrella held over the head
    if kind == "umbrella":
        top = hy - 11
        for i, half in enumerate((4, 8, 11, 12, 13)):
            rect(cx - half, top + i, cx + half - 1, top + i, CLOTH)
        for x in range(cx - 13, cx + 13, 5):
            rect(x, top + 5, x + 2, top + 5, CLOTH)
        rect(cx, top + 5, cx, sh + 4, BODY)
        rect(cx + 1, sh + 3, cx + 2, sh + 4, BODY)
    # rim light: strong where an edge faces up, softer on the side toward the light
    out = [row[:] for row in g]
    for y in range(H):
        for x in range(W):
            if g[y][x] in (BODY, SHADE, CLOTH):
                up = y == 0 or g[y - 1][x] == EMPTY
                sx = x + light_side
                side = not (0 <= sx < W) or g[y][sx] == EMPTY
                if up:
                    out[y][x] = RIM
                elif side and y < hip:
                    out[y][x] = RIM2
    while all(v == EMPTY for v in out[0]):
        out.pop(0)
        leds = [(x, y - 1) for x, y in leds]
        if screen:
            screen = (screen[0], screen[1] - 1, screen[2], screen[3])
    return out, leds, screen


def figure_palette(light, body="#05070c", strength=.6):
    """Body, shade, gold, red, screen, rim, soft rim, umbrella cloth. strength sets how hard the screens light the edges."""
    def mix(c1, c2, t):
        return "#" + "".join(f"{round(int(c1[i:i + 2], 16) * (1 - t) + int(c2[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))
    shade = mix(body, "#3a5566", .18)
    return ["#000000", body, shade, mix(body, "#c9a03a", .3 + strength * .7), "#ff3348", "#e8fdff",
            mix(body, light, strength), mix(body, light, strength * .45), mix(body, "#5a1a30", .6)]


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
