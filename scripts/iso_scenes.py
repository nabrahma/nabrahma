"""
The six isometric project rooms for the profile.

iso.py lights the geometry and applies a limited colour palette. The 5x7
lettering stays above the filter. CSS animations play inside GitHub images.
"""

import math
import random

import dotfont
import iso
from pixel_grid import IRON, IVY, RUST, PixelGrid
from iso import box, prism, cone, sphere, quad, Node, n1, slab, lamp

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


def pixel_doc(W, H, label, S, defs, css, scene_pre="", scene_post="", over="", rain="", col=None, rx=0,
              reflect_op=.5, wet_op=.18):
    """Keep type above the colour filter and clip rain to the diorama."""
    d, ground, body, glow = S.render(reflect_op=reflect_op, wet_op=wet_op)
    defs = list(defs) + [d, iso.pixel_filter()]
    clip = f'<clipPath id="col"><path d="{col}"/></clipPath>' if col else ""
    card = f'<clipPath id="card"><rect x="4" width="{W - 8}" height="{H}" rx="{rx}"/></clipPath>' if rx else ""
    rain_svg = f'<g clip-path="url(#col)">{rain}</g>' if col else rain
    inner = (f'<rect width="{W}" height="{H}" fill="{iso.PAGE}"/><g shape-rendering="crispEdges" filter="url(#px)">{scene_pre}{ground}{body}{scene_post}{glow}'
             f'{rain_svg}</g>{over}')
    if rx:
        inner = f'<g clip-path="url(#card)">{inner}</g>'
    return doc(W, H, label, "".join(defs) + clip + card, inner, "\n    ".join(c for c in css if c))


# ------------------------------------------------------------------ rooms

def room(S, Dx, Dy, Hh, wall="#2a2740", wall2=None, floor="#221f30", cut="#3a3550", t=.28, depth=.45,
         base="#151320", planks=None, pools=()):
    """
    A cutaway room: a floor slab and the two back walls, their cut tops and
    ends lit in the card's colour like a section drawing.
    """
    fl = box(-t, -t, -depth, Dx, Dy, 0, "#14121c", top=floor, right="#100e17", left="#17151f", edge=.08, layer=-2)
    if planks:
        k = planks
        y = k
        while y < Dy - 1e-6:
            fl.line((0, y, 0), (Dx, y, 0), "#091317", 1.4, .53)
            for x in range(1, int(Dx), 3):
                joint = min(Dx-.1, x + (round(y/k) % 2) * .9)
                fl.line((joint, y-k, 0), (joint, y, 0), "#091317", 1.4, .46)
            y += k
    for x, y, radius, color, alpha in pools:
        fl.raw(S.pool(x, y, radius, color, alpha))
    S.add(fl)
    west = S.add(box(-t, 0, 0, 0, Dy, Hh, "#100e17", right=wall, top=cut, left=cut))
    east = S.add(box(0, -t, 0, Dx, 0, Hh, "#100e17", left=wall2 or wall, top=cut, right=cut))
    for wall_node, length, is_west in [(west, Dy, True), (east, Dx, False)]:
        def at(a, height):
            return (0, a, height) if is_west else (a, 0, height)
        for join in range(1, int(length)):
            wall_node.line(at(join, .2), at(join, Hh), "#0b1519", 1, .34)
        for height in (.80, Hh-.2):
            wall_node.line(at(0, height), at(length, height), "#081612", 2, .55)
            wall_node.line(at(0, height+.07), at(length, height+.07), "#e7cea1", 1, .15)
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
    parts = [f'<linearGradient id="{gid}s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#182658"/>'
             f'<stop offset="1" stop-color="{tint}"/></linearGradient>',
             f'<rect width="{w}" height="{h}" fill="url(#{gid}s)"/>']
    if city:
        parts.append(f'<circle cx="{w*.70}" cy="{h*.25}" r="7" fill="#ffeab2"/>'
                     f'<circle cx="{w*.70-3}" cy="{h*.25-2}" r="6" fill="#182658"/>')
        x = -4
        r = random.Random(gid)
        while x < w:
            bw, top = r.uniform(9, 18), r.uniform(h * .38, h * .78)
            parts.append(f'<rect x="{n1(x)}" y="{n1(top)}" width="{n1(bw)}" height="{n1(h - top)}" fill="#0b132f"/>')
            for _ in range(int(bw * (h - top) / 40)):
                parts.append(f'<rect x="{n1(x + r.uniform(1, bw - 2))}" y="{n1(r.uniform(top + 2, h - 2))}" width="2.4" height="2.4" '
                             f'fill="{r.choice(["#ffb860", "#ff5fc8", "#7fe8ff", "#5a4a8a"])}" opacity=".8"/>')
            x += bw + r.uniform(0, 4)
        streaks = "".join(f"M{n1(rng.uniform(0, w))} {n1(rng.uniform(-h, h))}v{n1(rng.uniform(3, 8))}" for _ in range(int(w * h / 90)))
        parts.append(f'<g class="{gid}r"><path d="{streaks}" stroke="#c8d4ff" stroke-opacity=".35" stroke-width=".7"/>'
                     f'<path d="{streaks}" transform="translate(0 {h})" stroke="#c8d4ff" stroke-opacity=".35" stroke-width=".7"/></g>')
    else:
        leaves = PixelGrid(w, h, 71)
        for u in range(1, w, 4):
            leaves.ivy(u, 0, leaves.rng.randint(4, 14) + (u < 16) * 18, u > 12)
        parts.extend([f'<rect width="{w}" height="{h}" fill="{tint}"/>', leaves.paths()])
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
    return css if city else ""


