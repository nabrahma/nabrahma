#!/usr/bin/env python3
"""
Generate every animated card the profile README shows, into assets/.

    python scripts/gen_profile.py

The cards are abstract on purpose. Each project gets a mood, a name and one
line; the detail lives in the project's own repository.

Rules this file keeps, because GitHub serves these through <img>:
  * no scripts, no external fonts, no external images. Everything is inline.
  * CSS animations and SMIL only.
  * every looping element animates on a clock that divides its card's period,
    so nothing drifts out of phase however long the page stays open.
  * prefers-reduced-motion turns motion off, and the resting state of every
    element is its visible state, so a still card still reads.
  * no em or en dashes in any visible text.
"""

import base64
import io
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

SANS = ('-apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI Variable Display", '
        '"Segoe UI", Inter, "Helvetica Neue", Helvetica, Arial, sans-serif')
MONO = ('ui-monospace, "SF Mono", SFMono-Regular, "Cascadia Code", "JetBrains Mono", '
        'Menlo, Consolas, monospace')


# ---------------------------------------------------------------- helpers

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def f1(x):
    return f"{x:.1f}".rstrip("0").rstrip(".") if abs(x) > 1e-9 else "0"


def kf(name, period, stops):
    """@keyframes from (seconds, css) stops on a clock of `period` seconds."""
    body = " ".join(f"{100 * t / period:.3f}% {{ {css} }}" for t, css in stops)
    return f"@keyframes {name} {{ {body} }}"


