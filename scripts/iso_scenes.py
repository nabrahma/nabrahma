"""
The isometric pixel-art scenes for the profile: the four links as city
blocks floating in the rain, and the six project rooms.

Each scene is real geometry, built and lit with iso.py, then turned into
square pixels by an SVG filter as it plays, on GitHub's own dark ground. Lettering is the
5x7 dot font, drawn crisp on top. Motion is CSS transforms and opacity only,
so it plays inside GitHub's <img>. No em or en dashes in visible text.
"""

import math
import random

import dotfont
import iso
from iso import (box, prism, cone, sphere, quad, figure, Node, facing_plane, n1,
                 slab, lamp, ground_fx, board_top, board_side)

SINE = "cubic-bezier(.37,0,.63,1)"

REDUCED = """
    @media (prefers-reduced-motion: reduce) {
      * { animation-play-state: paused !important }
    }"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def doc(w, h, label, defs, body, css):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
  <title>{esc(label)}</title>
  <style>
    {css}
    {REDUCED}
  </style>
  <defs>{defs}</defs>
  {body}
</svg>
"""


# ------------------------------------------------------------------ pixel art plumbing

def ptext(text, x, y, cell, fill, cls="", dot=None, op=None):
    """Pixel-font lettering (5x7 dots), drawn crisp over the pixelated scene."""
    c = f' class="{cls}"' if cls else ""
    o = f' opacity="{op}"' if op is not None else ""
    return f'<path{c} d="{dotfont.dots(text, x, y, cell, dot or cell)}" fill="{fill}"{o}/>'


def column(S, x0, y0, x1, y1, depth):
    """The space above a floating block, down to its near edges: where its rain falls."""
    L, R, B = S.p(x0, y1, 0), S.p(x1, y0, 0), S.p(x1, y1, -depth)
    return f"M{L[0]:.0f} 0H{R[0]:.0f}V{R[1]:.0f}L{B[0]:.0f} {B[1]:.0f}L{L[0]:.0f} {L[1]:.0f}Z"


def pixel_doc(W, H, P, label, S, defs, css, scene_pre="", scene_post="", over="", rain="", col=None, rx=0,
              reflect_op=.5, wet_op=.18, ramp=None, gain=4.0, gamma=.66):
    """
    The page's own dark ground, the scene printed as dithered dots P units apart, rain inside the
    scene's own column, and crisp lettering on top.
    """
    d, ground, body, glow = S.render(reflect_op=reflect_op, wet_op=wet_op)
    defs = list(defs) + [d, iso.dither_filter("px", W, H, P, ramp, gain=gain, gamma=gamma)]
    clip = f'<clipPath id="col"><path d="{col}"/></clipPath>' if col else ""
    card = f'<clipPath id="card"><rect width="{W}" height="{H}" rx="{rx}"/></clipPath>' if rx else ""
    rain_svg = f'<g clip-path="url(#col)">{rain}</g>' if col else rain
    inner = (f'<g filter="url(#px)"><rect width="{W}" height="{H}" fill="{iso.PAGE}"/>{scene_pre}{ground}{body}{scene_post}{glow}'
             f'{rain_svg}</g>{over}')
    if rx:
        inner = f'<g clip-path="url(#card)">{inner}</g>'
    return doc(W, H, label, "".join(defs) + clip + card, inner, "\n    ".join(c for c in css if c))


def face_board(S, cx, cy, z0, bw, ph, face, glow, lift=.25, P=2):
    """
    A camera-facing board: its slab and face in the scene, and where its face
    lands on screen (snapped to the pixel grid) for lettering drawn on top.
    """
    px_w = round(bw * 1.414 * S.s)
    z1 = z0 + ph * bw / px_w
    bd = Node((cx - bw * .36, cy - bw * .36, z0, cx + bw * .36, cy + bw * .36, z1))
    board_top(bd, cx, cy, z1, bw, lift)
    facing_plane(bd, cx, cy, z1, bw, face(px_w, ph), px_w, reflect=True, glow=glow)
    board_side(bd, cx, cy, z0, z1, bw, lift)
    S.add(bd)
    x, y, w, h = iso.facing_rect(S, cx, cy, z1, bw, px_w, ph)
    return iso.snap(x, P), iso.snap(y, P), w, h, z1


# ------------------------------------------------------------------ the link signs

LINK_W, LINK_H, LINK_P = 204, 150, 2

TONES = {   # each block printed in its sign's colour, darkest first
    "portfolio": [iso.PAGE, "#2c2e40", "#62667e", "#b4b8cc", "#f4f4fa"],
    "linkedin": [iso.PAGE, "#16245a", "#2f52c0", "#7aa2ff", "#e2eaff"],
    "itch.io": [iso.PAGE, "#3e0e20", "#981c36", "#ff5468", "#ffe2e6"],
    "email": [iso.PAGE, "#0c3020", "#1e7e4c", "#3dff9a", "#dcffe9"],
}

SIGN = {   # board colour, lettering, frame, light it throws
    "portfolio": ("#e9e8f0", "#111118", "#2a2a36", "#e6ecff"),
    "linkedin": ("#060b1e", "#7aa2ff", "#1a2a66", "#4d7dff"),
    "itch.io": ("#c81f3a", "#2a0610", "#5a0716", "#ff3e5e"),
    "email": ("#04140b", "#3dff9a", "#0b4a2a", "#3dff9a"),
}