CARD_P = 2.5


def card_doc(W, H, S, defs, css, over, label, name, tag, meta, ink, scene_post="", soft="#afc7cb",
             rain="", col=None):
    """A project card: the scene printed on the page colour, its name and tag in pixel type."""
    colophon = (ptext(name.upper(), 18, H - 40, 2.5, ink)
                + ptext(tag.upper(), 18, H - 17, 1.45, soft)
                + ptext(meta, W - 18 - dotfont.width(meta, 1.25), 16, 1.25, soft))
    # Open partway into the demo so the still frame shows the effect in use.
    css.append("[class] { animation-delay: -3s }")
    return pixel_doc(W, H, label, S, defs, css, scene_post=scene_post, over=over + colophon, rx=10,
                     reflect_op=.45, wet_op=.12,
                     rain=rain, col=col)


# ------------------------------------------------------------------ PS2CC

def _ps2_char(S, x, y, k, T):
    """
    A low-poly character on a turntable. Each attribute the menu changes has
    two versions; CSS swaps them at the moment the menu does.
    """
    g = Node(layer=1)
    # (attribute, change time in s) in menu order
    sk = ("#e0b49a", "#9a6a52")
    jk = ("#b0203f", "#2e8c7e")
    # Keep the boots on top of the turntable as the build changes.
    hz = .17
    lz = hz + .95*k
    for side in (-1, 1):
        foot = x + side*.135*k
        g.add(box(foot-.098*k, y-.12*k, hz, foot+.1*k, y+.17*k, hz+.2*k, "#201928", edge=.22))
        g.add(box(foot-.085*k, y-.08*k, hz+.2*k, foot+.085*k, y+.1*k, lz, "#384361", edge=.13))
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
    S = iso.Scene(18, 329, 116, ambient="#2a2650", amb=.55)
    S.prefix = "p"
    css, defs = [], []
    Dx, Dy, Hh = 10, 7.5, 4.4
    room(S, Dx, Dy, Hh, wall="#2b2846", wall2="#332d4e", floor="#3a1c2e", cut="#ecace8", planks=.55,
         pools=[(2.8, 3.4, 2.6, "#69f1c4", .3), (8.6, 3.2, 2.2, "#ffc36b", .22)])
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
                  f'<path d="{dotfont.dots("CC", 12, 9, 3.4, 3.4)}" fill="#ecace8"/>'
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
              (0, 0, 1), "#000", emit="#ec6cc8", op=.27, glow=.34)
    S.add(ring)
    ch = _ps2_char(S, 5.8, 4.5, 1.55, T)
    S.light((7.6, 6.6, 3.0), "#ecace8", .9, 6)

    decor = DetailLayer(S, W, H, 276)
    decor.string_lights((0, 7.3, 4.13), (0, 0, 4.13), 7, ["#ffb664", "#f6799b", "#87d6ee"])
    for j in range(4):
        decor.ivy(*decor.at(.1, .6+j*.27, 4.1), 9+j*2)
    # the wireframe pass that sweeps the character after each change
    wire = S.outline(ch)
    x0, y0, z0, x1, y1, z1 = ch.bbox()
    y_top, y_bot = S.p(x0, y0, z1)[1], S.p(x1, y1, z0)[1]
    x0s, x1s = S.p(x0, y1)[0]-4, S.p(x1, y0)[0]+4
    band = 12
    defs.append(f'<mask id="wm"><rect class="band" x="{n1(x0s)}" y="{n1(y_top - band)}" width="{n1(x1s - x0s)}" height="{band}" fill="#fff"/></mask>')
    post = f'<g mask="url(#wm)" opacity=".64" fill="none" stroke="#f5cce9" stroke-width="1.15" stroke-linejoin="round">{wire}</g>'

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
    crt_keys = " ".join(f"{pct(2*r)} {{ transform: translateY({r*9}px) }}" for r in range(5))
    css.append(f".sel2 {{ animation: sel2 {T}s steps(1,end) infinite }} @keyframes sel2 {{ {crt_keys} }}")
    css.append(".crt { animation: crt 4s steps(1, end) infinite } @keyframes crt { 50% { opacity: .85 } 52% { opacity: 1 } }")
    return card_doc(W, H, S, defs, css, "".join(hud),
                    "PS2CC. A PS2-era character creator for Unity, in isometric pixel art: a bedroom at night where the menu on the CRT "
                    "steps through head, hair, jacket, skin and build, and the character on the turntable rebuilds with each change "
                    "while a wireframe pass sweeps its low-poly mesh.",
                    "PS2CC", "character creator for Unity", "TRIS 12K / UNITY", "#ecace8", scene_post=decor.svg()+post)