def png_uri(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def mono_w(text, size, spacing=0.0):
    return len(text) * (size * 0.61 + spacing)


BASE_CSS = f"""
    .sans {{ font-family: {SANS} }}
    .mono {{ font-family: {MONO} }}
    .eyebrow {{ font: 500 10.5px {MONO}; letter-spacing: 2.6px; fill: rgba(255,255,255,.55) }}
    .title {{ font: 700 30px {SANS}; letter-spacing: -.8px; fill: #fafafa }}
    .tag {{ font: 400 14px {SANS}; fill: rgba(255,255,255,.62) }}
    .rise {{ animation: rise 1s cubic-bezier(.2,.8,.2,1) both }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(10px) }} to {{ opacity: 1; transform: none }} }}
"""

REDUCED = """
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { animation: none !important; transition: none !important }
    }
"""


def card(w, h, label, body, css="", defs="", r=22, bg="#08090d"):
    """A rounded dark card: transparent corners, a hairline border and grain."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
  <title>{esc(label)}</title>
  <style>{BASE_CSS}{css}{REDUCED}</style>
  <defs>
    <clipPath id="card"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch" result="n"/>
      <feColorMatrix in="n" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .07 0"/>
    </filter>
    <linearGradient id="edge" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity=".16"/>
      <stop offset=".5" stop-color="#fff" stop-opacity=".05"/>
      <stop offset="1" stop-color="#fff" stop-opacity=".09"/>
    </linearGradient>
    <linearGradient id="scrim" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{bg}" stop-opacity="0"/>
      <stop offset="1" stop-color="{bg}" stop-opacity=".92"/>
    </linearGradient>
    {defs}
  </defs>
  <g clip-path="url(#card)">
    <rect width="{w}" height="{h}" fill="{bg}"/>
{body}
    <rect width="{w}" height="{h}" filter="url(#grain)" opacity=".9"/>
  </g>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="url(#edge)"/>
</svg>
"""


def label_block(x, y_bottom, eyebrow, title, tag, accent, delay=0.0):
    """Eyebrow, title and tagline, anchored at the bottom-left of a tile."""
    return f"""
    <g class="rise" style="animation-delay:{delay:.2f}s">
      <circle cx="{x + 3}" cy="{y_bottom - 76}" r="3" fill="{accent}"><animate attributeName="opacity" values="1;.25;1" dur="2.4s" repeatCount="indefinite"/></circle>
      <text class="eyebrow" x="{x + 14}" y="{y_bottom - 72}">{esc(eyebrow)}</text>
      <text class="title" x="{x}" y="{y_bottom - 36}">{esc(title)}</text>
      <text class="tag" x="{x}" y="{y_bottom - 12}">{esc(tag)}</text>
    </g>"""


def arrow_badge(w, accent):
    return f"""
    <g transform="translate({w - 46} 18)" opacity=".8">
      <rect width="28" height="28" rx="14" fill="rgba(255,255,255,.06)" stroke="rgba(255,255,255,.14)"/>
      <path d="M10.5 17.5 L17.5 10.5 M12 10.5 H17.5 V16" fill="none" stroke="{accent}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
    </g>"""


def blob(id_, color, opacity):
    return (f'<radialGradient id="{id_}"><stop offset="0" stop-color="{color}" stop-opacity="{opacity}"/>'
            f'<stop offset=".55" stop-color="{color}" stop-opacity="{opacity * .35:.3f}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')


# ---------------------------------------------------------------- 3D

def icosphere(subdiv):
    t = (1 + 5 ** .5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
         (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
         (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
         (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    verts = [np.array(p, float) / np.linalg.norm(p) for p in v]
    for _ in range(subdiv):
        cache, nf = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                m = verts[a] + verts[b]
                verts.append(m / np.linalg.norm(m))
                cache[k] = len(verts) - 1
            return cache[k]
        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    V = np.array(verts)
    # put vertex 0 on +Y, so a turn of 72 degrees about Y maps the mesh onto itself
    a = V[0]
    axis = np.cross(a, [0, 1, 0])
    s, c = np.linalg.norm(axis), a @ np.array([0, 1, 0])
    if s > 1e-9:
        k = axis / s
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R = np.eye(3) + s * K + (1 - c) * K @ K
        V = V @ R.T
    edges = sorted({(min(p, q), max(p, q)) for tri in f for p, q in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))})
    return V, edges


def wire_frames(V, edges, cx, cy, R, frames, sweep, tilt, snap=0.0, dist=4.0):
    """Per frame: (front path, back path, dots path). Hidden edges collapse to a point."""
    out = []
    ct, st = math.cos(tilt), math.sin(tilt)
    for k in range(frames + 1):
        ang = sweep * k / frames
        ca, sa = math.cos(ang), math.sin(ang)
        x = V[:, 0] * ca + V[:, 2] * sa
        z = -V[:, 0] * sa + V[:, 2] * ca
        y = V[:, 1]
        y, z = y * ct - z * st, y * st + z * ct
        sc = dist / (dist - z)
        px, py = cx + R * x * sc, cy - R * y * sc
        if snap:
            px, py = np.round(px / snap) * snap, np.round(py / snap) * snap
        fr, bk = [], []
        for a, b in edges:
            mx, my = (px[a] + px[b]) / 2, (py[a] + py[b]) / 2
            seg = f"M{f1(px[a])} {f1(py[a])}L{f1(px[b])} {f1(py[b])}"
            dot = f"M{f1(mx)} {f1(my)}L{f1(mx)} {f1(my)}"
            if (z[a] + z[b]) / 2 > 0:
                fr.append(seg); bk.append(dot)
            else:
                fr.append(dot); bk.append(seg)
        dots = "".join(f"M{f1(px[i])} {f1(py[i])}h0" for i in range(len(V)) if True)
        out.append(("".join(fr), "".join(bk), dots))
    return out


def smil_d(values, dur):
    return f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" calcMode="linear" values="{";".join(values)}"/>'


# ---------------------------------------------------------------- hero

def hero():
    W, H = 1000, 430
    V, E = icosphere(1)
    fr = wire_frames(V, E, 500, 196, 168, 24, 2 * math.pi / 5, math.radians(16))
    front = smil_d([a for a, _, _ in fr], 6)
    back = smil_d([b for _, b, _ in fr], 6)
    dots = smil_d([c for _, _, c in fr], 6)

    defs = "".join([
        blob("bV", "#7c3aed", .55), blob("bB", "#2563eb", .45), blob("bO", "#f97316", .40),
        blob("bT", "#14b8a6", .35), blob("bP", "#db2777", .35),
        """<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="250" y1="0" x2="750" y2="0">
          <stop offset="0" stop-color="#ffffff"/><stop offset=".42" stop-color="#ffffff"/>
          <stop offset=".48" stop-color="#c4b5fd"/><stop offset=".52" stop-color="#fdba74"/>
          <stop offset=".58" stop-color="#ffffff"/><stop offset="1" stop-color="#ffffff"/>
          <animateTransform attributeName="gradientTransform" type="translate" values="-560 0;560 0;560 0" keyTimes="0;.55;1" dur="7s" repeatCount="indefinite"/>
        </linearGradient>
        <linearGradient id="wire" gradientUnits="userSpaceOnUse" x1="330" y1="40" x2="670" y2="360">
          <stop offset="0" stop-color="#a78bfa"/><stop offset=".55" stop-color="#e0e7ff"/><stop offset="1" stop-color="#fb923c"/>
        </linearGradient>
        <radialGradient id="vig" cx=".5" cy=".45" r=".75">
          <stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".65"/>
        </radialGradient>
        <linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
        </linearGradient>
        <radialGradient id="halo"><stop offset="0" stop-color="#07080c" stop-opacity=".7"/><stop offset="1" stop-color="#07080c" stop-opacity="0"/></radialGradient>
        <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".8" fill="#fff" fill-opacity=".12"/></pattern>
        <radialGradient id="dmask"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>
        <mask id="dm"><rect width="1000" height="430" fill="url(#dmask)"/></mask>"""
    ])

    css = """
    .drift1 { animation: d1 26s ease-in-out infinite alternate }
    .drift2 { animation: d2 22s ease-in-out infinite alternate }
    .drift3 { animation: d3 30s ease-in-out infinite alternate }
    .drift4 { animation: d4 24s ease-in-out infinite alternate }
    @keyframes d1 { to { transform: translate(140px, 60px) scale(1.15) } }
    @keyframes d2 { to { transform: translate(-160px, 40px) scale(.9) } }
    @keyframes d3 { to { transform: translate(90px, -70px) scale(1.2) } }
    @keyframes d4 { to { transform: translate(-80px, -50px) scale(1.1) } }
    .blend { mix-blend-mode: screen }
    .ring { transform-origin: 500px 196px; animation: spin 60s linear infinite }
    .ring.r2 { animation-duration: 90s; animation-direction: reverse }
    @keyframes spin { to { transform: rotate(360deg) } }
    .name { font: 700 96px """ + SANS + """; letter-spacing: -4px }
    .sub  { font: 500 12px """ + MONO + """; letter-spacing: 7px; fill: rgba(255,255,255,.62) }
    .pill { fill: rgba(255,255,255,.045); stroke: rgba(255,255,255,.13) }
    .ptx  { font: 400 11.5px """ + MONO + """; fill: rgba(255,255,255,.72); letter-spacing: .4px }
    .cue  { font: 400 11px """ + MONO + """; fill: rgba(255,255,255,.38); letter-spacing: 1px }
    .scan { animation: scan 9s cubic-bezier(.5,0,.5,1) infinite }
    @keyframes scan { 0% { transform: translateY(-40px); opacity: 0 } 15% { opacity: .5 } 70% { opacity: .35 } 100% { transform: translateY(470px); opacity: 0 } }
    .caret { animation: blink 1s steps(1) infinite }
    @keyframes blink { 50% { opacity: 0 } }
    """

    pills = ["game dev tools", "technical art", "blender", "unity", "trading engines"]
    widths = [mono_w(p, 11.5, .4) + 30 for p in pills]
    gap = 10
    total = sum(widths) + gap * (len(pills) - 1)
    x = 500 - total / 2
    chips = []
    for i, (p, w) in enumerate(zip(pills, widths)):
        chips.append(f'<g class="rise" style="animation-delay:{.9 + i * .08:.2f}s">'
                     f'<rect class="pill" x="{f1(x)}" y="318" width="{f1(w)}" height="28" rx="14"/>'
                     f'<text class="ptx" x="{f1(x + w / 2)}" y="336" text-anchor="middle">{p}</text></g>')
        x += w + gap

    # an orbit with a satellite, around the name
    orbit = """
    <g class="ring"><ellipse cx="500" cy="196" rx="300" ry="300" fill="none" stroke="#fff" stroke-opacity=".05"/>
      <circle cx="800" cy="196" r="2.6" fill="#fdba74"/><circle cx="800" cy="196" r="9" fill="#fdba74" opacity=".18"/></g>
    <g class="ring r2"><ellipse cx="500" cy="196" rx="236" ry="236" fill="none" stroke="#fff" stroke-opacity=".06" stroke-dasharray="2 7"/>
      <circle cx="264" cy="196" r="2.2" fill="#a78bfa"/><circle cx="264" cy="196" r="8" fill="#a78bfa" opacity=".2"/></g>"""

    body = f"""
    <rect width="{W}" height="{H}" fill="url(#dots)" mask="url(#dm)"/>
    <g class="blend">
      <g class="drift1"><circle cx="300" cy="90" r="330" fill="url(#bV)"/></g>
      <g class="drift2"><circle cx="820" cy="360" r="300" fill="url(#bO)"/></g>
      <g class="drift3"><circle cx="120" cy="420" r="300" fill="url(#bT)"/></g>
      <g class="drift4"><circle cx="760" cy="40" r="260" fill="url(#bB)"/></g>
      <g class="drift1"><circle cx="560" cy="250" r="200" fill="url(#bP)"/></g>
    </g>
    <rect width="{W}" height="{H}" fill="url(#vig)"/>
    {orbit}
    <g fill="none" stroke-linecap="round">
      <path stroke="#fff" stroke-opacity=".07" stroke-width="1">{back}</path>
      <path stroke="url(#wire)" stroke-opacity=".34" stroke-width="1">{front}</path>
      <path stroke="#fff" stroke-opacity=".3" stroke-width="2.4">{dots}</path>
    </g>
    <ellipse cx="500" cy="236" rx="330" ry="120" fill="url(#halo)"/>
    <g class="scan"><rect x="0" y="0" width="{W}" height="1" fill="url(#sweep)"/></g>

    <g class="rise" style="animation-delay:.15s">
      <text class="name" x="500" y="232" text-anchor="middle" fill="#000" opacity=".35" transform="translate(0 6)">nabrahma</text>
      <text class="name" x="500" y="232" text-anchor="middle" fill="url(#shine)">nabrahma</text>
    </g>
    <text class="sub rise" style="animation-delay:.5s" x="500" y="286" text-anchor="middle">TOOLS · TECHNICAL ART · SYSTEMS</text>
    {"".join(chips)}
    <g class="rise" style="animation-delay:1.4s">
      <text class="cue" x="500" y="398" text-anchor="middle">building tools that get out of the artist's way<tspan class="caret">_</tspan></text>
    </g>"""
    return card(W, H, "nabrahma. Tools, technical art and systems.", body, css, defs, r=26)


# ---------------------------------------------------------------- PS2CC

def dither_backdrop(w, h, px):
    """A 16-bit style ordered-dither gradient, as small as possible, shown pixelated."""
    gw, gh = w // px, h // px
    yy, xx = np.mgrid[0:gh, 0:gw]
    u, v = xx / gw, yy / gh
    stops = np.array([[18, 10, 46], [88, 28, 135], [219, 39, 119], [251, 146, 60]], float)
    t = np.clip(.15 + .85 * (u * .55 + (1 - v) * .65) - .25, 0, 1) * (len(stops) - 1)
    i = np.clip(t.astype(int), 0, len(stops) - 2)
    fr = (t - i)[..., None]
    col = stops[i] * (1 - fr) + stops[i + 1] * fr
    glow = np.exp(-(((u - .78) / .3) ** 2 + ((v - .42) / .45) ** 2))[..., None]
    col = col * (.35 + .65 * glow)
    bayer = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16 - .5
    tile = np.tile(bayer, (gh // 4 + 1, gw // 4 + 1))[:gh, :gw, None]
    lv = np.array([7, 7, 3], float)  # a tight palette so the dither reads
    q = np.clip(np.floor(col / 255 * lv + .5 + tile), 0, lv) / lv * 255
    return Image.fromarray(q.astype(np.uint8), "RGB")


def ps2cc():
    W, H = 590, 300
    bgimg = png_uri(dither_backdrop(W, H, 5))
    V, E = icosphere(0)
    # vertex snapping, the way that era's hardware wobbled
    fr = wire_frames(V, E, 430, 128, 92, 30, 2 * math.pi / 5, math.radians(22), snap=4)
    front = smil_d([a for a, _, _ in fr], 5)
    back = smil_d([b for _, b, _ in fr], 5)
    dots = smil_d([c for _, _, c in fr], 5)

    defs = """
    <pattern id="scan" width="4" height="3" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000" fill-opacity=".38"/></pattern>
    <linearGradient id="roll" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="crt" cx=".5" cy=".5" r=".72"><stop offset=".6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".7"/></radialGradient>"""
    css = """
    .px { image-rendering: pixelated; image-rendering: crisp-edges }
    .roll { animation: roll 6s linear infinite }
    @keyframes roll { from { transform: translateY(-90px) } to { transform: translateY(330px) } }
    .il { animation: il .12s steps(1) infinite }
    @keyframes il { 50% { transform: translateY(1px) } }
    .hud { font: 500 9.5px """ + MONO + """; fill: rgba(255,255,255,.6); letter-spacing: 1.6px }
    .ctr { font: 600 9.5px """ + MONO + """; fill: #fdba74; letter-spacing: 1.6px }
    .breathe { animation: br 5s ease-in-out infinite }
    @keyframes br { 50% { opacity: .75 } }
    """
    body = f"""
    <image class="px breathe" href="{bgimg}" width="{W}" height="{H}" preserveAspectRatio="none"/>
    <g fill="none" stroke-linecap="square" stroke-linejoin="miter">
      <path stroke="#fff" stroke-opacity=".18" stroke-width="1">{back}</path>
      <path stroke="#fff" stroke-opacity=".92" stroke-width="1.5">{front}</path>
      <path stroke="#fdba74" stroke-width="4">{dots}</path>
    </g>
    <rect class="il" width="{W}" height="{H + 2}" y="-1" fill="url(#scan)"/>
    <g class="roll"><rect width="{W}" height="90" fill="url(#roll)"/></g>
    <rect width="{W}" height="{H}" fill="url(#crt)"/>
    <text class="hud" x="26" y="34">16-BIT · 448i</text>
    <text class="ctr" x="{W - 64}" y="34" text-anchor="end">TRI BUDGET OK</text>
    <rect y="{H - 150}" width="{W}" height="150" fill="url(#scrim)"/>
    {label_block(26, H - 26, "GAME DEV TOOL · UNITY", "PS2CC", "Characters from another era.", "#fb923c")}
    {arrow_badge(W, "#fdba74")}"""
    return card(W, H, "PS2CC. Characters from another era.", body, css, defs, bg="#0b0614")


# ---------------------------------------------------------------- ShortCircuit

def shortcircuit():
    W, H = 400, 300
    rnd = random.Random(7)
    n = 90
    xs = np.linspace(-10, W + 10, n)
    p, pts = 0.0, []
    for i in range(n):
        p += rnd.gauss(0, 1.0)
        # a run up, a stall, a fade: the only shape this tile cares about
        u = i / n
        trend = 95 * math.exp(-((u - .52) / .2) ** 2) - 40 * max(0, u - .52)
        pts.append(176 - trend - p * 1.1)
    path = "M" + " L".join(f"{f1(x)} {f1(y)}" for x, y in zip(xs, pts))
    length = sum(math.hypot(xs[i + 1] - xs[i], pts[i + 1] - pts[i]) for i in range(n - 1))
    L = int(length) + 20
    T = 8

    bars = []
    for i in range(34):
        x = 14 + i * 11.2
        h = 8 + rnd.random() * 34
        d = rnd.random() * 2
        col = "#22c55e" if rnd.random() > .32 else "#f43f5e"
        bars.append(f'<rect class="vb" x="{f1(x)}" y="{f1(300 - h)}" width="4" height="{f1(h)}" rx="1" fill="{col}" style="animation-delay:-{d:.2f}s;transform-origin:{f1(x + 2)}px 300px"/>')

    defs = blob("gG", "#22c55e", .5) + blob("gT", "#14b8a6", .35) + f"""
    <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#14b8a6" stop-opacity="0"/><stop offset=".35" stop-color="#22c55e"/><stop offset="1" stop-color="#bbf7d0"/>
    </linearGradient>
    <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#22c55e" stop-opacity=".22"/><stop offset="1" stop-color="#22c55e" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="reveal"><rect class="rv" x="-10" y="0" width="{W + 20}" height="{H}"/></clipPath>
    <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0H0V40" fill="none" stroke="#fff" stroke-opacity=".045"/></pattern>"""
    css = f"""
    .draw {{ stroke-dasharray: {L}; animation: draw {T}s cubic-bezier(.45,0,.2,1) infinite }}
    {kf("draw", T, [(0, f"stroke-dashoffset:{L}; opacity:1"), (5.2, "stroke-dashoffset:0; opacity:1"), (7.2, "stroke-dashoffset:0; opacity:1"), (8, "stroke-dashoffset:0; opacity:0")])}
    .rv {{ animation: rv {T}s cubic-bezier(.45,0,.2,1) infinite; transform-box: view-box }}
    {kf("rv", T, [(0, "transform: scaleX(0)"), (5.2, "transform: scaleX(1)"), (7.2, "transform: scaleX(1); opacity:1"), (8, "transform: scaleX(1); opacity:0")])}
    .vb {{ animation: vb 2s ease-in-out infinite alternate }}
    @keyframes vb {{ from {{ transform: scaleY(.25); opacity: .25 }} to {{ transform: scaleY(1); opacity: .7 }} }}
    .lvl {{ animation: lvl {T}s ease infinite }}
    {kf("lvl", T, [(0, "opacity:0"), (3.4, "opacity:0"), (3.8, "opacity:1"), (7.2, "opacity:1"), (8, "opacity:0")])}
    .ping {{ transform-origin: 200px 84px; animation: ping {T}s ease-out infinite }}
    {kf("ping", T, [(0, "opacity:0; transform: scale(.2)"), (3.4, "opacity:0; transform: scale(.2)"), (3.5, "opacity:1; transform: scale(.2)"), (4.6, "opacity:0; transform: scale(2.4)"), (8, "opacity:0")])}
    """
    # where the line peaks, roughly: mark it
    peak = int(np.argmin(pts[: n * 2 // 3]))
    px, py = xs[peak], pts[peak]
    body = f"""
    <g style="mix-blend-mode:screen"><circle cx="300" cy="60" r="220" fill="url(#gG)"/><circle cx="40" cy="240" r="200" fill="url(#gT)"/></g>
    <rect width="{W}" height="{H}" fill="url(#grid)"/>
    <g>{"".join(bars)}</g>
    <g clip-path="url(#reveal)"><path d="{path} L{W + 10} {H} L-10 {H} Z" fill="url(#area)"/></g>
    <path class="draw" d="{path}" fill="none" stroke="url(#line)" stroke-width="2" stroke-linejoin="round"/>
    <g class="lvl">
      <line x1="0" x2="{W}" y1="{f1(py - 10)}" y2="{f1(py - 10)}" stroke="#f43f5e" stroke-opacity=".8" stroke-dasharray="3 5"/>
      <line x1="0" x2="{W}" y1="{f1(py + 46)}" y2="{f1(py + 46)}" stroke="#a3e635" stroke-opacity=".7" stroke-dasharray="3 5"/>
    </g>
    <g class="ping" style="transform-origin:{f1(px)}px {f1(py)}px"><circle cx="{f1(px)}" cy="{f1(py)}" r="10" fill="none" stroke="#bbf7d0"/></g>
    <rect y="{H - 150}" width="{W}" height="150" fill="url(#scrim)"/>
    {label_block(26, H - 26, "TRADING ENGINE · LIVE", "ShortCircuit", "Proves it, or it doesn't trade.", "#4ade80", .1)}
    {arrow_badge(W, "#86efac")}"""
    return card(W, H, "ShortCircuit. Proves it, or it doesn't trade.", body, css, defs, bg="#050b08")


# ---------------------------------------------------------------- RealWorn

def realworn():
    W, H = 400, 300
    T = 10
    defs = """
    <filter id="plaster" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".012 .03" numOctaves="4" seed="3"/>
      <feColorMatrix values="0 0 0 0 .62  0 0 0 0 .58  0 0 0 0 .53  1.1 0 0 0 -.2"/>
    </filter>
    <filter id="brick" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="3" seed="9"/>
      <feColorMatrix values="0 0 0 0 .55  0 0 0 0 .22  0 0 0 0 .14  1.2 0 0 0 0"/>
    </filter>
    <filter id="erode" x="-20%" y="-20%" width="140%" height="140%">
      <feTurbulence type="fractalNoise" baseFrequency=".045" numOctaves="4" seed="21" result="t"/>
      <feDisplacementMap in="SourceGraphic" in2="t" scale="46" xChannelSelector="R" yChannelSelector="G"/>
    </filter>
    <filter id="erodeSoft" x="-30%" y="-30%" width="160%" height="160%">
      <feTurbulence type="fractalNoise" baseFrequency=".045" numOctaves="4" seed="21" result="t"/>
      <feDisplacementMap in="SourceGraphic" in2="t" scale="46" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="7"/>
    </filter>
    <mask id="rim">
      <rect width="400" height="300" fill="#000"/>
      <g filter="url(#erodeSoft)"><ellipse class="grow" cx="214" cy="118" rx="132" ry="90" fill="#fff"/></g>
    </mask>
    <linearGradient id="rake" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff7ed" stop-opacity=".22"/><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".55"/>
    </linearGradient>
    <filter id="grime" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".02 .06" numOctaves="4" seed="5"/>
      <feColorMatrix values="0 0 0 0 .1  0 0 0 0 .08  0 0 0 0 .06  0 0 0 -2.4 1.45"/>
    </filter>
    <linearGradient id="dirtfall" x1="0" y1="0" x2="0" y2="1"><stop offset=".35" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>
    <mask id="dirtm"><rect width="400" height="300" fill="url(#dirtfall)"/></mask>
    <mask id="hole">
      <rect width="400" height="300" fill="#000"/>
      <g filter="url(#erode)"><ellipse class="grow" cx="214" cy="118" rx="120" ry="78" fill="#fff"/></g>
    </mask>
    <pattern id="bricks" width="56" height="26" patternUnits="userSpaceOnUse">
      <rect width="56" height="26" fill="#3a1c14"/>
      <rect x="1.5" y="1.5" width="53" height="10" rx="1.5" fill="#8f3f2b"/>
      <rect x="-27" y="14.5" width="53" height="10" rx="1.5" fill="#7d3526"/>
      <rect x="29" y="14.5" width="53" height="10" rx="1.5" fill="#9a4a33"/>
    </pattern>"""
    css = f"""
    .grow {{ transform-box: fill-box; transform-origin: center; animation: grow {T}s cubic-bezier(.3,.7,.2,1) infinite }}
    {kf("grow", T, [(0, "transform: scale(0)"), (1.0, "transform: scale(0)"), (4.6, "transform: scale(1)"), (8.4, "transform: scale(1)"), (9.6, "transform: scale(0)"), (10, "transform: scale(0)")])}
    .dirt {{ animation: dirt {T}s ease infinite }}
    {kf("dirt", T, [(0, "opacity:0"), (4.6, "opacity:0"), (6.2, "opacity:.85"), (8.4, "opacity:.85"), (9.6, "opacity:0")])}
    .brush {{ animation: brush {T}s cubic-bezier(.4,0,.2,1) infinite }}
    {kf("brush", T, [(0, "transform: translate(120px,170px); opacity:0"), (1.0, "transform: translate(150px,150px); opacity:1"),
                      (2.2, "transform: translate(250px,90px); opacity:1"), (3.4, "transform: translate(180px,80px); opacity:1"),
                      (4.6, "transform: translate(290px,140px); opacity:1"), (5.2, "transform: translate(300px,150px); opacity:0"),
                      (10, "transform: translate(120px,170px); opacity:0")])}
    """
    body = f"""
    <rect width="{W}" height="{H}" fill="url(#bricks)"/>
    <rect width="{W}" height="{H}" filter="url(#brick)" opacity=".55" style="mix-blend-mode:multiply"/>
    <g>
      <rect width="{W}" height="{H}" fill="#57514b"/>
      <rect width="{W}" height="{H}" filter="url(#plaster)" opacity=".85"/>
      <rect width="{W}" height="{H}" fill="#000" opacity=".75" mask="url(#rim)"/>
    </g>
    <rect width="{W}" height="{H}" fill="url(#bricks)" mask="url(#hole)"/>
    <rect width="{W}" height="{H}" fill="url(#rake)"/>
    <g class="dirt" mask="url(#dirtm)"><rect width="{W}" height="{H}" filter="url(#grime)"/></g>
    <g class="brush"><circle r="26" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="1.4"/><circle r="2" fill="#fff"/></g>
    <rect width="{W}" height="{H}" fill="#08090d" opacity=".28"/>
    <rect y="{H - 160}" width="{W}" height="160" fill="url(#scrim)"/>
    {label_block(26, H - 26, "SURFACES · BLENDER", "RealWorn", "Wear, painted on.", "#f59e0b", .1)}
    {arrow_badge(W, "#fcd34d")}"""
    return card(W, H, "RealWorn. Wear, painted on.", body, css, defs, bg="#0c0907")


# ---------------------------------------------------------------- RealDust

def realdust():
    W, H = 590, 300
    T = 12
    rnd = random.Random(11)
    motes = []
    for i in range(70):
        # most motes sit in the beam, a few drift outside it
        tt = rnd.random()
        x0 = 330 + tt * -230 + rnd.gauss(0, 46)
        y0 = -10 + tt * 300 + rnd.gauss(0, 20)
        r = rnd.choice([.6, .8, 1, 1.2, 1.6, 2.2])
        dur = rnd.choice([6, 12])
        dx, dy = rnd.uniform(-22, 22), rnd.uniform(-26, 10)
        op = .9 if r < 1.3 else .6
        delay = -rnd.uniform(0, dur)
        tw = rnd.choice([2, 3, 4])
        motes.append(
            f'<g style="animation: m{i} {dur}s ease-in-out {delay:.2f}s infinite alternate">'
            f'<circle cx="{f1(x0)}" cy="{f1(y0)}" r="{r}" fill="#fff4dc" opacity="{op}" style="animation: tw {tw}s ease-in-out {delay:.2f}s infinite alternate"/></g>')
        motes.append(f"<style>@keyframes m{i} {{ to {{ transform: translate({f1(dx)}px,{f1(dy)}px) }} }}</style>")
    mote_css = "".join(m for m in motes if m.startswith("<style>")).replace("<style>", "").replace("</style>", "")
    mote_svg = "".join(m for m in motes if not m.startswith("<style>"))

    defs = blob("warm", "#f59e0b", .45) + """
    <linearGradient id="beam" x1="1" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fde68a" stop-opacity=".5"/><stop offset=".6" stop-color="#fcd34d" stop-opacity=".12"/><stop offset="1" stop-color="#fcd34d" stop-opacity="0"/>
    </linearGradient>
    <filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="14"/></filter>
    <filter id="bloom" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <linearGradient id="settle" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e7d8bd" stop-opacity="0"/><stop offset="1" stop-color="#e7d8bd" stop-opacity=".22"/></linearGradient>"""
    css = mote_css + f"""
    @keyframes tw {{ from {{ opacity: .15 }} to {{ opacity: 1 }} }}
    .beam {{ animation: beam 6s ease-in-out infinite alternate }}
    @keyframes beam {{ from {{ opacity: .7 }} to {{ opacity: 1 }} }}
    .settle {{ animation: settle {T}s ease-in-out infinite }}
    {kf("settle", T, [(0, "opacity:.2"), (9, "opacity:1"), (11, "opacity:1"), (12, "opacity:.2")])}
    .age {{ font: 500 9.5px {MONO}; letter-spacing: 2px; fill: rgba(255,240,210,.5) }}
    """
    ages = ["WEEKS", "MONTHS", "YEARS", "ABANDONED"]
    age_txt = []
    for i, a in enumerate(ages):
        t0 = i * 3
        stops = [(0, "opacity:0"), (max(t0, 0.001), "opacity:0"), (t0 + .4, "opacity:1"), (t0 + 2.6, "opacity:1"), (t0 + 3, "opacity:0"), (T, "opacity:0")]
        if i == 0:
            stops = [(0, "opacity:1"), (2.6, "opacity:1"), (3, "opacity:0"), (T, "opacity:0")]
        css += f".ag{i} {{ animation: ag{i} {T}s linear infinite }} " + kf(f"ag{i}", T, stops)
        age_txt.append(f'<text class="age ag{i}" x="{W - 64}" y="34" text-anchor="end">AGE · {a}</text>')

    body = f"""
    <circle cx="470" cy="20" r="260" fill="url(#warm)"/>
    <g class="beam" filter="url(#soft)">
      <path d="M380 -20 L520 -20 L230 320 L40 320 Z" fill="url(#beam)"/>
      <path d="M430 -20 L480 -20 L250 320 L170 320 Z" fill="url(#beam)" opacity=".8"/>
    </g>
    <rect y="220" width="{W}" height="80" fill="url(#settle)" class="settle"/>
    <g filter="url(#bloom)">{mote_svg}</g>
    {"".join(age_txt)}
    <rect y="{H - 150}" width="{W}" height="150" fill="url(#scrim)"/>
    {label_block(26, H - 26, "ATMOSPHERE · BLENDER", "RealDust", "Time, settled.", "#fbbf24", .1)}
    {arrow_badge(W, "#fde68a")}"""
    return card(W, H, "RealDust. Time, settled.", body, css, defs, bg="#0d0a06")


# ---------------------------------------------------------------- Swayfield

def swayfield():
    W, H = 590, 300
    rnd = random.Random(5)
    T = 4
    layers = [  # (count, base y, height range, width, colour, opacity)
        (120, 246, (30, 60), 2.0, "#134e4a", .9),
        (110, 270, (50, 96), 2.6, "#15803d", .95),
        (130, 304, (80, 150), 3.4, "#4ade80", 1.0),
    ]
    blades = []
    for li, (cnt, y0, (hmin, hmax), bw, col, op) in enumerate(layers):
        for _ in range(cnt):
            x = rnd.uniform(-10, W + 10)
            h = rnd.uniform(hmin, hmax)
            lean = rnd.uniform(-8, 18)
            w = bw * rnd.uniform(.8, 1.3)
            d = (f"M{f1(x - w)} {y0} Q{f1(x - w * .2 + lean * .4)} {f1(y0 - h * .6)} {f1(x + lean)} {f1(y0 - h)} "
                 f"Q{f1(x + w * .2 + lean * .4)} {f1(y0 - h * .6)} {f1(x + w)} {y0} Z")
            lag = (x / W) * 1.6  # the gust travels left to right
            amp = rnd.uniform(.7, 1.2) * (1 + li * .35)
            blades.append((li, f'<path d="{d}" class="b{li}" style="transform-origin:{f1(x)}px {y0}px;'
                               f'animation-delay:{lag - T:.2f}s;--a:{amp:.2f}"/>'))
    blades_svg = "\n".join(b for _, b in blades)

    defs = blob("sun", "#fb923c", .55) + blob("moon", "#38bdf8", .25) + """
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#050b14"/><stop offset=".55" stop-color="#0b2530"/><stop offset="1" stop-color="#1f3b2a"/>
    </linearGradient>
    <linearGradient id="g0" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#022c22"/><stop offset="1" stop-color="#115e59"/></linearGradient>
    <linearGradient id="g1" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#052e16"/><stop offset="1" stop-color="#22c55e"/></linearGradient>
    <linearGradient id="g2" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#052e16"/><stop offset=".7" stop-color="#4ade80"/><stop offset="1" stop-color="#d9f99d"/></linearGradient>
    <linearGradient id="gust" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#ecfccb" stop-opacity="0"/><stop offset=".5" stop-color="#ecfccb" stop-opacity=".55"/><stop offset="1" stop-color="#ecfccb" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#052e16" stop-opacity="0"/><stop offset=".35" stop-color="#03160c"/><stop offset="1" stop-color="#020a06"/></linearGradient>
    <filter id="gblur" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="16 8"/></filter>"""
    css = f"""
    .b0 {{ fill: url(#g0); animation: sway {T}s ease-in-out infinite }}
    .b1 {{ fill: url(#g1); animation: sway {T}s ease-in-out infinite }}
    .b2 {{ fill: url(#g2); animation: sway {T}s ease-in-out infinite }}
    @keyframes sway {{
      0%, 100% {{ transform: rotate(calc(-2deg * var(--a, 1))) }}
      45% {{ transform: rotate(calc(11deg * var(--a, 1))) }}
      60% {{ transform: rotate(calc(7deg * var(--a, 1))) }}
    }}
    .gust {{ animation: gust {T}s cubic-bezier(.45,0,.55,1) infinite; mix-blend-mode: screen }}
    @keyframes gust {{ 0% {{ transform: translateX(-320px) }} 100% {{ transform: translateX({W + 60}px) }} }}
    .fly {{ animation: fly 8s ease-in-out infinite alternate }}
    @keyframes fly {{ to {{ transform: translate(30px,-14px) }} }}
    """
    flies = "".join(f'<circle class="fly" cx="{rnd.uniform(40, W - 40):.0f}" cy="{rnd.uniform(110, 210):.0f}" r="1.3" fill="#fef08a" '
                    f'style="animation-delay:-{rnd.uniform(0, 8):.1f}s"><animate attributeName="opacity" values="0;1;0" dur="{rnd.choice([2, 4])}s" begin="-{rnd.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>'
                    for _ in range(14))
    body = f"""
    <rect width="{W}" height="{H}" fill="url(#sky)"/>
    <circle cx="470" cy="210" r="240" fill="url(#sun)"/>
    <circle cx="90" cy="40" r="180" fill="url(#moon)"/>
    {flies}
    <rect y="236" width="{W}" height="70" fill="url(#ground)"/>
    {blades_svg}
    <g class="gust"><rect x="0" y="150" width="280" height="160" fill="url(#gust)" filter="url(#gblur)"/></g>
    <rect x="0" y="0" width="{W}" height="140" fill="url(#scrim)" transform="rotate(180 {W / 2} 70)"/>
    {label_block(26, 116, "GEOMETRY NODES · BLENDER", "Swayfield", "Wind you can direct.", "#a3e635", .1)}
    {arrow_badge(W, "#d9f99d")}"""
    return card(W, H, "Swayfield. Wind you can direct.", body, css, defs, bg="#050b14")


# ---------------------------------------------------------------- RealIndex

def realindex():
    W, H = 400, 300
    T = 6
    cols, rows, s, g = 9, 4, 30, 9
    gx = (W - (cols * s + (cols - 1) * g)) / 2
    gy = 28
    drop_c, drop_r = 4, 1
    tiles = []
    pal = ["#38bdf8", "#818cf8", "#22d3ee", "#a78bfa"]
    rnd = random.Random(3)
    for r in range(rows):
        for c in range(cols):
            x, y = gx + c * (s + g), gy + r * (s + g)
            dist = math.hypot(c - drop_c, r - drop_r)
            t0 = 1.15 + dist * .12
            col = rnd.choice(pal)
            name = f"t{r}_{c}"
            tiles.append(f'<rect class="tile {name}" x="{f1(x)}" y="{f1(y)}" width="{s}" height="{s}" rx="7" fill="{col}" '
                         f'style="transform-origin:{f1(x + s / 2)}px {f1(y + s / 2)}px"/>')
            tiles.append(("css", f".{name} {{ animation: {name} {T}s cubic-bezier(.2,.8,.2,1) infinite }} " +
                          kf(name, T, [(0, "opacity:.07; transform: scale(1)"), (t0, "opacity:.07; transform: scale(1)"),
                                       (t0 + .18, "opacity:.95; transform: scale(.82)"), (t0 + .7, "opacity:.22; transform: scale(1)"),
                                       (T, "opacity:.07; transform: scale(1)")])))
    css = "".join(t[1] for t in tiles if isinstance(t, tuple))
    tiles_svg = "".join(t for t in tiles if isinstance(t, str))
    cx = gx + drop_c * (s + g)
    cy = gy + drop_r * (s + g)
    css += f"""
    .drop {{ animation: drop {T}s cubic-bezier(.6,0,.9,.4) infinite }}
    {kf("drop", T, [(0, "transform: translateY(-160px) rotate(-12deg); opacity:0"), (.25, "opacity:1"),
                     (1.15, "transform: translateY(0) rotate(0); opacity:1"), (1.4, "transform: translateY(0) scale(.6); opacity:0"), (T, "opacity:0")])}
    .wave {{ transform-origin: {f1(cx + s / 2)}px {f1(cy + s / 2)}px; animation: wave {T}s ease-out infinite }}
    {kf("wave", T, [(0, "transform: scale(.2); opacity:0"), (1.15, "transform: scale(.2); opacity:.9"), (2.6, "transform: scale(6); opacity:0"), (T, "opacity:0")])}
    """
    defs = blob("cy", "#0ea5e9", .45) + blob("vi", "#6366f1", .4)
    body = f"""
    <circle cx="320" cy="40" r="220" fill="url(#cy)"/><circle cx="40" cy="260" r="200" fill="url(#vi)"/>
    {tiles_svg}
    <circle class="wave" cx="{f1(cx + s / 2)}" cy="{f1(cy + s / 2)}" r="20" fill="none" stroke="#7dd3fc" stroke-width="1.2"/>
    <g class="drop"><g transform="translate({f1(cx)} {f1(cy)})">
      <rect width="{s}" height="{s}" rx="7" fill="#e0f2fe"/>
      <path d="M8 11h14M8 16h10M8 21h12" stroke="#0369a1" stroke-width="1.8" stroke-linecap="round"/>
    </g></g>
    <rect y="{H - 160}" width="{W}" height="160" fill="url(#scrim)"/>
    {label_block(26, H - 26, "ASSET PIPELINE · BLENDER", "RealIndex", "Drop it. It's there.", "#38bdf8", .1)}
    {arrow_badge(W, "#7dd3fc")}"""
    return card(W, H, "RealIndex. Drop it. It's there.", body, css, defs, bg="#060912")


# ---------------------------------------------------------------- stack

def stack():
    W, H = 1000, 176
    rows = [
        (["Blender", "Geometry Nodes", "Shader Nodes", "Cycles", "EEVEE", "Unity", "URP", "Three.js", "FBX", "glTF"], "#fb923c", 46, False),
        (["Python", "Go", "TypeScript", "C#", "C++", "asyncio", "PostgreSQL", "Docker", "Kubernetes", "Wails", "React"], "#a78bfa", 38, True),
    ]
    out, css = [], f".chip {{ font: 400 12px {MONO}; letter-spacing: .3px; fill: rgba(255,255,255,.78) }}"
    for ri, (items, accent, dur, rev) in enumerate(rows):
        x, chips = 0.0, []
        for it in items:
            w = mono_w(it, 12, .3) + 40
            chips.append(f'<g transform="translate({f1(x)} 0)"><rect width="{f1(w)}" height="34" rx="17" fill="rgba(255,255,255,.04)" stroke="rgba(255,255,255,.12)"/>'
                         f'<circle cx="17" cy="17" r="3" fill="{accent}"/><text class="chip" x="28" y="21.5">{esc(it)}</text></g>')
            x += w + 12
        span = x
        y = 64 + ri * 50
        group = "".join(chips)
        name = f"mq{ri}"
        frm, to = (f"-{f1(span)}px", "0px") if rev else ("0px", f"-{f1(span)}px")
        css += f".{name} {{ animation: {name} {dur}s linear infinite }} @keyframes {name} {{ from {{ transform: translateX({frm}) }} to {{ transform: translateX({to}) }} }}"
        out.append(f'<g transform="translate(0 {y})"><g class="{name}">'
                   + "".join(f'<g transform="translate({f1(k * span)} 0)">{group}</g>' for k in range(3)) + "</g></g>")
    defs = blob("sv", "#7c3aed", .35) + blob("so", "#f97316", .3) + """
    <linearGradient id="fade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#000"/><stop offset=".12" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#000"/>
    </linearGradient>
    <mask id="edges"><rect width="1000" height="176" fill="url(#fade)"/></mask>"""
    body = f"""
    <circle cx="160" cy="180" r="300" fill="url(#sv)"/><circle cx="860" cy="0" r="280" fill="url(#so)"/>
    <text class="eyebrow" x="500" y="36" text-anchor="middle">STACK</text>
    <g mask="url(#edges)">{"".join(out)}</g>"""
    return card(W, H, "Stack: Blender, Geometry Nodes, Unity, Three.js, Python, Go, TypeScript, C#, C++, PostgreSQL, Docker, Kubernetes.", body, css, defs, r=24)


# ---------------------------------------------------------------- buttons

ICONS = {
    "globe": '<circle cx="9" cy="9" r="7.2"/><path d="M1.8 9h14.4M9 1.8c2.2 2.1 2.2 12.3 0 14.4M9 1.8c-2.2 2.1-2.2 12.3 0 14.4"/>',
    "in": '<rect x="1.8" y="1.8" width="14.4" height="14.4" rx="3"/><path d="M5.6 8v4.8M5.6 5.4v.1M8.6 12.8V8M8.6 10.2c0-1.4 3.8-2.2 3.8.6v2"/>',
    "pad": '<rect x="1.5" y="5" width="15" height="9" rx="4.5"/><path d="M5 9.5h3M6.5 8v3M12 8.6v.1M13.4 10.2v.1"/>',
    "mail": '<rect x="1.8" y="3.6" width="14.4" height="10.8" rx="2.4"/><path d="M2.6 4.8 9 9.6l6.4-4.8"/>',
}


def button(label, icon, accent, accent2):
    w = round(mono_w(label, 13, 0) * .92 + 74)
    h = 46
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
  <title>{esc(label)}</title>
  <style>
    .lb {{ font: 600 13.5px {SANS}; fill: #f4f4f5; letter-spacing: .1px }}
    {REDUCED}
  </style>
  <defs>
    <linearGradient id="ring" gradientUnits="objectBoundingBox" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{accent}"/><stop offset=".5" stop-color="#ffffff" stop-opacity=".08"/><stop offset="1" stop-color="{accent2}"/>
      <animateTransform attributeName="gradientTransform" type="rotate" values="0 .5 .5;360 .5 .5" dur="5s" repeatCount="indefinite"/>
    </linearGradient>
    <radialGradient id="glow" cx=".2" cy=".5" r=".9"><stop offset="0" stop-color="{accent}" stop-opacity=".28"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
  </defs>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="#0b0c10"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="url(#glow)"/>
  <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{(h - 2) / 2}" fill="none" stroke="url(#ring)" stroke-width="1.4"/>
  <g transform="translate(20 14)" fill="none" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>
  <text class="lb" x="46" y="28">{esc(label)}</text>
</svg>
"""


# ---------------------------------------------------------------- headings

def heading(num, eyebrow, title, accent):
    W, H = 1000, 66
    tw = round(len(title) * 15.2)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">
  <title>{esc(title)}</title>
  <style>
    .eb {{ font: 500 10.5px {MONO}; letter-spacing: 2.6px; fill: {accent} }}
    .tt {{ font: 700 26px {SANS}; letter-spacing: -.6px; fill: #f4f4f5 }}
    .rl {{ stroke: rgba(255,255,255,.1) }}
    @media (prefers-color-scheme: light) {{ .tt {{ fill: #111114 }} .rl {{ stroke: rgba(0,0,0,.1) }} }}
    .in {{ animation: in .9s cubic-bezier(.2,.8,.2,1) both }}
    @keyframes in {{ from {{ opacity: 0; transform: translateX(-10px) }} to {{ opacity: 1; transform: none }} }}
    .run {{ animation: run 8s cubic-bezier(.45,0,.55,1) infinite }}
    @keyframes run {{ 0% {{ transform: translateX(-200px); opacity: 0 }} 15% {{ opacity: 1 }} 85% {{ opacity: 1 }} 100% {{ transform: translateX({W}px); opacity: 0 }} }}
    {REDUCED}
  </style>
  <defs><linearGradient id="lead" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{accent}" stop-opacity="0"/><stop offset="1" stop-color="{accent}"/></linearGradient></defs>
  <text class="eb in" x="2" y="18">{esc(num)}  ·  {esc(eyebrow)}</text>
  <text class="tt in" x="0" y="50" style="animation-delay:.12s">{esc(title)}</text>
  <line class="rl" x1="{min(tw + 24, 700)}" y1="41" x2="{W}" y2="41"/>
  <g class="run"><rect x="0" y="40.3" width="180" height="1.4" rx=".7" fill="url(#lead)"/></g>
</svg>
"""


# ---------------------------------------------------------------- main

def main():
    files = {
        "hero.svg": hero(),
        "card-ps2cc.svg": ps2cc(),
        "card-shortcircuit.svg": shortcircuit(),
        "card-realworn.svg": realworn(),
        "card-realdust.svg": realdust(),
        "card-swayfield.svg": swayfield(),
        "card-realindex.svg": realindex(),
        "card-stack.svg": stack(),
        "btn-portfolio.svg": button("Portfolio", "globe", "#a78bfa", "#f472b6"),
        "btn-linkedin.svg": button("LinkedIn", "in", "#60a5fa", "#22d3ee"),
        "btn-itch.svg": button("itch.io", "pad", "#fb7185", "#fb923c"),
        "btn-email.svg": button("Email", "mail", "#fb923c", "#facc15"),
        "h-tools.svg": heading("01", "GAME DEV TOOLS AND SYSTEMS", "Things I make", "#fb923c"),
        "h-blender.svg": heading("02", "BLENDER EXTENSIONS", "Realism, without the node spaghetti", "#a3e635"),
        "h-oss.svg": heading("03", "UPSTREAM", "Open source", "#60a5fa"),
    }
    OUT.mkdir(exist_ok=True)
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print(f"{name:26s} {len(svg.encode()) / 1024:7.1f} KB")


if __name__ == "__main__":
    main()