def link_tile(kind, i):
    """One link as one floating city block with its sign, on black. Each is its own image so each stays a link."""
    W, H, P = LINK_W, LINK_H, LINK_P
    rng = random.Random(40 + i)
    S = iso.Scene(11.5, W / 2, 62)
    S.prefix = f"l{i}"
    S.line_min = P
    css, defs, over = [], [], []
    slab(S, 0, 0, 6, 6)
    S.wet.append([(0, 0, 0), (6, 0, 0), (6, 6, 0), (0, 6, 0)])
    bg, ink, frame, light = SIGN[kind]
    label = {"portfolio": "Portfolio", "linkedin": "LinkedIn", "itch.io": "itch.io", "email": "Email"}[kind]
    word = {"portfolio": "PORTFOLIO", "linkedin": "LINKEDIN", "itch.io": "ITCH.IO", "email": "EMAIL"}[kind]
    sub = {"portfolio": "WORK", "linkedin": "CONNECT", "itch.io": "PLAY", "email": "SAY HI"}[kind]

    def face(w, h):
        return (f'<rect width="{w}" height="{h}" fill="{bg}"/>'
                f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" fill="none" stroke="{frame}" stroke-width="2"/>')

    def sign(cx, cy, z0, legs_from):
        tw = dotfont.width(word, P)
        bw = (tw + 22) / (1.414 * S.s)
        ph = 40
        for t in (-.3, .3):
            lx, ly = cx + t * bw / 1.414, cy - t * bw / 1.414
            S.add(box(lx - .05, ly - .05, legs_from, lx + .05, ly + .05, z0, "#15141d"))
        x, y, w, h, z1 = face_board(S, cx, cy, z0, bw, ph, face, .55 if kind != "portfolio" else .3, P=P)
        over.append(ptext(word, iso.snap(x + (w - tw) / 2, P), y + 6, P, ink))
        sw = dotfont.width(sub, 1)
        over.append(ptext(sub, iso.snap(x + (w - sw) / 2, 1), y + 6 + 7 * P + 3, 1, ink, cls="sub", op=.8))
        S.light((cx + 1.2, cy + 1.2, z0 + .4), light, 2.0, 5)

    if kind == "portfolio":
        # a gallery, lit warm inside, with a light box on its roof
        g = S.add(box(.5, .5, 0, 3.2, 5.5, 2.4, "#3d3a52", top="#2a2838", edge=.12))
        iso.windows(g, "right", .9, 5.1, .25, 2.0, 3, 1, ["#ffe7c4"] * 3, rng, at=3.2, gap=(.18, .1), reflect=True, glow=.35)
        for a, c in ((1.25, "#5b4a6e"), (2.7, "#a2533f"), (4.15, "#3f6a78")):
            g.face([(3.22, a + .5, 1.55), (3.22, a, 1.55), (3.22, a, .95), (3.22, a + .5, .95)], (1, 0, 0), "#000", emit=c, flat=True)
        g.face([(1.4, 5.51, 1.5), (2.3, 5.51, 1.5), (2.3, 5.51, 0), (1.4, 5.51, 0)], (0, 1, 0), "#000", emit="#5a4536", flat=True)
        S.add(box(1.0, 1.2, 2.4, 1.9, 2.0, 2.85, "#4a4860", edge=.12))
        S.light((4.2, 3.0, 1.1), "#ffd9a8", 1.6, 4.2)
        sign(1.9, 3.0, 2.8, 2.4)
        S.add(figure(4.7, 4.7, 0, rng, "#3a3d5a", umbrella="clear"))
        lamp(S, 5.3, 1.1, 2.4)
        S.puddle(4.6, 3.4, 1.0, .55, rng)
    elif kind == "linkedin":
        t = S.add(box(.6, .6, 0, 3.2, 3.2, 4.3, "#2f3349", top="#232638", edge=.12))
        for face_, at in (("right", 3.2), ("left", 3.2)):
            lit = [rng.choice(["#bcd4ff", "#86aaff", None, None, None]) for _ in range(18)]
            iso.windows(t, face_, .8, 3.0, .5, 4.0, 3, 6, lit, rng, at=at, gap=(.35, .45), reflect=True)
        S.add(box(1.7, 1.7, 4.3, 1.78, 1.78, 5.1, "#15141d"))
        bx, by = S.p(1.74, 1.74, 5.15)
        over.append(f'<rect class="blink" x="{iso.snap(bx, P) - P}" y="{iso.snap(by, P) - P}" width="{P * 2}" height="{P * 2}" fill="#ff3b5c"/>')
        S.add(box(4.5, 4.5, 0, 4.62, 4.62, 2.3, "#15141d", edge=.15))
        sign(4.1, 4.1, 2.3, 2.3)
        S.add(figure(5.1, 1.6, 0, rng, "#4c3a50", phone=True))
        S.puddle(2.4, 4.6, 1.2, .6, rng)
    elif kind == "itch.io":
        a = S.add(box(.5, .5, 0, 3.4, 4.8, 2.6, "#3a2c3e", top="#2a2032", edge=.12))
        a.face([(3.41, 4.2, 1.7), (3.41, 1.1, 1.7), (3.41, 1.1, .02), (3.41, 4.2, .02)], (1, 0, 0), "#000", emit="#3a0f2a", flat=True)
        for k in range(4):   # the cabinets inside, screens lit
            y0 = 1.35 + k * .72
            a.face([(3.42, y0 + .45, 1.3), (3.42, y0, 1.3), (3.42, y0, .9), (3.42, y0 + .45, .9)], (1, 0, 0), "#000",
                   emit=["#ff5fc8", "#7fe8ff", "#ffd36b", "#ff4d5e"][k], flat=True, reflect=True)
        a.face([(3.41, 4.6, 2.55), (3.41, .7, 2.55), (3.41, .7, 2.4), (3.41, 4.6, 2.4)], (1, 0, 0), "#000",
               emit="#ff3e8f", flat=True, glow=.9, reflect=True)
        a.face([(.7, 4.81, 2.55), (3.2, 4.81, 2.55), (3.2, 4.81, 2.4), (.7, 4.81, 2.4)], (0, 1, 0), "#000",
               emit="#ff3e8f", flat=True, glow=.9, reflect=True)
        S.light((4.2, 2.6, 1.2), "#ff3e8f", 2.0, 4.5)
        c = S.add(box(4.35, 1.9, 0, 4.85, 2.45, 1.55, "#1e1a2a", top="#141220", edge=.15))
        c.face([(4.86, 2.38, 1.35), (4.86, 1.97, 1.35), (4.86, 1.97, .95), (4.86, 2.38, .95)], (1, 0, 0), "#000",
               emit="#7fe8ff", flat=True, glow=.6, reflect=True)
        sign(1.95, 2.65, 2.95, 2.6)
        S.add(figure(5.2, 4.4, 0, rng, "#34425a"))
        S.puddle(4.5, 3.6, 1.1, .6, rng)
    else:
        # a night kiosk, a post box, someone waiting under the green sign
        k = S.add(box(1.0, 1.0, 0, 3.0, 3.6, 2.1, "#2a3434", top="#1d2526", edge=.12))
        k.face([(3.01, 3.2, 1.6), (3.01, 1.4, 1.6), (3.01, 1.4, .7), (3.01, 3.2, .7)], (1, 0, 0), "#000", emit="#bfffd9", flat=True,
               reflect=True, glow=.3)
        k.face([(1.3, 3.61, 1.5), (2.2, 3.61, 1.5), (2.2, 3.61, 0), (1.3, 3.61, 0)], (0, 1, 0), "#0f1716")
        S.light((3.6, 2.3, 1.2), "#7dffb4", 1.6, 4)
        pb = S.add(box(4.0, 1.1, 0, 4.55, 1.6, 1.15, "#21346a", top="#2d4486", edge=.15))
        pb.face([(4.56, 1.5, .95), (4.56, 1.2, .95), (4.56, 1.2, .88), (4.56, 1.5, .88)], (1, 0, 0), "#05070d")
        sign(2.0, 2.3, 2.45, 2.1)
        S.add(figure(4.4, 4.3, 0, rng, "#5a3f5e", umbrella="#2a6a72", phone=True))
        lamp(S, 5.4, 1.1, 2.3, color="#ffc27a")
        S.puddle(3.2, 4.8, 1.2, .55, rng)

    rain_css, rain = iso.pixel_rain(W, H, 60, rng, P, op=.09)
    sp_css, sp = ground_fx(S, rng, 7)
    css += [rain_css, sp_css,
            ".sub { animation: sub 2.4s steps(1, end) infinite } @keyframes sub { 60% { opacity: .25 } }",
            ".blink { animation: bl 1.6s steps(1, end) infinite } @keyframes bl { 50% { opacity: .1 } }"]
    return pixel_doc(W, H, P, label, S, defs, css, scene_post=sp, over="".join(over), rain=rain,
                     col=column(S, 0, 0, 6, 6, .8), ramp=TONES[kind], gain=4.2)


# ------------------------------------------------------------------ rooms

def room(S, Dx, Dy, Hh, wall="#2a2740", wall2=None, floor="#221f30", cut="#3a3550", t=.28, depth=.45,
         base="#151320", planks=None):
    """
    A cutaway room: a floor slab and the two back walls, their cut tops and
    ends lit in the card's colour like a section drawing.
    """
    fl = box(-t, -t, -depth, Dx, Dy, 0, "#14121c", top=floor, right="#100e17", left="#17151f", edge=.08, layer=-2)
    if planks:
        k = planks
        y = k
        while y < Dy - 1e-6:
            fl.line((0, y, 0), (Dx, y, 0), "#000000", .6, .18)
            y += k
    S.add(fl)
    S.add(box(-t, 0, 0, 0, Dy, Hh, "#100e17", right=wall, top=cut, left=cut))
    S.add(box(0, -t, 0, Dx, 0, Hh, "#100e17", left=wall2 or wall, top=cut, right=cut))
    S.add(box(-t, -t, 0, 0, 0, Hh, "#100e17", top=cut))
    # skirting boards
    S.add(box(0, 0, 0, .06, Dy, .22, base))
    S.add(box(.06, 0, 0, Dx, .06, .22, base))


def wall_plane(nd, wall, a0, z_top, px_w, width_units, svg, glow=0.0, cls=None):
    """Map 2D SVG onto the inside of a back wall: wall 'x' is the wall at x=0, 'y' the one at y=0."""
    k = width_units / px_w
    if wall == "x":
        nd.plane((.015, a0, z_top), (0, -k, 0), (0, 0, -k), svg, glow=glow, cls=cls)
    else:
        nd.plane((a0, .015, z_top), (k, 0, 0), (0, 0, -k), svg, glow=glow, cls=cls)


def night_window(S, wall, a0, a1, z0, z1, rng, gid, px=34, tint="#1b2a58", city=True):
    """
    A window in a back wall: a night city behind glass, rain running down it,
    a frame and a sill. Returns the node and the CSS for its rain.
    """
    w, h = round((a1 - a0) * px), round((z1 - z0) * px)
    parts = [f'<linearGradient id="{gid}s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#05040c"/>'
             f'<stop offset="1" stop-color="{tint}"/></linearGradient>',
             f'<rect width="{w}" height="{h}" fill="url(#{gid}s)"/>']
    if city:
        x = -4
        r = random.Random(gid)
        while x < w:
            bw, top = r.uniform(8, 20), r.uniform(h * .25, h * .7)
            parts.append(f'<rect x="{n1(x)}" y="{n1(top)}" width="{n1(bw)}" height="{n1(h - top)}" fill="#0b0a18"/>')
            for _ in range(int(bw * (h - top) / 40)):
                parts.append(f'<rect x="{n1(x + r.uniform(1, bw - 2))}" y="{n1(r.uniform(top + 2, h - 2))}" width="1.4" height="1.4" '
                             f'fill="{r.choice(["#ffb860", "#ff5fc8", "#7fe8ff", "#5a4a8a"])}" opacity=".8"/>')
            x += bw + r.uniform(0, 4)
    streaks = "".join(f"M{n1(rng.uniform(0, w))} {n1(rng.uniform(-h, h))}v{n1(rng.uniform(3, 8))}" for _ in range(int(w * h / 90)))
    parts.append(f'<g class="{gid}r"><path d="{streaks}" stroke="#c8d4ff" stroke-opacity=".35" stroke-width=".7"/>'
                 f'<path d="{streaks}" transform="translate(0 {h})" stroke="#c8d4ff" stroke-opacity=".35" stroke-width=".7"/></g>')
    parts.append(f'<rect x="{n1(w / 2 - 1)}" width="2" height="{h}" fill="#0e0c16"/>'
                 f'<rect y="{n1(h * .45)}" width="{w}" height="2" fill="#0e0c16"/>'
                 f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" fill="none" stroke="#0e0c16" stroke-width="3"/>')
    clip = f'<clipPath id="{gid}c"><rect width="{w}" height="{h}"/></clipPath>'
    svg = f'<defs>{clip}</defs><g clip-path="url(#{gid}c)">{"".join(parts)}</g>'
    css = f".{gid}r {{ animation: {gid}r 1.4s linear infinite }} @keyframes {gid}r {{ from {{ transform: translateY(-{h}px) }} to {{ transform: translateY(0) }} }}"
    if wall == "x":
        nd = Node((0, a0, z0, .05, a1, z1))
        wall_plane(nd, "x", a1, z1, w, a1 - a0, svg)
        nd.add(box(0, a0 - .05, z0 - .12, .22, a1 + .05, z0, "#2a2636", top="#3a3548"))
    else:
        nd = Node((a0, 0, z0, a1, .05, z1))
        wall_plane(nd, "y", a0, z1, w, a1 - a0, svg)
        nd.add(box(a0 - .05, 0, z0 - .12, a1 + .05, .22, z0, "#2a2636", top="#3a3548"))
    S.add(nd)
    return css


CARD_P = 2.5


RAMPS = {   # each card printed in its own colour family, darkest first (the first is the page)
    "ps2cc": [iso.PAGE, "#2e0c2e", "#7e1444", "#d8306c", "#f2b4ec"],
    "shortcircuit": [iso.PAGE, "#2e0812", "#76101e", "#e02434", "#fcdcde"],
    "realworn": [iso.PAGE, "#4a2420", "#7a5aa6", "#4fae9c", "#dff2e8"],
    "realdust": [iso.PAGE, "#1c2352", "#3a4a9e", "#8a9ae2", "#e8ecff"],
    "swayfield": [iso.PAGE, "#12301e", "#2f6e48", "#6abf7a", "#e2ffd4"],
    "realindex": [iso.PAGE, "#1a26a0", "#2b3bd8", "#8a96ff", "#f4f4ff"],
}

GAINS = {"ps2cc": 2.5, "shortcircuit": 4.0, "realworn": 1.15, "realdust": 3.3, "swayfield": 1.6, "realindex": 4.0}


def card_doc(W, H, S, defs, css, over, label, name, tag, meta, ink, scene_post="", soft="#8f8aa8", gain=4.0,
             rain="", col=None):
    """A project card: the scene printed on the page colour, its name and tag in pixel type."""
    colophon = (ptext(name.upper(), 18, H - 36, 2, ink)
                + ptext(tag.upper(), 18, H - 17, 1.25, soft)
                + ptext(meta, W - 18 - dotfont.width(meta, 1.25), 16, 1.25, soft))
    return pixel_doc(W, H, CARD_P, label, S, defs, css, scene_post=scene_post, over=over + colophon, rx=10,
                     reflect_op=.45, wet_op=.12, ramp=RAMPS[name.lower()], gain=GAINS.get(name.lower(), gain),
                     rain=rain, col=col)


# ------------------------------------------------------------------ PS2CC

def _ps2_char(S, x, y, k, T):
    """
    A low-poly character on a turntable. Each attribute the menu changes has
    two versions; CSS swaps them at the moment the menu does.
    """
    g = Node()
    # (attribute, change time in s) in menu order
    sk = ("#e0b49a", "#9a6a52")
    jk = ("#b0203f", "#2e8c7e")
    hz = 0.0

    def two(attr, a, b):
        a.wrap = f'class="{attr}0"'
        b.wrap = f'class="{attr}1"'
        g.add(a, b)

    lz = .95 * k
    for s in (-1, 1):   # boots and legs
        g.add(box(x - .1 * k + s * .14 * k - .07 * k, y - .12 * k, hz, x - .1 * k + s * .14 * k + .13 * k, y + .16 * k, .2 * k, "#1a1418", edge=.12))
        g.add(box(x - .1 * k + s * .14 * k - .06 * k, y - .08 * k, .2 * k, x - .1 * k + s * .14 * k + .12 * k, y + .1 * k, lz, "#262838", edge=.1))
    tz = lz + .75 * k
    # jacket: build changes its width, jacket changes its colour
    for bi, wd in enumerate((.26, .34)):
        for ji, jc in enumerate(jk):
            jb = Node()
            jb.add(box(x - wd * k, y - .14 * k, lz - .1 * k, x + wd * k, y + .16 * k, tz, jc, edge=.18))
            jb.add(box(x - (wd + .11) * k, y - .1 * k, lz + .05 * k, x - wd * k, y + .12 * k, tz - .05 * k, jc, edge=.1))
            jb.add(box(x + wd * k, y - .1 * k, lz + .05 * k, x + (wd + .11) * k, y + .12 * k, tz - .05 * k, jc, edge=.1))
            jb.add(box(x - .12 * k, y - .08 * k, tz - .1 * k, x + .12 * k, y + .14 * k, tz + .04 * k, "#f2e8f4", edge=.1))  # collar
            jb.wrap = f'class="j{ji}b{bi}"'
            g.add(jb)
    nz = tz + .08 * k
    # head: shape and skin
    for hi, (hw, hh) in enumerate(((.15, .34), (.18, .3))):
        for si, sc in enumerate(sk):
            hd = box(x - hw * k, y - .14 * k, nz, x + hw * k, y + .16 * k, nz + hh * k, sc, edge=.15)
            hd.add(box(x - hw * k + .02, y + .16 * k, nz + hh * k * .45, x - hw * k + .09 * k, y + .17 * k, nz + hh * k * .62, "#1a1418"))
            hd.add(box(x + hw * k - .09 * k, y + .16 * k, nz + hh * k * .45, x + hw * k - .02, y + .17 * k, nz + hh * k * .62, "#1a1418"))
            hd.wrap = f'class="h{hi}s{si}"'
            g.add(hd)
    top = nz + .34 * k
    # hair: a short cut, or long with a fringe
    h0 = Node()
    h0.add(box(x - .19 * k, y - .17 * k, top - .04 * k, x + .19 * k, y + .12 * k, top + .1 * k, "#2a1a22", edge=.15))
    for sx in (-.12, 0, .12):
        h0.add(box(x + (sx - .05) * k, y - .05 * k, top + .1 * k, x + (sx + .05) * k, y + .05 * k, top + .2 * k, "#2a1a22"))
    h1 = Node()
    h1.add(box(x - .21 * k, y - .2 * k, top - .04 * k, x + .21 * k, y + .14 * k, top + .08 * k, "#e8c86a", edge=.15))
    h1.add(box(x - .22 * k, y - .2 * k, nz + .02, x + .22 * k, y - .08 * k, top, "#e8c86a"))
    h0.wrap, h1.wrap = 'class="r0"', 'class="r1"'
    g.add(h0, h1)
    S.add(g)
    return g


def ps2cc():
    W, H, T = 590, 300, 10
    rng = random.Random(21)
    S = iso.Scene(18, 305, 116, ambient="#2a2650", amb=.55)
    S.prefix = "p"
    css, defs = [], []
    Dx, Dy, Hh = 10, 7.5, 4.4
    room(S, Dx, Dy, Hh, wall="#2b2846", wall2="#332d4e", floor="#3a1c2e", cut="#ecace8", planks=None)
    # a rug under the turntable
    S.add(quad([(3.6, 2.6, .005), (8.2, 2.6, .005), (8.2, 6.4, .005), (3.6, 6.4, .005)], (0, 0, 1), "#2a1430", layer=-1))
    # the CRT on its stand, the console beside it
    S.add(box(0, 1.3, 0, 1.3, 4.3, .8, "#2a1f2e", top="#33283a", edge=.12))
    crt = box(.08, 1.7, .8, 1.5, 3.7, 2.3, "#23202c", top="#2c2836", edge=.15)
    menu = ''.join(f'<rect x="8" y="{6 + r * 9}" width="{24 + (r * 13) % 14}" height="6" fill="#bff5ea" opacity=".75"/>' for r in range(5))
    scr = (f'<rect width="70" height="52" fill="#0c2a32"/><rect width="70" height="52" fill="#6fe3d0" opacity=".08"/>{menu}'
           f'<rect class="sel2" x="4" y="4" width="40" height="10" fill="#ec6cc8" opacity=".6"/>'
           f'<rect x="44" y="10" width="20" height="34" fill="#ecace8" opacity=".25"/>')
    crt.plane((1.512, 3.55, 2.15), (0, -1.7 / 70, 0), (0, 0, -1.25 / 52), scr, glow=.5, cls="crt")
    S.add(crt)
    S.light((2.6, 2.7, 1.6), "#5fe0cc", 2.4, 6.5)
    ps = box(.2, 3.85, .8, .95, 4.15, 1.62, "#121118", edge=.2)
    ps.face([(.96, 4.1, 1.5), (.96, 3.9, 1.5), (.96, 3.9, 1.47), (.96, 4.1, 1.47)], (1, 0, 0), "#000", emit="#3a7bff", flat=True, glow=.8)
    S.add(ps)
    S.add(box(2.4, 3.9, 0, 2.85, 4.3, .09, "#2c2a34", edge=.2))   # the controller
    cable = iso.Node((.9, 3.9, 0, 2.5, 4.2, .02), layer=-1)
    cable.line((.95, 4.0, .8), (1.3, 4.05, .02), "#0c0b10", 1.2)
    cable.line((1.3, 4.05, .02), (2.4, 4.1, .02), "#0c0b10", 1.2)
    S.add(cable)
    # a shelf of games on the left wall
    S.add(box(0, 4.7, 2.55, .5, 7.2, 2.65, "#4a3640", edge=.15))
    for j, c in enumerate(["#ec6cc8", "#2e8c7e", "#e8c86a", "#5a6aff", "#b0203f", "#bff5ea", "#7a4ab0", "#ff9a5a"]):
        S.add(box(.06, 4.85 + j * .27, 2.65, .42, 4.85 + j * .27 + .2, 3.05 + (j % 3) * .06, c, edge=.12))
    # the bed and a poster over it, the window
    S.add(box(5.6, 0, 0, 9.9, 2.4, .45, "#3a2a33", edge=.12))
    S.add(box(5.7, .05, .45, 9.8, 2.3, .78, "#cfc6d8", edge=.1))
    S.add(box(6.9, .05, .78, 9.85, 2.38, .9, "#b0203f", edge=.15))
    S.add(box(5.85, .3, .78, 6.65, 2.0, 1.0, "#efe9f3", edge=.15))
    poster = Node((6.4, 0, 1.8, 8.6, .05, 3.8))
    poster_svg = ('<rect width="66" height="60" fill="#120a1e"/><rect x="3" y="3" width="60" height="54" fill="#2a0f36"/>'
                  f'<path d="{dotfont.dots("CC", 12, 9, 3.4, 2.8)}" fill="#ecace8"/>'
                  '<rect x="10" y="40" width="46" height="2" fill="#6fe3d0"/><rect x="10" y="45" width="30" height="2" fill="#6fe3d0" opacity=".6"/>')
    wall_plane(poster, "y", 6.6, 3.7, 66, 1.95, poster_svg)
    S.add(poster)
    css.append(night_window(S, "y", 2.0, 4.4, 1.5, 3.5, rng, "pw"))
    S.light((3.2, 1.2, 2.6), "#7a8cff", 1.1, 4.5)
    # the bean bag, the lamp in the corner
    S.add(sphere(2.5, 6.1, .32, .72, "#2e8c7e", rings=4, segs=9, rz=.36))
    S.add(box(9.3, 2.6, 0, 9.9, 3.2, .6, "#3a2a33", edge=.12))
    S.add(prism(9.6, 2.9, .6, 1.2, .05, 6, "#141218"))
    S.add(cone(9.6, 2.9, 1.15, 1.5, .28, 8, "#e8c86a", emit="#6a4a1a"))
    S.light((9.4, 3.2, 1.2), "#ffb860", 1.4, 3.5)
    # the turntable and the character on it
    S.add(prism(5.8, 4.5, 0, .16, 1.15, 12, "#1c1826", top="#2a2436", emit=None))
    ring = Node((4.6, 3.3, .16, 7.0, 5.7, .17))
    ring.face([(5.8 + 1.0 * math.cos(a), 4.5 + 1.0 * math.sin(a), .165) for a in [i * math.pi / 12 for i in range(24)]],
              (0, 0, 1), "#000", emit="#ec6cc8", op=.35, glow=.6)
    S.add(ring)
    ch = _ps2_char(S, 5.8, 4.5, 1.55, T)
    S.light((7.6, 6.6, 3.0), "#ecace8", .9, 6)

    # the wireframe pass that sweeps the character after each change
    wire = S.outline(ch)
    bx = S._ranges(ch.bbox())
    y_top, y_bot = bx[2] + bx[0] * .5, bx[5] - bx[0] * .5
    x0s, x1s = bx[0] - 4, bx[1] + 4
    band = 20
    defs.append(f'<mask id="wm"><rect class="band" x="{n1(x0s)}" y="{n1(y_top - band)}" width="{n1(x1s - x0s)}" height="{band}" fill="#fff"/></mask>')
    post = f'<g mask="url(#wm)"><path d="{wire}" fill="none" stroke="#ffe8fa" stroke-width="2.5" stroke-linejoin="round"/></g>'

    # the creator menu, as the screen shows it, in the console's own type
    rows = [("HEAD", "04", "05"), ("HAIR", "11", "12"), ("JACKET", "07", "08"), ("SKIN", None, None), ("BUILD", None, None)]
    MX, MY, RH = 18, 26, 17.5
    PINK, TXT = "#ecace8", "#d9d2ea"
    hud = [f'<rect x="{MX}" y="{MY}" width="160" height="{34 + RH * 5}" fill="#07040e" stroke="{PINK}" stroke-opacity=".4"/>',
           ptext("CREATE: CHARACTER", MX + 10, MY + 9, 1.25, PINK),
           f'<rect x="{MX + 10}" y="{MY + 21}" width="20" height="2.5" fill="{PINK}"/>',
           f'<rect class="sel" x="{MX + 4}" y="{MY + 27}" width="152" height="{RH - 3}" fill="#b0203f"/>']
    tri = lambda x, y, d: f'<path d="M{x} {y}l{-3 * d} 3.5l{3 * d} 3.5z" fill="{PINK}" opacity=".6"/>'
    for r, (name, a, b) in enumerate(rows):
        yy = MY + 31 + r * RH
        hud.append(ptext(name, MX + 10, yy, 1.5, TXT))
        if a:
            hud.append(tri(MX + 100, yy + 1.5, 1) + tri(MX + 140, yy + 1.5, -1)
                       + ptext(a, MX + 111, yy, 1.5, "#ffe8fa", cls=f"v{r}a") + ptext(b, MX + 111, yy, 1.5, "#ffe8fa", cls=f"v{r}b"))
        else:
            hud.append(f'<rect x="{MX + 96}" y="{yy + 2}" width="52" height="7" fill="none" stroke="{PINK}" stroke-opacity=".5"/>'
                       f'<rect class="sl{r}" x="{MX + 98}" y="{yy + 4}" width="48" height="3" fill="{PINK}"/>')
    # the timeline: row r is selected from 2r to 2r+2 s, and its value changes at 2r+1 s
    pct = lambda s: f"{100 * s / T:.2f}%"
    keys = "".join(f"{pct(2 * r)} {{ transform: translateY({r * RH}px) }} {pct(2 * r + 1.8)} {{ transform: translateY({r * RH}px) }} " for r in range(5))
    css += [f".sel {{ animation: sel {T}s steps(1, end) infinite }} @keyframes sel {{ {keys} 100% {{ transform: translateY(0) }} }}",
            f".band {{ animation: band {T}s linear infinite }} @keyframes band {{ "
            + " ".join(f"{pct(2 * r + 1)} {{ transform: translateY(0) }} {pct(2 * r + 1.7)} {{ transform: translateY({n1(y_bot - y_top + band)}px) }} "
                       f"{pct(2 * r + 1.71)} {{ transform: translateY(0) }}" for r in range(5)) + " }"]
    for r in range(3):
        css.append(f".v{r}a {{ animation: v{r}a {T}s steps(1, end) infinite }} @keyframes v{r}a {{ {pct(2 * r + 1)} {{ opacity: 0 }} }}"
                   f".v{r}b {{ animation: v{r}b {T}s steps(1, end) infinite; opacity: 0 }} @keyframes v{r}b {{ {pct(2 * r + 1)} {{ opacity: 1 }} 100% {{ opacity: 1 }} }}")
    css.append(f".sl3 {{ transform-origin: {MX + 98}px 0; animation: sl3 {T}s steps(6, end) infinite }} @keyframes sl3 {{ 0%, {pct(7)} {{ transform: scaleX(.62) }} {pct(7.6)}, 100% {{ transform: scaleX(.3) }} }}"
               f".sl4 {{ transform-origin: {MX + 98}px 0; animation: sl4 {T}s steps(6, end) infinite }} @keyframes sl4 {{ 0%, {pct(9)} {{ transform: scaleX(.38) }} {pct(9.6)}, 100% {{ transform: scaleX(.72) }} }}")
    # which version of each part shows, in step with the menu
    def show(cls, on_from, on_to):
        if on_from >= T:
            return f".{cls} {{ display: none }}"
        return (f".{cls} {{ animation: {cls} {T}s steps(1, end) infinite; opacity: {1 if on_from == 0 else 0} }} "
                f"@keyframes {cls} {{ 0% {{ opacity: {1 if on_from == 0 else 0} }} {pct(on_from)} {{ opacity: 1 }} "
                f"{pct(on_to)} {{ opacity: {1 if on_to >= T else 0} }} }}")
    css += [show("h0s0", 0, 1), show("h1s0", 1, 7), show("h1s1", 7, T), show("h0s1", T, T),
            show("r0", 0, 3), show("r1", 3, T),
            show("j0b0", 0, 5), show("j1b0", 5, 9), show("j1b1", 9, T), show("j0b1", T, T)]
    css.append(".crt { animation: crt 4s steps(1, end) infinite } @keyframes crt { 50% { opacity: .85 } 52% { opacity: 1 } }")
    return card_doc(W, H, S, defs, css, "".join(hud),
                    "PS2CC. A PS2-era character creator for Unity, in isometric pixel art: a bedroom at night where the menu on the CRT "
                    "steps through head, hair, jacket, skin and build, and the character on the turntable rebuilds with each change "
                    "while a wireframe pass sweeps its low-poly mesh.",
                    "PS2CC", "characters from another era.", "TRIS 12K / UNITY", "#ecace8", scene_post=post)


# ------------------------------------------------------------------ ShortCircuit

def shortcircuit():
    W, H, T = 400, 300, 14
    rng = random.Random(5)
    S = iso.Scene(20, 196, 120, ambient="#2a2240", amb=.5)
    S.prefix = "s"
    css, defs = [], []
    Dx, Dy, Hh = 7, 6, 4.0
    room(S, Dx, Dy, Hh, wall="#231d2e", wall2="#2a2234", floor="#1c1822", cut="#ff4d5e", planks=.5)
    # the desk along the left wall, a red strip under it
    desk = box(0, .8, .9, 1.7, 5.4, 1.0, "#2c2630", top="#3a3240", edge=.18)
    desk.face([(1.71, 5.3, .88), (1.71, .9, .88), (1.71, .9, .84), (1.71, 5.3, .84)], (1, 0, 0), "#000", emit="#ff2a44", flat=True, glow=.9)
    S.add(desk)
    for ly in (.9, 5.2):
        S.add(box(1.4, ly, 0, 1.6, ly + .15, .9, "#1a161e"))
    S.light((2.4, 3.1, .5), "#ff2a44", 1.0, 3.2)
    # the session on a wide monitor, and the watchlist on a narrow one
    C = [2.6, 3.9, 3.4, 4.8, 5.9, 5.3, 6.9, 8.0, 7.4, 8.9, 10.3, 11.8, 13.4, 15.6, 14.0, 14.8, 13.8, 14.3, 12.6,
         11.9, 12.3, 11.2, 10.5, 10.9, 9.8, 9.3, 9.6, 8.7, 8.2, 8.5, 7.8]
    V = [9, 6, 5, 6, 7, 5, 8, 9, 6, 9, 11, 12, 14, 16, 13, 8, 6, 5, 10, 7, 5, 6, 5, 4, 5, 4, 3, 4, 3, 3, 3]
    cw, chh = 160, 74
    vw, acc_pv, acc_v = [], 0, 0
    for c, v in zip(C, V):
        acc_pv += c * v
        acc_v += v
        vw.append(acc_pv / acc_v)
    px = lambda i: 8 + i * (cw - 16) / (len(C) - 1)
    py = lambda p: 6 + (18.5 - p) / 18.5 * (chh - 22)
    price = "M" + "L".join(f"{n1(px(i))} {n1(py(c))}" for i, c in enumerate(C))
    vwap = "M" + "L".join(f"{n1(px(i))} {n1(py(v))}" for i, v in enumerate(vw))
    vols = "".join(f'<rect x="{n1(px(i) - 2.4)}" y="{n1(chh - 4 - v * .9)}" width="4.8" height="{n1(v * .9)}" fill="#ff4d5e" opacity=".5"/>' for i, v in enumerate(V))
    trig = py(13.5)
    chart = (f'<rect width="{cw}" height="{chh}" fill="#08050a"/>'
             + f'<g clip-path="url(#srev)"><path d="{vwap}" fill="none" stroke="#6a8cff" stroke-width="4"/>'
             f'<path d="{price}" fill="none" stroke="#ff4d5e" stroke-width="5.5" stroke-linejoin="round"/>{vols}</g>'
             f'<path class="sa2" d="M{n1(px(13))} {n1(trig)}H{cw - 6}" stroke="#fcdcde" stroke-width="3.5" stroke-dasharray="7 6"/>'
             f'<circle class="sa1" cx="{n1(px(14))}" cy="{n1(py(15.6) - 4)}" r="7" fill="none" stroke="#fcdcde" stroke-width="3.5"/>'
             f'<rect class="sa3" x="{n1(px(18) - 4)}" y="{n1(trig + 6)}" width="34" height="14" fill="#ff4d5e"/>'
             f'<rect x="2" y="2" width="{cw - 4}" height="{chh - 4}" fill="none" stroke="#3a0e1c" stroke-width="5"/>')
    defs.append(f'<clipPath id="srev"><rect class="rev" x="0" y="0" width="{cw}" height="{chh}"/></clipPath>')
    mon = box(.25, 1.25, 1.2, .45, 4.75, 2.85, "#16131a", edge=.2)
    mon.plane((.452, 4.68, 2.78), (0, -3.36 / cw, 0), (0, 0, -1.55 / chh), chart, glow=.25)
    S.add(box(.25, 2.8, 1.0, .4, 3.2, 1.2, "#16131a"))
    S.add(mon)
    side = box(.25, 4.95, 1.1, .42, 5.75, 2.55, "#16131a", edge=.2)
    rows = "".join(f'<rect x="4" y="{5 + r * 7}" width="{10 + (r * 7) % 14}" height="3" fill="#fcdcde" opacity=".5"/>'
                   f'<rect x="28" y="{5 + r * 7}" width="8" height="3" fill="{"#ff4d5e" if r % 3 else "#22c08a"}"/>' for r in range(9))
    side.plane((.422, 5.7, 2.5), (0, -.7 / 40, 0), (0, 0, -1.35 / 70), f'<rect width="40" height="70" fill="#08050a"/>{rows}'
               f'<rect class="scan" x="2" y="3" width="36" height="6" fill="#ff4d5e" opacity=".25"/>', glow=.2)
    S.add(side)
    S.light((2.0, 3.0, 2.1), "#ffd0d6", 1.5, 5.5)
    # keyboard, mouse, a mug that is still warm
    kb = box(.55, 2.2, 1.0, 1.0, 3.9, 1.05, "#1e1a22", edge=.2)
    kb.face([(1.01, 3.85, 1.04), (1.01, 2.25, 1.04), (1.01, 2.25, 1.01), (1.01, 3.85, 1.01)], (1, 0, 0), "#000", emit="#ff2a44", flat=True)
    S.add(kb)
    S.add(box(.7, 4.2, 1.0, .9, 4.35, 1.05, "#26222c"))
    S.add(prism(1.2, 1.4, 1.0, 1.32, .13, 8, "#e8e2ec"))
    # the chair, turned to the screens
    S.add(prism(2.4, 3.1, 0, .12, .5, 5, "#121016"))
    S.add(box(2.36, 3.06, .12, 2.44, 3.14, .55, "#121016"))
    S.add(box(2.0, 2.7, .55, 2.8, 3.5, .7, "#2a2230", edge=.15))
    S.add(box(2.7, 2.75, .7, 2.85, 3.45, 1.75, "#2a2230", edge=.18))
    # the window, the city, a plant, a server humming in the corner
    css.append(night_window(S, "y", 2.6, 5.6, 1.4, 3.4, rng, "sw", tint="#3a1020"))
    S.light((4.1, 1.0, 2.4), "#ff6a8a", .9, 4.5)
    srv = box(5.8, .1, 0, 6.8, .9, 1.9, "#17141c", edge=.18)
    for k in range(6):
        srv.face([(5.9, .91, 1.7 - k * .25), (6.7, .91, 1.7 - k * .25), (6.7, .91, 1.62 - k * .25), (5.9, .91, 1.62 - k * .25)],
                 (0, 1, 0), "#0b0a0e")
        srv.face([(6.55, .915, 1.68 - k * .25), (6.62, .915, 1.68 - k * .25), (6.62, .915, 1.64 - k * .25), (6.55, .915, 1.64 - k * .25)],
                 (0, 1, 0), "#000", emit=["#22c08a", "#ff4d5e"][k % 2], flat=True, cls=f"led{k % 3}")
    S.add(srv)
    S.add(box(5.9, 5.0, 0, 6.5, 5.6, .55, "#3a2a2a", edge=.15))
    for a in range(5):
        S.add(cone(6.2 + .2 * math.cos(a * 1.3), 5.3 + .2 * math.sin(a * 1.3), .55, 1.3 + .1 * a, .25, 4, "#1f4a3a", rot=a))
    st_defs, st_css, st = iso.steam(S, 1.2, 1.4, 1.32, rng, n=5, cls="mst", color="#ffd0d6", dur=4, rise=22, size=.5, peak=.3)
    defs.append(st_defs)
    # timeline: the session plays out, then the four proofs
    pct = lambda s: f"{100 * s / T:.2f}%"
    css += [f".rev {{ transform-origin: 0 0; animation: rev {T}s linear infinite }} @keyframes rev {{ 0% {{ transform: scaleX(0) }} {pct(9)} {{ transform: scaleX(1) }} 100% {{ transform: scaleX(1) }} }}",
            f".sa1 {{ animation: sa1 {T}s steps(1, end) infinite; opacity: 0 }} @keyframes sa1 {{ {pct(4.2)} {{ opacity: 1 }} {pct(13.5)} {{ opacity: 0 }} }}",
            f".sa2 {{ animation: sa2 {T}s steps(1, end) infinite; opacity: 0 }} @keyframes sa2 {{ {pct(4.8)} {{ opacity: 1 }} {pct(13.5)} {{ opacity: 0 }} }}",
            f".sa3 {{ animation: sa3 {T}s steps(1, end) infinite; opacity: 0 }} @keyframes sa3 {{ {pct(5.6)} {{ opacity: 1 }} {pct(13.5)} {{ opacity: 0 }} }}",
            ".scan { animation: scan 2.4s steps(9, end) infinite } @keyframes scan { to { transform: translateY(63px) } }",
            ".led0 { animation: led 1.1s steps(1, end) infinite } .led1 { animation: led 1.7s steps(1, end) infinite } "
            ".led2 { animation: led .8s steps(1, end) infinite } @keyframes led { 50% { opacity: .2 } }", st_css]
    proofs = ["SETUP", "FILL", "STOP", "STATE"]
    RED, PALE = "#ff4d5e", "#fcdcde"
    hud = [ptext("1 OF 2,400 SYMBOLS", 18, 16, 1.25, PALE, op=.75)]
    for k, p in enumerate(proofs):
        x = W - 150 + (k % 2) * 66
        y = H - 46 + (k // 2) * 18
        hud.append(f'<rect x="{x + .75}" y="{y + .75}" width="9" height="9" fill="none" stroke="{RED}" stroke-width="1.5"/>'
                   f'<rect class="pf{k}" x="{x + 3}" y="{y + 3}" width="4.5" height="4.5" fill="{RED}"/>'
                   + ptext(p, x + 16, y + 1, 1.25, PALE))
        css.append(f".pf{k} {{ animation: pf{k} {T}s steps(1, end) infinite; opacity: 0 }} @keyframes pf{k} {{ {pct(9.4 + k * .9)} {{ opacity: 1 }} {pct(13.6)} {{ opacity: 0 }} }}")
    return card_doc(W, H, S, defs, css, "".join(hud),
                    "ShortCircuit. A live trading engine, in isometric pixel art: a desk at 3am where one session plays out on the "
                    "monitor, a stock stretching far above VWAP, rejecting at the high, then breaking its trigger to arm a short, and "
                    "only then are setup, fill, stop and state each proved.",
                    "ShortCircuit", "proves it, or it doesn't trade.", "NSE / LIVE", RED, scene_post=st)


# ------------------------------------------------------------------ RealWorn

def _wear_face(gid, w, h, strokes, T, shade, light=None):
    """
    One wall face as layers: brick, then primer, then paint. The brush path
    eats holes through the paint, and smaller ones through the primer, so a
    rim of primer is left around every patch of brick.
    """
    BR, MORTAR, PRIMER, PAINT = "#6a3228", "#24181a", "#7a5aa6", "#4fae9c"
    pct = lambda s: f"{100 * s / T:.2f}%"
    defs = (f'<pattern id="{gid}b" width="20" height="10" patternUnits="userSpaceOnUse">'
            f'<rect width="20" height="10" fill="{MORTAR}"/><rect x="0" y="0" width="17.5" height="7.5" fill="{BR}"/>'
            f'<rect x="0" y="0" width="17.5" height="2.5" fill="#80402f"/></pattern>'
            f'<pattern id="{gid}b2" width="20" height="20" patternUnits="userSpaceOnUse">'
            f'<rect width="20" height="20" fill="url(#{gid}b)"/><rect y="10" width="20" height="10" fill="url(#{gid}b)" transform="translate(10 0)"/></pattern>')
    holes_paint, holes_primer, css = [], [], []
    for k, (x, y, r, t) in enumerate(strokes):
        cls = f"{gid}h{k}"
        holes_paint.append(f'<circle class="{cls}" cx="{n1(x)}" cy="{n1(y)}" r="{n1(r)}" fill="#000"/>')
        holes_primer.append(f'<circle class="{cls}" cx="{n1(x)}" cy="{n1(y)}" r="{n1(r * .62)}" fill="#000"/>')
        css.append(f".{cls} {{ transform-box: fill-box; transform-origin: center; animation: {cls} {T}s {SINE} infinite }}"
                   f"@keyframes {cls} {{ 0%, {pct(t)} {{ transform: scale(0) }} {pct(min(t + .5, T * .9))} {{ transform: scale(1) }} "
                   f"{pct(T * .94)} {{ transform: scale(1) }} 100% {{ transform: scale(0) }} }}")
    defs += (f'<mask id="{gid}mp" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="#fff"/>{"".join(holes_paint)}</mask>'
             f'<mask id="{gid}mr" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="#fff"/>{"".join(holes_primer)}</mask>')
    lit = ""
    if light:
        lx, ly, col = light
        defs += (f'<radialGradient id="{gid}l" gradientUnits="userSpaceOnUse" cx="{lx}" cy="{ly}" r="{w * .6:.0f}">'
                 f'<stop offset="0" stop-color="{col}" stop-opacity=".45"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        lit = f'<rect width="{w}" height="{h}" fill="url(#{gid}l)"/>'
    svg = (f'<defs>{defs}</defs><rect width="{w}" height="{h}" fill="url(#{gid}b2)"/>'
           f'<rect width="{w}" height="{h}" fill="{PRIMER}" mask="url(#{gid}mr)"/>'
           f'<rect width="{w}" height="{h}" fill="{PAINT}" mask="url(#{gid}mp)"/>'
           f'<rect width="{w}" height="{h}" fill="#000" opacity="{shade}"/>{lit}')
    return svg, css


def _brush_path(rng, x0, x1, y0, y1, t0, t1, n=16):
    """A scrubbing stroke: back and forth, drifting down, with a time for every dab."""
    out = []
    for i in range(n):
        f = i / (n - 1)
        x = x0 + (x1 - x0) * (.5 + .5 * math.sin(f * math.pi * 3.2))
        y = y0 + (y1 - y0) * f
        out.append((x + rng.uniform(-4, 4), y + rng.uniform(-3, 3), rng.uniform(9, 14), t0 + (t1 - t0) * f))
    return out


def realworn():
    W, H, T = 400, 300, 9
    rng = random.Random(8)
    S = iso.Scene(18, 190, 150, ambient="#2a2a48", amb=.6)
    S.prefix = "w"
    S.line_min = CARD_P
    css, defs, over = [], [], []
    slab(S, -1, -1, 7.2, 6.6, depth=.7, top="#4a4458", side="#3a3448")
    S.wet.append([(-1, -1, 0), (7.2, -1, 0), (7.2, 6.6, 0), (-1, 6.6, 0)])
    # the building corner, both faces worn by the same brush
    Bx, By, Bz = 4.6, 3.8, 4.8
    S.add(box(-1, -1, 0, Bx, By, Bz, "#3a3446", top="#3e3850", edge=.1))
    S.add(box(-1, By - .25, Bz, Bx, By, Bz + .3, "#4a4458", top="#5a5468", edge=.12))
    S.add(box(Bx - .25, -1, Bz, Bx, By - .25, Bz + .3, "#4a4458", top="#5a5468", edge=.12))
    S.add(box(.6, .4, Bz, 1.8, 1.5, Bz + .7, "#4a4a58", edge=.12))
    S.add(box(2.4, 1.6, Bz, 2.8, 2.0, Bz + .5, "#3a3a48", edge=.12))
    k = 24   # content px per world unit on the walls
    wl, hl = round(Bx + 1) * k, round(Bz * k)
    wr, hr = round(By + 1) * k, hl
    left_svg, c1 = _wear_face("wl", wl, hl, _brush_path(rng, 30, wl - 40, 24, hl - 30, .4, 3.8), T, .08, (wl * .7, 20, "#ffc27a"))
    right_svg, c2 = _wear_face("wr", wr, hr, _brush_path(rng, 24, wr - 30, 30, hr - 26, 3.9, 7.4), T, .1)
    css += c1 + c2
    wall = Node((-1, -1, 0, Bx + .02, By + .02, Bz))
    wall.plane((-1, By + .012, Bz), (1 / k, 0, 0), (0, 0, -1 / k), left_svg)
    wall.plane((Bx + .012, By, Bz), (0, -1 / k, 0), (0, 0, -1 / k), right_svg)
    wall.face([(Bx + .02, 1.6, 2.1), (Bx + .02, .6, 2.1), (Bx + .02, .6, 0), (Bx + .02, 1.6, 0)], (1, 0, 0), "#15121c")
    wall.face([(Bx + .025, 1.5, 2.0), (Bx + .025, .7, 2.0), (Bx + .025, .7, 1.85), (Bx + .025, 1.5, 1.85)], (1, 0, 0), "#000", emit="#5a4a3a", flat=True)
    wall.face([(.4, By + .02, 4.3), (1.6, By + .02, 4.3), (1.6, By + .02, 3.5), (.4, By + .02, 3.5)], (0, 1, 0), "#000", emit="#c89a5a", flat=True, reflect=True)
    wall.face([(.97, By + .025, 4.3), (1.03, By + .025, 4.3), (1.03, By + .025, 3.5), (.97, By + .025, 3.5)], (0, 1, 0), "#1a1420")
    S.add(wall)
    # the brush itself, a ring riding the wall
    pts = _brush_path(random.Random(8), 30, wl - 40, 24, hl - 30, .4, 3.8)
    pct = lambda s: f"{100 * s / T:.2f}%"
    keys = " ".join(f"{pct(t)} {{ transform: translate({n1(x)}px, {n1(y)}px) }}" for x, y, _, t in pts[::2])
    ring = Node((-1, By, 0, Bx, By + .05, Bz))
    ring.plane((-1, By + .02, Bz), (1 / k, 0, 0), (0, 0, -1 / k),
               f'<g class="brl"><circle r="13" fill="none" stroke="#fff6e0" stroke-width="3"/><circle r="2.5" fill="#fff6e0"/></g>')
    S.add(ring)
    rkeys = " ".join(f"{pct(t)} {{ transform: translate({n1(x)}px, {n1(y)}px) }}"
                     for x, y, _, t in _brush_path(random.Random(8), 24, wr - 30, 30, hr - 26, 3.9, 7.4)[::2])
    ring2 = Node((Bx, -1, 0, Bx + .05, By, Bz))
    ring2.plane((Bx + .02, By, Bz), (0, -1 / k, 0), (0, 0, -1 / k),
                f'<g class="brr"><circle r="13" fill="none" stroke="#fff6e0" stroke-width="3"/><circle r="2.5" fill="#fff6e0"/></g>')
    S.add(ring2)
    css += [f".brl {{ animation: brl {T}s linear infinite }} @keyframes brl {{ 0% {{ opacity: 0; transform: translate({n1(pts[0][0])}px, {n1(pts[0][1])}px) }} {keys} {pct(3.85)} {{ opacity: 1 }} {pct(3.9)}, 100% {{ opacity: 0 }} }}",
            f".brr {{ animation: brr {T}s linear infinite; opacity: 0 }} @keyframes brr {{ 0%, {pct(3.85)} {{ opacity: 0 }} {pct(3.9)} {{ opacity: 1 }} {rkeys} {pct(7.45)} {{ opacity: 1 }} {pct(7.5)}, 100% {{ opacity: 0 }} }}"]
    # the alley: a sconce, a drainpipe, a bin and bags, a puddle
    sc = box(2.6, By, 3.0, 3.0, By + .2, 3.3, "#1c1a22", emit={"top": "#ffe2b0"}, glow=.7, reflect=True)
    S.add(sc)
    S.light((2.8, By + .8, 2.8), "#ffc27a", 1.5, 4.5)
    S.add(prism(Bx + .18, 1.0, 0, Bz - .1, .1, 6, "#2c2a36"))
    S.add(box(Bx + .5, -.6, 0, Bx + 1.9, .5, 1.15, "#1f4a44", top="#2a5e56", edge=.12))
    S.add(box(Bx + .42, -.68, 1.15, Bx + 1.98, .58, 1.25, "#173a36", edge=.12))
    for (x, y, r) in ((Bx + 1.1, 1.0, .4), (Bx + .7, 1.6, .33), (1.2, By + .6, .38)):
        S.add(sphere(x, y, r * .6, r, "#16161c", rings=4, segs=8, rz=r * .65))
    S.add(box(.4, By, 1.1, 1.4, By + .35, 1.55, "#5a5a66", edge=.12))   # an AC unit
    S.puddle(5.6, 4.6, 1.2, .6, rng)
    S.puddle(2.2, 5.6, 1.0, .45, rng)
    rain_css, rain = iso.pixel_rain(W, H, 70, rng, CARD_P, op=.1)
    css.append(rain_css)
    legend = "".join(f'<rect x="{W - 104}" y="{38 + i * 15}" width="8" height="8" fill="{c}"/>' + ptext(n, W - 90, 38.5 + i * 15, 1.25, "#c9c2d6")
                     for i, (n, c) in enumerate((("PAINT", "#4fae9c"), ("PRIMER", "#7a5aa6"), ("BRICK", "#7a3a2e"))))
    return card_doc(W, H, S, defs, css, legend,
                    "RealWorn. Paintable wear for Blender, in isometric pixel art: a building corner in the rain where a brush "
                    "scrubs through the teal paint and the purple primer under it, down to the brick, leaving a rim of primer "
                    "around every worn patch.",
                    "RealWorn", "wear, painted on.", "LAYER / REVEAL", "#dff2e8", rain=rain, col=column(S, -1, -1, 7.2, 6.6, .7))


# ------------------------------------------------------------------ RealDust

AGES = ["NEW", "WEEKS", "MONTHS", "YEARS", "ABANDONED"]


def realdust():
    W, H, T = 590, 300, 10
    rng = random.Random(12)
    S = iso.Scene(18, 312, 118, ambient="#26284a", amb=.55)
    S.prefix = "d"
    S.line_min = CARD_P
    css, defs = [], []
    Dx, Dy, Hh = 10, 7.5, 4.4
    room(S, Dx, Dy, Hh, wall="#2b2a3c", wall2="#33304a", floor="#2c2630", cut="#a9b4e8", planks=.5)
    DUST = ("du", "#b8b4c8")
    # dust on the floor too, a big quad over the boards
    S.add(quad([(0, 0, .004), (Dx, 0, .004), (Dx, Dy, .004), (0, Dy, .004)], (0, 0, 1), "#b8b4c8", layer=-1, op=1.0))
    S.nodes[-1].parts[0][1]["cls"] = "duf"
    S.nodes[-1].parts[0][1]["flat"] = True
    # a bookcase on the left wall
    S.add(box(0, .6, 0, .9, 3.4, 3.6, "#3a2a26", top="#4a3630", edge=.1, dust=DUST))
    for z in (.9, 1.8, 2.7):
        S.add(box(.05, .7, z, .85, 3.3, z + .08, "#2a1e1c"))
        y = .75
        while y < 3.2:
            w = rng.uniform(.1, .18)
            S.add(box(.15, y, z + .08, .8, y + w, z + .08 + rng.uniform(.45, .7),
                      rng.choice(["#5a3a3a", "#3a4a5a", "#6a5a3a", "#3a5a4a", "#4a3a5a"]), dust=DUST))
            y += w + .02
    # boxes stacked in the corner, a trunk under the window
    S.add(box(.4, 4.2, 0, 1.6, 5.4, .9, "#7a5a3a", edge=.1, dust=DUST))
    S.add(box(.5, 4.4, .9, 1.4, 5.3, 1.6, "#6a4e34", edge=.1, dust=DUST))
    S.add(box(.3, 5.8, 0, 1.2, 6.9, .7, "#7a5a3a", edge=.1, dust=DUST))
    S.add(box(3.6, .2, 0, 6.0, 1.3, .9, "#4a2e22", top="#5a3a2a", edge=.12, dust=DUST))
    S.add(box(3.55, .15, .9, 6.05, 1.35, 1.02, "#3a2418", edge=.1, dust=DUST))
    # an armchair and a table with a lamp
    S.add(box(6.2, 3.6, .45, 7.6, 5.0, .7, "#5a3a4a", edge=.12, dust=DUST))
    S.add(box(6.2, 3.6, .7, 6.5, 5.0, 1.8, "#5a3a4a", edge=.12, dust=DUST))
    S.add(box(6.5, 3.6, .7, 7.6, 3.85, 1.15, "#5a3a4a", edge=.12, dust=DUST))
    S.add(box(6.5, 4.75, .7, 7.6, 5.0, 1.15, "#5a3a4a", edge=.12, dust=DUST))
    for lx, ly in ((6.25, 3.65), (7.45, 3.65), (6.25, 4.85), (7.45, 4.85)):
        S.add(box(lx, ly, 0, lx + .1, ly + .1, .45, "#2a1a1a"))
    S.add(box(4.2, 4.0, .85, 5.4, 5.2, .95, "#4a3428", edge=.12, dust=DUST))
    for lx, ly in ((4.25, 4.05), (5.25, 4.05), (4.25, 5.05), (5.25, 5.05)):
        S.add(box(lx, ly, 0, lx + .08, ly + .08, .85, "#2a1a14"))
    S.add(prism(4.8, 4.6, .95, 1.6, .05, 6, "#2a2420"))
    S.add(cone(4.8, 4.6, 1.5, 1.95, .4, 8, "#c8a878"))
    S.add(box(4.35, 4.15, .95, 4.75, 4.5, 1.05, "#5a4a3a", dust=DUST))   # a book left open
    # a dust sheet over something tall
    S.add(box(8.0, .4, 0, 9.6, 1.8, 2.2, "#9a96a8", top="#aaa6b8", edge=.15, dust=DUST))
    S.add(box(7.9, .3, 0, 9.7, 1.9, .25, "#8a8698", dust=DUST))
    # the window, moonlight falling through it to the floor
    css.append(night_window(S, "y", 4.0, 5.8, 2.0, 3.6, rng, "dw", tint="#1a2450", city=False))
    S.light((5.4, 2.2, 1.0), "#9fb2ff", 1.6, 5.5)
    beam = [S.p(4.0, 0, 3.6), S.p(5.8, 0, 3.6), S.p(7.2, 4.4, 0), S.p(5.4, 4.4, 0)]
    beam2 = [S.p(4.0, 0, 2.0), S.p(5.8, 0, 2.0), S.p(6.4, 2.0, 0), S.p(4.6, 2.0, 0)]
    shaft = (f'<path d="M{"L".join(f"{n1(x)} {n1(y)}" for x, y in beam)}Z" fill="#c8d4ff" opacity=".08"/>'
             f'<path d="M{"L".join(f"{n1(x)} {n1(y)}" for x, y in beam2)}Z" fill="#c8d4ff" opacity=".06"/>')
    motes = []
    for i in range(22):
        f = rng.random()
        x0, y0 = S.p(4.0 + 1.8 * rng.random() + 2.2 * f, 2.6 * f, 3.4 - 3.0 * f)
        motes.append(f'<rect class="mo" x="{n1(x0)}" y="{n1(y0)}" width="2.5" height="2.5" fill="#e8ecff" '
                     f'style="animation-delay:{-rng.uniform(0, 6):.1f}s;animation-duration:{rng.uniform(5, 8):.1f}s"/>')
    # cobwebs in the top corners
    def web(cx, cy, cz, a, size=1.4):
        """A quarter web in a wall's plane: spokes from the corner, two threads across them."""
        ends = [(cx + a[0] * (1 - t / 4) * size, cy + a[1] * (1 - t / 4) * size, cz - t / 4 * size) for t in range(5)]
        p0 = S.p(cx, cy, cz)
        d = []
        for e in ends:
            q = S.p(*e)
            d.append(f"M{n1(p0[0])} {n1(p0[1])}L{n1(q[0])} {n1(q[1])}")
        for r in (.45, .8):
            pts = [S.p(cx + (e[0] - cx) * r, cy + (e[1] - cy) * r, cz + (e[2] - cz) * r) for e in ends]
            d.append("M" + "L".join(f"{n1(x)} {n1(y)}" for x, y in pts))
        return f'<path class="cw" d="{"".join(d)}" fill="none" stroke="#d8d8e8" stroke-width="2" opacity="0"/>'
    webs = web(.02, .02, Hh, (1, 0)) + web(.02, .02, Hh, (0, 1), 1.1) + web(.02, Dy - .02, Hh, (0, -1), 1.2)
    # the timeline: five ages, two seconds each
    pct = lambda s: f"{100 * s / T:.2f}%"
    ops = [0, .22, .42, .62, .85]
    dk = " ".join(f"{pct(2 * i)}, {pct(2 * i + 1.6)} {{ opacity: {o} }}" for i, o in enumerate(ops))
    css += [f".du {{ animation: du {T}s {SINE} infinite }} @keyframes du {{ {dk} 100% {{ opacity: 0 }} }}",
            f".duf {{ animation: duf {T}s {SINE} infinite }} @keyframes duf {{ "
            + " ".join(f"{pct(2 * i)}, {pct(2 * i + 1.6)} {{ opacity: {o * .45:.2f} }}" for i, o in enumerate(ops)) + " 100% { opacity: 0 } }",
            f".cw {{ animation: cw {T}s steps(1, end) infinite }} @keyframes cw {{ 0% {{ opacity: 0 }} {pct(6)} {{ opacity: .45 }} {pct(8)} {{ opacity: .8 }} }}",
            ".mo { animation: mo 6s linear infinite } @keyframes mo { 0% { transform: translate(0,0); opacity: 0 } 20% { opacity: .8 } "
            "100% { transform: translate(14px,-10px); opacity: 0 } }"]
    # the Age control
    AX, AY = 18, 16
    hud = [ptext("AGE", AX, AY, 1.5, "#a9b4e8"),
           f'<rect x="{AX + 34}" y="{AY}" width="120" height="10.5" fill="none" stroke="#a9b4e8" stroke-width="1.5" opacity=".7"/>',
           f'<rect class="ab" x="{AX + 37}" y="{AY + 3}" width="114" height="4.5" fill="#a9b4e8"/>']
    css.append(f".ab {{ transform-origin: {AX + 37}px 0; animation: ab {T}s steps(1, end) infinite }} @keyframes ab {{ "
               + " ".join(f"{pct(2 * i)} {{ transform: scaleX({(i + .5) / 5:.2f}) }}" for i in range(5)) + " }")
    for i, a in enumerate(AGES):
        hud.append(ptext(a, AX + 164, AY, 1.5, "#e8ecff", cls=f"ag{i}"))
        css.append(f".ag{i} {{ animation: ag{i} {T}s steps(1, end) infinite; opacity: 0 }} @keyframes ag{i} {{ "
                   f"{pct(2 * i)} {{ opacity: 1 }} {pct(2 * i + 2)} {{ opacity: 0 }} }}")
    return card_doc(W, H, S, defs, css, "".join(hud),
                    "RealDust. Dust for Blender, in isometric pixel art: an attic at night, moonlight through the window. The Age "
                    "control steps from new to weeks, months, years and abandoned, and dust settles on every face that looks up: "
                    "the shelves, the books, the boxes, the chair, the table and the floor, and cobwebs fill the corners.",
                    "RealDust", "time, settled.", "DUSTINESS / AGE", "#a9b4e8", scene_post=shaft + webs + "".join(motes))


# ------------------------------------------------------------------ Swayfield

def swayfield():
    W, H, T = 590, 300, 6
    rng = random.Random(31)
    S = iso.Scene(17, 300, 112, ambient="#243048", amb=.65, moon=((.4, .5, 1), "#9fb2ff", .55))
    S.prefix = "f"
    S.line_min = CARD_P
    css, defs = [], []
    Dx, Dy = 12, 8
    isl = box(0, 0, -1.6, Dx, Dy, 0, "#3a2a22", top="#1f3a2a", right="#2e221c", left="#382a22", edge=.1, layer=-2)
    for z, c in ((-.25, "#2a5a3a"), (-.7, "#4a3628"), (-1.15, "#241a16")):
        isl.line((Dx, 0, z), (Dx, Dy, z), c, 2.5, 1)
        isl.line((0, Dy, z), (Dx, Dy, z), c, 2.5, 1)
    S.add(isl)
    # a fence along the back, a lamp, a stone
    for x in [i * .9 + .3 for i in range(13)]:
        S.add(box(x, .15, 0, x + .12, .27, .9, "#4a3a2c", edge=.12))
    S.add(box(.3, .17, .55, 11.2, .25, .65, "#4a3a2c"))
    S.add(box(.3, .17, .25, 11.2, .25, .33, "#4a3a2c"))
    for y in [i * .9 + 1.1 for i in range(7)]:
        S.add(box(.15, y, 0, .27, y + .12, .9, "#4a3a2c", edge=.12))
    S.add(box(.17, 1.1, .55, .25, 7.4, .65, "#4a3a2c"))
    lamp(S, .9, .9, 2.9, arm=(.45, .45))
    # the wind gizmo: an arrow over the field, pointing where the gusts go
    gz = Node((4.0, 1.4, 3.1, 6.8, 2.2, 3.5))
    gz.add(box(4.0, 1.7, 3.2, 6.0, 1.9, 3.36, "#ffd36b", edge=.2))
    gz.add(cone(6.25, 1.8, 3.28, 3.28, .01, 3, "#ffd36b"))
    S.add(gz)
    head = Node((6.0, 1.4, 3.1, 6.9, 2.2, 3.5))
    head.face([(6.0, 1.45, 3.36), (6.8, 1.8, 3.36), (6.0, 2.15, 3.36)], (0, 0, 1), "#ffe49a", flat=True)
    head.face([(6.0, 2.15, 3.36), (6.8, 1.8, 3.36), (6.8, 1.8, 3.2), (6.0, 2.15, 3.2)], (.4, .9, 0), "#c8a040", flat=True)
    S.add(head)

    # the grass: blades in screen bands so each band can lean from its roots
    bands = {}
    blade_n = 0
    for i in range(1500):
        x, y = rng.uniform(.4, Dx - .2), rng.uniform(.5, Dy - .2)
        if (x - .9) ** 2 + (y - .9) ** 2 < .1:
            continue
        bx, by = S.p(x, y, 0)
        hgt = rng.uniform(9, 17)
        lean = rng.uniform(1, 4)
        wd = rng.uniform(1.6, 2.6)
        c = rng.choice(["#3f8a5a", "#4fa064", "#2f6e48", "#6abf7a", "#3a7a52"])
        if (x - 1.3) ** 2 + (y - 1.3) ** 2 < 6 and rng.random() < .75:   # under the lamp
            c = rng.choice(["#8aa85a", "#a8b866", "#6f9a4e"])
        key = (int(by // 5), int(bx // 60))
        bands.setdefault(key, []).append((by, f"M{n1(bx - wd / 2)} {n1(by)}L{n1(bx + lean)} {n1(by - hgt)}L{n1(bx + wd / 2)} {n1(by)}Z", c))
        blade_n += 1
    grass = []
    for (row, colx), blades in sorted(bands.items()):
        base = max(b[0] for b in blades)
        by_col = {}
        for _, d, c in blades:
            by_col.setdefault(c, []).append(d)
        paths = "".join(f'<path d="{"".join(v)}" fill="{c}"/>' for c, v in by_col.items())
        delay = -(colx * 60 * .004 + row * 5 * .002) % T
        grass.append(f'<g class="bl" style="transform-origin:0 {n1(base)}px;animation-delay:{-delay - colx * .35:.2f}s">{paths}</g>')
    css.append(f".bl {{ animation: sway {T / 2}s {SINE} infinite alternate }}"
               f"@keyframes sway {{ from {{ transform: skewX(-6deg) }} to {{ transform: skewX(-26deg) }} }}")
    # gusts: a wave of light running over the tips, the way the wind goes
    gp = [S.p(0, 0, .3), S.p(1.6, 0, .3), S.p(1.6, Dy, .3), S.p(0, Dy, .3)]
    gust = (f'<path class="gs" d="M{"L".join(f"{n1(x)} {n1(y)}" for x, y in gp)}Z" fill="#d8ffe4" opacity=".1"/>')
    gdx, gdy = S.vec(Dx - 1.6, 0, 0)
    css.append(f".gs {{ animation: gs 3s linear infinite }} @keyframes gs {{ from {{ transform: translate(0,0) }} "
               f"to {{ transform: translate({n1(gdx)}px,{n1(gdy)}px) }} }}")
    defs.append(f'<clipPath id="fld"><path d="{S.path([(0, 0, .3), (Dx, 0, .3), (Dx, Dy, .3), (0, Dy, .3)])}"/></clipPath>')
    gusts = [f'<g clip-path="url(#fld)">{gust}</g>']
    flies = "".join(f'<rect class="ff" x="{n1(rng.uniform(170, 470))}" y="{n1(rng.uniform(110, 210))}" width="2.5" height="2.5" fill="#ffe49a" '
                    f'style="animation-delay:{-rng.uniform(0, 4):.1f}s"/>' for _ in range(10))
    css.append(".ff { animation: ff 4s ease-in-out infinite alternate } @keyframes ff { 0% { transform: translate(0,0); opacity: .1 } "
               "50% { opacity: .9 } 100% { transform: translate(8px,-6px); opacity: .2 } }")
    hud = (ptext("CROSSWIND", 18, 18, 1.5, "#ffe49a")
           + ptext(f"{blade_n:,} BLADES", 18, 34, 1.25, "#a8c8b0"))
    S.puddle(6.5, 6.5, .01, .01, rng)
    S.puddles.clear()
    return card_doc(W, H, S, defs, css, hud,
                    "Swayfield. One-click animated grass for Blender, in isometric pixel art: a floating meadow at night, a "
                    "fence and a lamp, long grass leaning in a crosswind, gusts racing across it, and the wind direction "
                    "gizmo over it all.",
                    "Swayfield", "wind you can direct.", "WIND / ROLLING MEADOW", "#9fe8b0", scene_post="".join(grass) + "".join(gusts) + flies)


# ------------------------------------------------------------------ RealIndex

def realindex():
    W, H, T = 400, 300, 8
    rng = random.Random(4)
    S = iso.Scene(19, 196, 128, ambient="#262a4a", amb=.6)
    S.prefix = "x"
    S.line_min = CARD_P
    css, defs = [], []
    Dx, Dy, Hh = 7, 6, 4.0
    room(S, Dx, Dy, Hh, wall="#252a44", wall2="#2c304e", floor="#20243a", cut="#c8d0ff", planks=.6)
    # open shelves on the left wall, a material ball on each spot
    y0, y1, zs = .4, 5.5, (0, 1.2, 2.4, 3.5)
    S.add(box(0, y0, 0, .1, y1, 3.6, "#141626"))
    for z in zs:
        S.add(box(0, y0, z, .85, y1, z + .1, "#4a4f72", top="#5a608a", edge=.15))
    S.add(box(0, y0 - .1, 0, .85, y0, 3.6, "#4a4f72", top="#5a608a", edge=.15))
    S.add(box(0, y1, 0, .85, y1 + .1, 3.6, "#4a4f72", top="#5a608a", edge=.15))
    mats = {
        "BRICKS": ("#b45a44", lambda i, j: "#c8664c" if (i + j) % 2 else "#8a4232"),
        "CHROME": ("#c8ccd8", lambda i, j: ["#f4f6ff", "#8a90a8", "#dfe2f0", "#50546a"][(i * 3 + j) % 4]),
        "CHECKER": ("#ddd", lambda i, j: "#f0f0f6" if (i + j) % 2 else "#2a2a36"),
        "GLASS": ("#9ad4ff", None),
        "SLATE": ("#5a6072", lambda i, j: "#6a7084" if (i * 7 + j * 3) % 5 else "#454a5c"),
    }
    spots = [(z + .1, y) for z in (zs[1], zs[0]) for y in (1.25, 2.95, 4.6)]
    names = list(mats)
    new_slot = spots[2]
    k = 0
    for z, y in spots:
        if (z, y) == new_slot:
            continue
        base, pick = mats[names[k]]
        k += 1
        S.add(sphere(.46, y, z + .38, .37, base, rings=5, segs=10, pick=pick, op=.75 if base == "#9ad4ff" else 1))
    S.light((2.6, 3.0, 1.6), "#dfe4ff", 1.9, 4.5)
    nb = sphere(.46, new_slot[1], new_slot[0] + .38, .37, "#6a8a4a", rings=5, segs=10,
                pick=lambda i, j: ["#8ab868", "#5a7a3e", "#a0d07a"][(i + 2 * j) % 3])
    nb.wrap = 'class="nb"'
    S.add(nb)
    # a desk with a screen, the download landing on the floor
    S.add(box(3.2, 0, .9, 6.2, 1.3, 1.0, "#3a3048", top="#4a3e5a", edge=.15))
    for lx in (3.3, 6.0):
        S.add(box(lx, .1, 0, lx + .12, 1.2, .9, "#221c2c"))
    scr = box(4.0, .1, 1.0, 5.6, .22, 2.0, "#121420", edge=.15)
    ui = ('<rect width="64" height="40" fill="#0c1024"/><rect x="3" y="3" width="58" height="6" fill="#c8d0ff" opacity=".8"/>'
          + "".join(f'<rect x="{4 + (k % 4) * 15}" y="{13 + (k // 4) * 13}" width="11" height="10" fill="{c}"/>'
                    for k, c in enumerate(["#9a4a3a", "#c8ccd8", "#e8e8f0", "#8ac8ff", "#4a5060", "#7aa05a"]))
          + '<rect class="pg" x="3" y="34" width="58" height="3" fill="#7aa05a"/>')
    scr.plane((4.0, .222, 1.95), (1.6 / 64, 0, 0), (0, 0, -.9 / 40), ui, glow=.35)
    S.add(scr)
    S.light((4.8, 1.6, 1.6), "#aab8ff", 1.4, 4.5)
    dl = Node((3.0, 3.4, 0, 4.0, 4.4, .75))
    dl.add(box(3.0, 3.4, 0, 4.0, 4.4, .7, "#b08a5a", top="#c8a070", edge=.15))
    dl.add(box(3.4, 3.4, .7, 3.6, 4.4, .72, "#e8d8b0"))
    dl.face([(3.75, 4.41, .55), (3.25, 4.41, .55), (3.5, 4.41, .2)], (0, 1, 0), "#000", emit="#7aa05a", flat=True)
    dl.wrap = 'class="dl"'
    S.add(dl)
    S.add(box(5.4, 4.6, 0, 6.2, 5.4, .7, "#3a2a2a", edge=.12))   # a plant
    for a in range(5):
        S.add(cone(5.8 + .2 * math.cos(a * 1.3), 5.0 + .2 * math.sin(a * 1.3), .7, 1.5 + .1 * a, .26, 4, "#2a5a46", rot=a))
    S.add(quad([(2.2, 2.4, .005), (5.0, 2.4, .005), (5.0, 5.0, .005), (2.2, 5.0, .005)], (0, 0, 1), "#2a2f52", layer=-1))
    pct = lambda s: f"{100 * s / T:.2f}%"
    css += [f".dl {{ animation: dl {T}s cubic-bezier(.5,0,.75,0) infinite }} @keyframes dl {{ 0% {{ transform: translateY(-190px); opacity: 1 }} "
            f"{pct(1.2)} {{ transform: translateY(0) }} {pct(1.35)} {{ transform: translateY(-6px) }} {pct(1.5)} {{ transform: translateY(0) }} "
            f"{pct(4.2)} {{ transform: translateY(0); opacity: 1 }} {pct(4.4)}, 100% {{ transform: translateY(0); opacity: 0 }} }}",
            f".nb {{ transform-box: fill-box; transform-origin: center; animation: nb {T}s steps(4, end) infinite }} "
            f"@keyframes nb {{ 0%, {pct(4.3)} {{ transform: scale(0) }} {pct(4.8)}, 100% {{ transform: scale(1) }} }}",
            f".pg {{ transform-origin: 3px 0; animation: pg {T}s linear infinite }} @keyframes pg {{ 0%, {pct(1.5)} {{ transform: scaleX(0) }} "
            f"{pct(4.2)}, 100% {{ transform: scaleX(1) }} }}",
            f".h1 {{ animation: h1 {T}s steps(1, end) infinite }} @keyframes h1 {{ {pct(4.4)} {{ opacity: 0 }} }}",
            f".h2 {{ animation: h2 {T}s steps(1, end) infinite; opacity: 0 }} @keyframes h2 {{ {pct(4.4)} {{ opacity: 1 }} 100% {{ opacity: 1 }} }}"]
    hud = (ptext("REALINDEX", 18, 16, 1.25, "#8a90b8")
           + ptext("1 NEW, CONVERTING 1 OF 1", 18, 30, 1.25, "#c8d0ff", cls="h1")
           + ptext("UP TO DATE", 18, 30, 1.25, "#9fe8b0", cls="h2"))
    return card_doc(W, H, S, defs, css, hud,
                    "RealIndex. Drop a download in a folder and it shows up in Blender, in isometric pixel art: a download box "
                    "drops into a room, the screen converts it, and a new material ball appears in the one empty cubby among "
                    "bricks, chrome, checker, glass and slate.",
                    "RealIndex", "drop it. it's there.", "ASSETS / 6", "#c8d0ff")