# ------------------------------------------------------------------ ShortCircuit

def shortcircuit():
    W, H, T = 400, 300, 14
    rng = random.Random(5)
    S = iso.Scene(20, 196, 128, ambient="#2a2240", amb=.5)
    S.prefix = "s"
    css, defs = [], []
    Dx, Dy, Hh = 7, 6, 4.0
    room(S, Dx, Dy, Hh, wall="#231d2e", wall2="#2a2234", floor="#1c1822", cut="#ff4d5e", planks=.5,
         pools=[(2.8, 3.4, 2.6, "#ff5251", .42)])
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
    decor = DetailLayer(S, W, H, 102)
    decor.plant((6.2, 5.3, .55), 11)
    decor.ivy(*decor.at(5.65, 0, 3.45), 13)
    # A short task light and a few rows of keycaps.
    x, y = decor.at(.35, 2.6, 2.94)
    decor.line((x-7, y+3), (x+7, y-4), "#ffceb3")
    for j in range(8):
        for i in range(3):
            decor.dot(*decor.at(.59+i*.15, 2.26+j*.2, 1.07), "#b17a89" if i<2 else "#f99783")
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
                    "ShortCircuit", "rule-based trading", "NSE / LIVE", RED, scene_post=decor.svg()+st)


# ------------------------------------------------------------------ RealWorn

def _wear_face(gid, w, h, strokes, T, shade, light=None):
    """
    One wall face as layers: brick, then primer, then paint. The brush path
    eats holes through the paint, and smaller ones through the primer, so a
    rim of primer is left around every patch of brick.
    """
    BR, MORTAR, PRIMER, PAINT = "#6a3228", "#24181a", "#5a4a7b", "#286573"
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
                   f"@keyframes {cls} {{ 0%, {pct(t)} {{ transform: scale(0) }} {pct(min(t + .12, T * .9))} {{ transform: scale(1) }} "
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
           f'<rect width="{w}" height="{h}" fill="#000" opacity="{shade}"/>{lit}'
           f'<rect width="{w}" height="{h}" fill="url(#grain)"/>')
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


class DetailLayer(PixelGrid):
    """Place two-unit pixels on the same projection as the solid geometry."""
    def __init__(self, scene, width, height, seed):
        super().__init__(width//2, height//2, seed)
        self.scene = scene

    def at(self, *xyz):
        return tuple(round(v/2) for v in self.scene.p(*xyz))

    def plant(self, position, size):
        """Pairs of curved leaves with lit edges over a shaded pot."""
        x, y = self.at(*position)
        r = self.rng
        self.rect(x-4, y-1, 9, 2, RUST[2])
        for n in range(15):
            side = 1 if n%2 else -1
            tip = x + side*r.randint(3, size)
            top = y - r.randint(4, size+2)
            mid = x+(tip-x)//2, top-r.randint(1, 5)
            self.line((x, y), mid, IVY[2])
            self.line(mid, (tip, top), IVY[3])
            self.line((mid[0], mid[1]+1), (tip, top+1), IVY[2])
            self.dot(mid[0], mid[1], IVY[4])

    def string_lights(self, start, end, sag, colors):
        x1, y1 = self.at(*start)
        x2, y2 = self.at(*end)
        self.cable(x1, y1, x2, y2, sag)
        for i in range(1, 10):
            t = i/10
            x = round(x1+(x2-x1)*t)
            y = round(y1+(y2-y1)*t+4*sag*t*(1-t))
            self.rect(x, y, 1, 2, IRON[1])
            self.rect(x, y+2, 2, 2, colors[i % len(colors)])
            self.dot(x, y+2, "#fff6d9")

    def svg(self):
        return f'<g transform="scale(2)">{self.paths()}</g>'


def realworn():
    W, H, T = 400, 300, 9
    rng = random.Random(8)
    S = iso.Scene(18, 167, 136, ambient="#2a2a48", amb=.6)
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
    wl, hl = round((Bx + 1) * k), round(Bz * k)
    wr, hr = round((By + 1) * k), hl
    pts = _brush_path(rng, 28, wl - 33, 32, hl - 26, .4, 3.8)
    right_pts = _brush_path(rng, 18, wr - 24, 24, hr - 36, 3.9, 7.4)
    left_svg, c1 = _wear_face("wl", wl, hl, pts, T, .12, (wl * .7, 42, "#ffbd63"))
    right_svg, c2 = _wear_face("wr", wr, hr, right_pts, T, .26)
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
    # Use the very same dabs, timing and wall projection as the paint masks.
    for cls, points, origin, axis in [
        ("brl", pts, (-1, By+.02, Bz), (1/k, 0, 0)),
        ("brr", right_pts, (Bx+.02, By, Bz), (0, -1/k, 0)),
    ]:
        ring = Node(wall.bbox(), layer=1)
        ring.plane(origin, axis, (0, 0, -1/k),
                   f'<g class="{cls}"><circle r="12" fill="none" stroke="#fff6e0" stroke-width="2"/><circle r="2" fill="#fff6e0"/></g>')
        S.add(ring)
        keys = []
        for x, y, _, t in points:
            keys.append(f"{100*t/T:.2f}% {{ opacity:1; transform:translate({n1(x)}px,{n1(y)}px) }}")
        start, end = points[0][3], points[-1][3]
        css.append(f".{cls} {{ animation:{cls} {T}s linear infinite; opacity:0 }} "
                   f"@keyframes {cls} {{ 0%, {100*(start-.01)/T:.2f}% {{ opacity:0 }} "
                   + " ".join(keys) + f" {100*(end+.01)/T:.2f}%, 100% {{ opacity:0 }} }}")
    # the alley: a sconce, a drainpipe, a bin and bags, a puddle
    sc = box(2.6, By, 3.0, 3.0, By + .2, 3.3, "#1c1a22", emit={"top": "#ffe2b0"}, glow=.7, reflect=True)
    S.add(sc)
    S.light((2.8, By + .8, 2.8), "#ffc27a", 1.5, 4.5)
    S.add(prism(Bx + .18, .17, 0, Bz - .1, .1, 6, "#2c2a36"))
    S.add(box(Bx + .5, -.6, 0, Bx + 1.9, .5, 1.15, "#1f4a44", top="#2a5e56", edge=.12))
    S.add(box(Bx + .42, -.68, 1.15, Bx + 1.98, .58, 1.25, "#173a36", edge=.12))
    for (x, y, r) in ((Bx + 1.1, 1.0, .4), (Bx + .7, 1.6, .33), (1.2, By + .6, .38)):
        S.add(sphere(x, y, r * .6, r, "#16161c", rings=4, segs=8, rz=r * .65))
    ac = box(.4, By, .3, 1.4, By+.35, .82, "#5a5a66", edge=.12)
    for z in (.4, .54, .68):
        ac.line((.51, By+.36, z), (1.27, By+.36, z), "#161c2e", 1.3)
    S.add(ac)
    S.puddle(5.6, 4.6, 1.2, .6, rng)
    S.puddle(2.2, 5.6, 1.0, .45, rng)
    rain_css, rain = iso.pixel_rain(W, H, 70, rng, CARD_P, op=.1)
    css.append(rain_css)
    legend = "".join(f'<rect x="{W - 96}" y="{38 + i * 15}" width="8" height="8" fill="{c}"/>' + ptext(n, W - 82, 38.5 + i * 15, 1.25, "#c9c2d6")
                     for i, (n, c) in enumerate((("PAINT", "#286573"), ("PRIMER", "#5a4a7b"), ("BRICK", "#7a3a2e"))))
    growth = DetailLayer(S, W, H, 38)
    for j in range(12):
        growth.ivy(*growth.at(-.85+j*.19, By, Bz+.3), growth.rng.randint(3, 18))
    for j in range(8):
        growth.ivy(*growth.at(Bx, -.8+j*.18, Bz+.3), growth.rng.randint(4, 14), True)
    for j in range(8):
        growth.grass(*growth.at(Bx+.4, 1.92+j*.22, 0), 8, False)
        growth.grass(*growth.at(-.76+j*.12, By+.4, 0), 6, False)
    # Roof vents, conduits and the small safety light on the service entry.
    for j in range(4):
        growth.line(growth.at(.75, .55+j*.24, Bz+.71), growth.at(1.62, .55+j*.24, Bz+.71), IRON[3])
    growth.line(growth.at(Bx+.02, .45, 2.24), growth.at(Bx+.02, 1.68, 2.24), "#f7ba6c")
    growth.line(growth.at(Bx+.02, .59, .14), growth.at(Bx+.02, 1.65, .14), IRON[3])
    return card_doc(W, H, S, defs, css, legend,
                    "RealWorn. Paintable wear for Blender, in isometric pixel art: a building corner in the rain where a brush "
                    "scrubs through the teal paint and the purple primer under it, down to the brick, leaving a rim of primer "
                    "around every worn patch.",
                    "RealWorn", "paint surface wear", "LAYER / REVEAL", "#dff2e8", scene_post=growth.svg(), rain=rain, col=column(S, -1, -1, 7.2, 6.6, .7))


# ------------------------------------------------------------------ RealDust

AGES = ["NEW", "WEEKS", "MONTHS", "YEARS", "ABANDONED"]


def realdust():
    W, H, T = 590, 300, 10
    rng = random.Random(12)
    S = iso.Scene(18, 312, 118, ambient="#2d326a", amb=.58)
    S.prefix = "d"
    S.line_min = CARD_P
    css, defs = [], []
    Dx, Dy, Hh = 10, 7.5, 4.4
    room(S, Dx, Dy, Hh, wall="#24283c", wall2="#2f3553", floor="#312834", cut="#a6b7dc", planks=.5,
         pools=[(5.8, 3.6, 3.1, "#879bff", .24), (4.8, 4.6, 2.6, "#ffa14a", .44)])
    DUST = ("du", "#b8b4c8")
    # dust on the floor too, a big quad over the boards
    S.add(quad([(0, 0, .004), (Dx, 0, .004), (Dx, Dy, .004), (0, Dy, .004)], (0, 0, 1), "#b8b4c8", layer=-1, op=1.0))
    S.nodes[-1].parts[0][1]["cls"] = "duf"
    S.nodes[-1].parts[0][1]["flat"] = True
    # a bookcase on the left wall
    S.add(box(0, .6, 0, .08, 3.4, 3.6, "#261f1b"))
    for y in (.6, 3.3):
        S.add(box(.08, y, 0, .9, y+.1, 3.6, "#553429"))
    S.add(box(0, .6, 3.6, .9, 3.4, 3.72, "#684e30", dust=DUST))
    for z in (.9, 1.8, 2.7):
        S.add(box(.05, .7, z, .85, 3.3, z + .08, "#2a1e1c"))
        y = .75
        while y < 3.2:
            w = rng.uniform(.1, .18)
            S.add(box(.15, y, z + .08, .8, y + w, z + .08 + rng.uniform(.45, .7),
                      rng.choice(["#bd5d43", "#698896", "#dbb76f", "#6a9970", "#743127"]), dust=DUST))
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
    S.add(cone(4.8, 4.6, 1.5, 1.95, .4, 8, "#c8a878", emit="#ffb659", glow=.8))
    S.light((4.8, 4.6, 1.48), "#ff983f", 1.85, 3.6)
    S.add(box(4.35, 4.15, .95, 4.75, 4.5, 1.05, "#5a4a3a", dust=DUST))   # a book left open
    # a dust sheet over something tall
    sheet = box(8.0, .4, 0, 9.6, 1.8, 2.2, "#757896", top="#9496ab", edge=.15, dust=DUST)
    for x in (8.22, 8.65, 9.28):
        sheet.line((x, 1.8, 2.1), (x-.1, 1.8, .2), "#17234c", 3, .28)
    S.add(sheet)
    S.add(box(7.9, .3, 0, 9.7, 1.9, .25, "#8a8698", dust=DUST))
    # A brass clock and two faded prints on the shadowed attic walls.
    clock = Node((1.2, 0, 2.1, 2.6, .07, 3.5))
    wall_plane(clock, "y", 1.2, 3.5, 30, 1.4,
               '<circle cx="15" cy="15" r="14" fill="#b38c5e"/>'
               '<circle cx="15" cy="15" r="12" fill="#131c35"/>'
               '<path d="M15 5v3M5 15h3M15 22v3M22 15h3M15 8v7h7" stroke="#eed6a1" stroke-width="2" fill="none"/>')
    S.add(clock)
    for j, ink in enumerate(("#b37258", "#528495")):
        y = 4.05 + j*1.24
        print_frame = Node((0, y, 2.12, .06, y+1.05, 3.54))
        wall_plane(print_frame, "x", y+1.05, 3.54, 26, 1.05,
                   '<rect width="26" height="34" fill="#7e6d63"/>'
                   '<rect x="2" y="2" width="22" height="30" fill="#1c2841"/>'
                   f'<path d="M4 26L12 11L19 21L22 16V28H4Z" fill="{ink}"/>'
                   '<path d="M16 6h4v4h-4Z" fill="#e6c992"/>')
        S.add(print_frame)
    # Project the four panes along parallel rays onto the boards.
    night_window(S, "y", 4.0, 5.8, 2.0, 3.6, rng, "dw", tint="#a7cdff", city=False)
    S.light((5.4, 2.2, 1.0), "#82b9ff", 2, 5.8)
    shaft = ""
    for x in (4.0, 4.96):
        for z in (2, 2.86):
            corners = [(x, z), (x+.84, z), (x+.84, z+.74), (x, z+.74)]
            landing = [(u+.48*v, 1.55*v, .01) for u, v in corners]
            pane = Node((0, 0, 0, Dx, Dy, .01), layer=-1)
            pane.raw(f'<path d="{S.path(landing)}" fill="#badcff" opacity=".48"/>')
            S.add(pane)
            beam = [(x, 0, z+.74), (x+.84, 0, z+.74), landing[2], landing[3]]
            shaft += f'<path d="{S.path(beam)}" fill="#93c7ff" opacity=".1"/>'
    motes = []
    for i in range(22):
        f = rng.random()
        x0, y0 = S.p(4.0 + 1.8 * rng.random() + 1.6 * f, 5.0 * f, 3.4 - 3.0 * f)
        motes.append(f'<rect class="mo" x="{n1(x0)}" y="{n1(y0)}" width="2.5" height="2.5" fill="#fff6ca" '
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
    decor = DetailLayer(S, W, H, 18)
    for x, y, z, w in [(.5, 5.4, .9, 1.1), (.5, 5.3, 1.6, .9), (.3, 6.9, .7, .9), (3.6, 1.35, 1.02, 2.4)]:
        decor.line(decor.at(x, y, z), decor.at(x+w, y, z), "#be8f61")
        u, v = decor.at(x+w/2, y, z-.18)
        decor.rect(u-1, v, 3, 3, "#ae8551")
        decor.dot(u, v+1, IRON[0])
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
                    "RealDust", "procedural dust", "DUSTINESS / AGE", "#a9b4e8", scene_post=decor.svg()+shaft + webs + "".join(motes))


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
    arrow = Node((5.1, 2.6, 4, 7.7, 3.4, 4.1))
    arrow.face([(5.1, 2.9, 4.1), (6.8, 2.9, 4.1), (6.8, 2.58, 4.1),
                (7.7, 3, 4.1), (6.8, 3.42, 4.1), (6.8, 3.1, 4.1), (5.1, 3.1, 4.1)],
               (0, 0, 1), "#ffcf69", flat=True)
    S.add(arrow)
    poles = DetailLayer(S, W, H, 93)
    sockets = []
    for x in (1.6, 11.15):
        u, v = poles.at(x, .3, 0)
        top = v-44
        sockets.append((u, top))
        poles.rect(u-1, top, 3, 44, RUST[1])
        poles.rect(u+1, top, 1, 44, RUST[3])
        poles.rect(u-6, top+2, 13, 2, IRON[2])
        for dx in (-5, 4):
            poles.rect(u+dx, top, 2, 3, IRON[3])
            poles.dot(u+dx+1, top, IRON[4])
        poles.ivy(u-1, top+22, 14)
    (a, b), (c, d) = sockets
    for dx, sag in [(-5, 4), (5, 8)]:
        poles.cable(a+dx, b, c+dx, d, sag, IRON[3])
    for i in range(1, 9):
        t = i / 9
        u, v = round(a+5+(c-a)*t), round(b+(d-b)*t+32*t*(1-t))
        poles.rect(u, v, 1, 2, IRON[2])
        poles.rect(u, v+2, 2, 2, "#ffc667")
        poles.dot(u, v+2, "#fffad5")
    # the grass: blades in screen bands so each band can lean from its roots
    bands = {}
    blade_n = 0
    for i in range(1500):
        x, y = rng.uniform(.4, Dx - .2), rng.uniform(.5, Dy - .2)
        if (x - .9) ** 2 + (y - .9) ** 2 < .1:
            continue
        bx, by = S.p(x, y, 0)
        patch = math.sin(1.8*x + .8*y) + math.cos(y*2.7 - x)
        hgt = rng.uniform(10, 23) + 3*patch
        lean = rng.uniform(.5, 3)
        wd = rng.uniform(1.8, 3.2)
        moon = x - .65*y + patch + rng.uniform(-1, 1)
        if (x - 1.3)**2 + (y - 1.3)**2 < 5:
            c = rng.choice(("#806932", "#b29b50", "#d0b879", "#797335"))
        elif moon > 7.75:
            c = rng.choice(("#427884", "#6594ad", "#578692", "#73adad"))
        elif moon > 3:
            c = rng.choice(("#1b3542", "#224859", "#366456", "#20535a"))
        else:
            c = rng.choice(("#131c28", "#152333", "#254531", "#1f343b"))
        by = 4*round(by/4)
        key = (by, int(bx // 48))
        bands.setdefault(key, []).append((by, f"M{n1(bx - wd / 2)} {n1(by)}L{n1(bx + lean)} {n1(by - hgt)}L{n1(bx + wd / 2)} {n1(by)}Z", c))
        if rng.random() < .12:
            tip = f"M{round(bx+lean)} {round(by-hgt)}h2v-4h-2z"
            bands[key].append((by, tip, "#ccf4fa" if moon > 4 else "#778e83"))
        blade_n += 1
    grass = []
    for (row, colx), blades in sorted(bands.items()):
        base = max(b[0] for b in blades)
        by_col = {}
        for _, d, c in blades:
            by_col.setdefault(c, []).append(d)
        paths = "".join(f'<path d="{"".join(v)}" fill="{c}"/>' for c, v in by_col.items())
        delay = (T - colx*.47 - row*.006) % T
        grass.append(f'<g class="bl" style="transform-origin:0 {n1(base)}px;animation-delay:{-delay:.2f}s">{paths}</g>')
    css.append(f".bl {{ animation: sway {T / 2}s {SINE} infinite alternate }}"
               f"@keyframes sway {{ from {{ transform: skewX(-6deg) }} to {{ transform: skewX(-26deg) }} }}")
    # Fireflies light the air over the grass. The wind itself is visible in
    # the phase offset between neighbouring bands, with no opaque moving strip.
    flies = "".join(f'<rect class="ff" x="{n1(rng.uniform(170, 470))}" y="{n1(rng.uniform(110, 210))}" width="2.5" height="2.5" fill="#ffe49a" '
                    f'style="animation-delay:{-rng.uniform(0, 4):.1f}s"/>' for _ in range(10))
    css.append(".ff { animation: ff 4s ease-in-out infinite alternate } @keyframes ff { 0% { transform: translate(0,0); opacity: .1 } "
               "50% { opacity: .9 } 100% { transform: translate(8px,-6px); opacity: .2 } }")
    hud = (ptext("CROSSWIND", 18, 18, 1.5, "#ffe49a")
           + ptext(f"{blade_n:,} BLADES", 18, 34, 1.25, "#a8c8b0"))
    return card_doc(W, H, S, defs, css, hud,
                    "Swayfield. One-click animated grass for Blender, in isometric pixel art: a floating meadow at night, a "
                    "fence and a lamp, long grass leaning in a crosswind, gusts racing across it, and the wind direction "
                    "gizmo over it all.",
                    "Swayfield", "wind-driven grass", "WIND / ROLLING MEADOW", "#9fe8b0", scene_post=poles.svg() + "".join(grass) + flies)


# ------------------------------------------------------------------ RealIndex

def realindex():
    W, H, T = 400, 300, 8
    rng = random.Random(4)
    S = iso.Scene(19, 196, 128, ambient="#262a4a", amb=.6)
    S.prefix = "x"
    S.line_min = CARD_P
    css, defs = [], []
    Dx, Dy, Hh = 7, 6, 4.0
    room(S, Dx, Dy, Hh, wall="#252a44", wall2="#2c304e", floor="#20243a", cut="#c8d0ff", planks=.6,
         pools=[(3.3, 3.3, 2.8, "#cef1ea", .4)])
    # open shelves on the left wall, a material ball on each spot
    y0, y1, zs = .4, 5.5, (0, 1.2, 2.4, 3.5)
    S.add(box(0, y0, 0, .06, y1, 3.6, "#141626"))
    for z in zs:
        shelf = box(.06, y0, z, .85, y1, z + .1, "#4a4f72", top="#5a608a", edge=.15)
        shelf.line((.86, y0, z+.04), (.86, y1, z+.04), "#89bcda", 1.6, .68)
        S.add(shelf)
    for j, color in enumerate(["#83624d", "#426777", "#915d35"]):
        a = .74 + j*1.52
        crate = box(.13, a, 2.5, .75, a+1.24, 3.13, color, edge=.17)
        crate.line((.76, a+.38, 2.87), (.76, a+.82, 2.87), "#e8d5aa", 2.7)
        S.add(crate)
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
        S.add(sphere(.53, y, z + .37, .37, base, rings=5, segs=10, layer=1, pick=pick, op=.75 if base == "#9ad4ff" else 1))
    S.light((2.6, 3.0, 1.6), "#dfe4ff", 1.9, 4.5)
    nb = sphere(.53, new_slot[1], new_slot[0] + .37, .37, "#6a8a4a", layer=1, rings=5, segs=10,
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
    S.add(box(4.05, .64, 1.0, 5.46, 1.02, 1.07, "#283243", edge=.4))
    S.add(box(5.66, .68, 1.0, 5.9, 1.02, 1.1, "#659996"))
    css.append(night_window(S, "y", .7, 3.1, 1.35, 3.4, rng, "xw"))
    S.light((2.9, 1.0, 2.0), "#ffcd83", .98, 3.6)
    S.light((4.8, 1.6, 1.6), "#aab8ff", 1.4, 4.5)
    # The parcel falls through the clear aisle, entirely in front of the
    # backdrop. Static depth sorting alone only knows its final footprint.
    x, y = 3.86, 3.78
    cx, cy = S.p(x, y)
    shadow = Node((x-.65, y-.65, 0, x+.65, y+.65, .01), layer=1)
    shadow.raw(f'<ellipse class="contact" cx="{cx}" cy="{cy}" rx="21" ry="10" fill="#040719"/>')
    S.add(shadow)
    dl = Node((x-.5, y-.5, 0, x+.5, y+.5, .74), layer=2, wrap='class="dl"')
    parcel = box(x-.5, y-.5, 0, x+.5, y+.5, .7, "#b57342", top="#eab264", edge=.24)
    parcel.face([(x+u, y+v, .7) for u,v in [(-.1,-.5),(.1,-.5),(.1,.5),(-.1,.5)]],
                (0, 0, 1), "#ffdd98", flat=True)
    parcel.face([(x+u, y+.501, z) for u,z in [(-.1,.7),(.1,.7),(.1,.46),(-.1,.46)]],
                (0, 1, 0), "#e8bb70", flat=True)
    parcel.face([(x+.501, y+v, z) for v,z in [(-.3,.48),(.19,.48),(.19,.18),(-.3,.18)]],
                (1, 0, 0), "#ffefd3", flat=True)
    dl.add(parcel)
    S.add(dl)
    S.add(box(5.84, 3.84, 0, 6.64, 4.64, .7, "#3a2a2a", edge=.12))   # a plant
    decor = DetailLayer(S, W, H, 152)
    decor.plant((6.24, 4.24, .7), 10)
    for j in range(3):
        decor.ivy(*decor.at(6.35+j*.18, 0, 3.86), 8+3*j)
    S.add(quad([(2.2, 2.4, .005), (5.0, 2.4, .005), (5.0, 5.0, .005), (2.2, 5.0, .005)], (0, 0, 1), "#2a2f52", layer=-1))
    pct = lambda s: f"{100 * s / T:.2f}%"
    # Quadratic free fall, a small rebound, then a settling tap. Only the
    # shadow tightens on approach, the carton keeps its size and orientation.
    css += [f""".dl {{ animation: dl {T}s linear infinite }}
    @keyframes dl {{
      0% {{ transform:translateY(-215px); opacity:1; animation-timing-function:cubic-bezier(.333,0,.667,.333) }}
      {pct(1.19)} {{ transform:translateY(0); animation-timing-function:ease-out }}
      {pct(1.33)} {{ transform:translateY(-3px); animation-timing-function:ease-in }}
      {pct(1.47)}, {pct(4.2)} {{ transform:translateY(0); opacity:1 }}
      {pct(4.4)}, 100% {{ transform:translateY(0); opacity:0 }}
    }}
    .contact {{ transform-origin:{n1(cx)}px {n1(cy)}px; animation:contact {T}s ease-in infinite }}
    @keyframes contact {{
      0% {{ transform:scale(1.75); opacity:0 }}
      {pct(1.19)}, {pct(1.47)}, {pct(4.2)} {{ transform:scale(1); opacity:.8 }}
      {pct(1.33)} {{ transform:scale(1.1); opacity:.55 }}
      {pct(4.4)},100% {{ opacity:0 }}
    }}""",
            f".nb {{ transform-box: fill-box; transform-origin: center; animation: nb {T}s steps(4, end) infinite }} "
            f"@keyframes nb {{ 0%, {pct(4.3)} {{ transform: scale(0) }} {pct(4.8)}, 100% {{ transform: scale(1) }} }}",
            f".pg {{ transform-origin: 3px 0; animation: pg {T}s linear infinite }} @keyframes pg {{ 0%, {pct(1.5)} {{ transform: scaleX(0) }} "
            f"{pct(4.2)}, 100% {{ transform: scaleX(1) }} }}",
            f".h1 {{ animation: h1 {T}s steps(1, end) infinite }} @keyframes h1 {{ {pct(4.4)} {{ opacity: 0 }} }}",
            f".h2 {{ animation: h2 {T}s steps(1, end) infinite; opacity: 0 }} @keyframes h2 {{ {pct(4.4)} {{ opacity: 1 }} 100% {{ opacity: 1 }} }}"]
    hud = (ptext("REALINDEX", 18, 16, 1.25, "#8a90b8")
           + ptext("CONVERTING 1 OF 1", 18, 30, 1.25, "#c8d0ff", cls="h1")
           + ptext("UP TO DATE", 18, 30, 1.25, "#9fe8b0", cls="h2"))
    return card_doc(W, H, S, defs, css, hud,
                    "RealIndex. Drop a download in a folder and it shows up in Blender, in isometric pixel art: a download box "
                    "drops into a room, the screen converts it, and a new material ball appears in the one empty cubby among "
                    "bricks, chrome, checker, glass and slate.",
                    "RealIndex", "asset importer", "ASSETS / 6", "#c8d0ff", scene_post=decor.svg())
