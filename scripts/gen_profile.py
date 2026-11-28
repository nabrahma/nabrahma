#!/usr/bin/env python3
"""
Generate every animated card the profile README shows, into assets/.

    python scripts/gen_profile.py

The look is a terminal rice: deep navy, white line art, monospace bars, and
animated ASCII scenes, all computed here with numpy and written out as SVG.

Rules this file keeps, because GitHub serves these through <img>:
  * no scripts, no external fonts, no external images. Everything is inline.
  * CSS animations and SMIL only.
  * motion is continuous transforms and opacity, never swapped frames, so
    the browser draws it at the display's own frame rate.
  * loops start in phase through negative animation delays.
  * prefers-reduced-motion pauses everything where it stands.
  * no em or en dashes in any visible text.
"""

import math
import random
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

MONO = ('ui-monospace, "JetBrains Mono", "Cascadia Code", "SF Mono", SFMono-Regular, '
        'Menlo, Consolas, "Liberation Mono", monospace')

BG = "#0e0f17"       # desktop
PANEL = "#11121b"    # windows
BAR = "#0a0b11"      # bars
FG = "#d5d8e6"       # ink
MID = "#8b90aa"
DIM = "#4a4f6a"
LINE = "#262938"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def f1(x):
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


REDUCED = """
    @media (prefers-reduced-motion: reduce) {
      * { animation-play-state: paused !important }
    }"""


def svg(w, h, label, body, css="", defs=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" xml:space="preserve">
  <title>{esc(label)}</title>
  <style>
    .m {{ font-family: {MONO} }}
    {css}
    {REDUCED}
  </style>
  <defs>{defs}</defs>
{body}
</svg>
"""


# ---------------------------------------------------------------- ascii engine

RAMP = " .:-=+*#%@"
TONES = ["#3b4058", "#626886", "#9aa0bd", "#e4e7f2"]
NB = " "
ASPECT = 1.8  # a char cell is about this much taller than it is wide


def to_glyphs(b):
    """Brightness in [0,1] to a char grid."""
    idx = np.clip((b * (len(RAMP) - 1) + .5).astype(int), 0, len(RAMP) - 1)
    return np.array(list(RAMP))[idx]


def tones(b):
    return np.clip((np.asarray(b) * 4).astype(int), 0, 3)


def run(s, x0, y, cw, fill):
    """
    One row of glyphs as a <text>. Browsers collapse leading and repeated
    spaces in SVG text, so the row is trimmed, placed at its first glyph,
    filled with non-breaking spaces, and pinned to its exact width.
    """
    a = len(s) - len(s.lstrip())
    t = s.strip()
    if not t:
        return ""
    t = t.replace(" ", NB)
    return (f'<text x="{f1(x0 + a * cw)}" y="{f1(y)}" fill="{fill}" textLength="{f1(len(t) * cw)}" '
            f'lengthAdjust="spacing">{esc(t)}</text>')


# ---------------------------------------------------------------- window chrome

def window(w, h, title, tag, mode, name, body, css="", defs="", label=""):
    """A terminal window: a title row, the content, and a statusline."""
    sl_y = h - 24
    mode_w = len(mode) * 7 + 18
    name_w = len(name) * 7.2 + 20
    chrome = f"""
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{PANEL}" stroke="{LINE}"/>
  <g class="m" font-size="10.5">
    <circle cx="16" cy="14" r="3" fill="{DIM}"/><circle cx="27" cy="14" r="3" fill="{DIM}"/><circle cx="38" cy="14" r="3" fill="{DIM}"/>
    <text x="{w / 2}" y="17.5" text-anchor="middle" fill="{MID}">{esc(title)}</text>
    <text x="{w - 14}" y="17.5" text-anchor="end" fill="{DIM}">zsh</text>
  </g>
  <line x1="1" x2="{w - 1}" y1="27.5" y2="27.5" stroke="{LINE}"/>
  <g clip-path="url(#sl)">
    <rect x="1" y="{sl_y}" width="{w - 2}" height="23" fill="{BAR}"/>
    <rect x="1" y="{sl_y}" width="{mode_w}" height="23" fill="{FG}"/>
    <text class="m" x="{1 + mode_w / 2}" y="{sl_y + 15.5}" text-anchor="middle" font-size="10" font-weight="700" fill="{BAR}" letter-spacing="1">{mode}</text>
    <rect x="{1 + mode_w}" y="{sl_y}" width="{name_w}" height="23" fill="#2a2d3e"/>
    <text class="m" x="{1 + mode_w + 10}" y="{sl_y + 15.5}" font-size="11" font-weight="700" fill="{FG}">{esc(name)}</text>
    <text class="m" x="{1 + mode_w + name_w + 12}" y="{sl_y + 15.5}" font-size="10.5" fill="{MID}">{esc(tag)}</text>
    <text class="m" x="{w - 12}" y="{sl_y + 15.5}" text-anchor="end" font-size="10" fill="{DIM}">utf-8  1:1</text>
  </g>"""
    clips = (f'<clipPath id="content"><rect x="1" y="28" width="{w - 2}" height="{sl_y - 28}"/></clipPath>'
             f'<clipPath id="sl"><path d="M1 {sl_y} H{w - 1} V{h - 10} A9 9 0 0 1 {w - 10} {h - 1} H10 A9 9 0 0 1 1 {h - 10} Z"/></clipPath>')
    return svg(w, h, label or f"{name}. {tag}", chrome + f'\n  <g clip-path="url(#content)">{body}</g>', css, defs + clips)


# ---------------------------------------------------------------- hero

def ring_arc(cx, cy, rx, ry, upper):
    sweep = 1 if upper else 0
    return f"M{f1(cx - rx)} {f1(cy)} A{f1(rx)} {f1(ry)} 0 0 {sweep} {f1(cx + rx)} {f1(cy)}"


def hero():
    W, H = 1000, 560
    rnd = random.Random(42)
    css = f"""
    .bar {{ font: 400 10.5px {MONO} }}
    .tw {{ animation: tw 4s ease-in-out infinite alternate }}
    @keyframes tw {{ from {{ opacity: .15 }} to {{ opacity: 1 }} }}
    .rip {{ transform-origin: 500px 458px; animation: rip 9s linear infinite }}
    @keyframes rip {{ 0% {{ transform: scale(.16); opacity: 0 }} 8% {{ opacity: .9 }} 100% {{ transform: scale(1); opacity: 0 }} }}
    .head {{ transform-origin: 503px 350px; animation: look 12s ease-in-out infinite }}
    @keyframes look {{ 0%, 100% {{ transform: rotate(0deg) }} 50% {{ transform: rotate(-3deg) }} }}
    .breath {{ transform-origin: 500px 458px; animation: br 6s ease-in-out infinite }}
    @keyframes br {{ 50% {{ transform: scaleY(1.008) }} }}
    .spot {{ animation: spot 12s linear infinite }}
    @keyframes spot {{ from {{ transform: translateX(-70px) }} to {{ transform: translateX(70px) }} }}
    .shoot {{ animation: shoot 12s cubic-bezier(.3,0,.7,1) infinite }}
    @keyframes shoot {{ 0%, 62% {{ transform: translate(0,0); opacity: 0 }} 64% {{ opacity: 1 }} 72% {{ transform: translate(-260px,120px); opacity: 0 }} 100% {{ opacity: 0 }} }}
    .orbit {{ transform-origin: 790px 178px; animation: orb 24s linear infinite }}
    @keyframes orb {{ to {{ transform: rotate(360deg) }} }}
    .blink {{ animation: blink 1s steps(1) infinite }}
    @keyframes blink {{ 50% {{ opacity: 0 }} }}
    .cpu {{ opacity: 0; animation: cpu 12s steps(1) infinite }}
    @keyframes cpu {{ 0% {{ opacity: 1 }} 25% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}
    .type {{ animation: type 2.4s steps(23, end) .6s both }}
    @keyframes type {{ from {{ width: 0 }} to {{ width: 190px }} }}
    """
    defs = f"""
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0b0c13"/><stop offset=".7" stop-color="#121424"/><stop offset="1" stop-color="#151729"/>
    </linearGradient>
    <linearGradient id="tail" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{FG}" stop-opacity="0"/><stop offset="1" stop-color="{FG}"/></linearGradient>
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="10"/></clipPath>
    <clipPath id="scene"><rect x="0" y="28" width="{W}" height="{H - 56}"/></clipPath>
    <clipPath id="sat"><circle cx="790" cy="178" r="54"/></clipPath>
    <clipPath id="jup"><circle cx="250" cy="132" r="40"/></clipPath>
    <clipPath id="sml"><circle cx="356" cy="92" r="15"/></clipPath>
    <clipPath id="typer"><rect class="type" x="60" y="378" width="190" height="20"/></clipPath>"""

    stars = []
    for _ in range(300):
        x, y = rnd.uniform(4, W - 4), rnd.uniform(34, 420)
        r = rnd.choice([.45, .55, .7, .9, 1.2])
        if rnd.random() < .3:
            stars.append(f'<circle class="tw" cx="{f1(x)}" cy="{f1(y)}" r="{r}" fill="{FG}" style="animation-delay:-{rnd.uniform(0, 4):.2f}s"/>')
        else:
            stars.append(f'<circle cx="{f1(x)}" cy="{f1(y)}" r="{r}" fill="{FG}" opacity="{rnd.uniform(.25, .8):.2f}"/>')
    for x, y in ((120, 70), (640, 60), (930, 300), (420, 210), (880, 90)):
        stars.append(f'<g class="tw" style="animation-delay:-{rnd.uniform(0, 4):.1f}s" stroke="{FG}" stroke-width=".8">'
                     f'<line x1="{x - 4}" x2="{x + 4}" y1="{y}" y2="{y}"/><line x1="{x}" x2="{x}" y1="{y - 4}" y2="{y + 4}"/></g>')

    # the ringed planet
    sx, sy, sr = 790, 178, 54
    bands = []
    for yy, wdt in ((-38, 1), (-30, 2.4), (-20, 1), (-12, 4), (-2, 1), (6, 2.2), (14, 1), (22, 5), (33, 1.2), (41, 2)):
        bands.append(f'<line x1="{sx - sr}" x2="{sx + sr}" y1="{sy + yy}" y2="{sy + yy}" stroke="{FG}" stroke-width="{wdt}" opacity=".85"/>')
    ring_back, ring_front = [], []
    for rx, ry, wdt, op in ((122, 25, 1.2, .9), (112, 22.5, 3.2, .8), (100, 20, 1, .7), (94, 18.8, .8, .5)):
        ring_back.append(f'<path d="{ring_arc(sx, sy, rx, ry, True)}" fill="none" stroke="{FG}" stroke-width="{wdt}" opacity="{op}"/>')
        ring_front.append(f'<path d="{ring_arc(sx, sy, rx, ry, False)}" fill="none" stroke="{FG}" stroke-width="{wdt}" opacity="{op}"/>')
    saturn = f"""
    <g transform="rotate(-16 {sx} {sy})">{"".join(ring_back)}</g>
    <circle cx="{sx}" cy="{sy}" r="{sr}" fill="{BG}"/>
    <g clip-path="url(#sat)">{"".join(bands)}
      <g class="spot"><ellipse cx="{sx - 10}" cy="{sy + 14}" rx="9" ry="3.4" fill="{BG}" stroke="{FG}" stroke-width="1"/></g>
      <circle cx="{sx + 26}" cy="{sy - 22}" r="{sr + 8}" fill="{BG}" opacity=".55"/>
    </g>
    <circle cx="{sx}" cy="{sy}" r="{sr}" fill="none" stroke="{FG}" stroke-width="1.4"/>
    <g transform="rotate(-16 {sx} {sy})">{"".join(ring_front)}</g>
    <g class="orbit"><circle cx="{sx + 158}" cy="{sy}" r="3.2" fill="{BG}" stroke="{FG}"/></g>"""

    # the banded planet, its moon, and the small ones
    jx, jy, jr = 250, 132, 40
    wav = []
    for i, yy in enumerate(range(-36, 40, 7)):
        amp = 1.6 if i % 2 else .8
        pts = " ".join(f"{f1(jx - jr + t)} {f1(jy + yy + amp * math.sin(t / 7 + i))}" for t in range(0, 2 * jr + 1, 4))
        wav.append(f'<polyline points="{pts}" fill="none" stroke="{FG}" stroke-width="{1.6 if i % 3 == 0 else .8}" opacity=".8"/>')
    hatch = "".join(f'<line x1="{336 + k * 6}" y1="72" x2="{356 + k * 6}" y2="112" stroke="{FG}" stroke-width=".9"/>' for k in range(-3, 6))
    planets = f"""
    <circle cx="{jx}" cy="{jy}" r="{jr}" fill="{BG}"/>
    <g clip-path="url(#jup)">{"".join(wav)}</g>
    <circle cx="{jx}" cy="{jy}" r="{jr}" fill="none" stroke="{FG}" stroke-width="1.4"/>
    <circle cx="306" cy="186" r="12" fill="{BG}" stroke="{FG}" stroke-width="1.2"/>
    <circle cx="302" cy="183" r="2.2" fill="none" stroke="{FG}" stroke-width=".8"/><circle cx="310" cy="190" r="1.4" fill="none" stroke="{FG}" stroke-width=".8"/>
    <circle cx="356" cy="92" r="15" fill="{BG}"/>
    <g clip-path="url(#sml)">{hatch}</g>
    <circle cx="356" cy="92" r="15" fill="none" stroke="{FG}" stroke-width="1.2"/>
    <circle cx="186" cy="214" r="6" fill="{BG}" stroke="{FG}" stroke-width="1.1"/>
    <circle cx="640" cy="120" r="4" fill="{FG}"/>
    <circle cx="912" cy="250" r="7.5" fill="{BG}" stroke="{FG}" stroke-width="1.1"/>"""

    # the water: hand drawn rings, then rings that keep leaving the figure
    cx, cy = 500, 458
    rings = []
    rr = 84
    while rr < 640:
        for j in range(2):
            rx = rr + rnd.uniform(-2.5, 2.5)
            dash = " ".join(f"{rnd.randint(30, 160)} {rnd.randint(4, 22)}" for _ in range(4))
            op = max(.12, .85 - rr / 760) * (1 if j == 0 else .5)
            rings.append(f'<ellipse cx="{cx}" cy="{f1(cy + rnd.uniform(-1, 1))}" rx="{f1(rx)}" ry="{f1(rx * .2)}" fill="none" stroke="{FG}" '
                         f'stroke-width="{.9 if j == 0 else .6}" opacity="{op:.2f}" stroke-dasharray="{dash}" stroke-dashoffset="{rnd.randint(0, 300)}"/>')
        rr += rnd.uniform(11, 19)
    ripples = "".join(f'<ellipse class="rip" cx="{cx}" cy="{cy}" rx="560" ry="112" fill="none" stroke="{FG}" stroke-width="1.3" '
                      f'vector-effect="non-scaling-stroke" style="animation-delay:-{k * 1.8:.1f}s"/>' for k in range(5))
    front = "".join(f'<path d="{ring_arc(cx, cy, rx, rx * .2, False)}" fill="none" stroke="{FG}" stroke-width="1" opacity=".9"/>'
                    for rx in (88, 100, 113))

    figure = f"""
    <g class="breath">
      <path d="M486 362 C468 366 446 374 438 394 C431 412 429 440 428 459 L572 459 C571 440 569 412 563 394 C555 374 534 366 518 362 Z"
            fill="#06070b" stroke="{FG}" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M489 336 L515 336 L519 364 L486 364 Z" fill="#06070b"/>
      <path d="M489 338 L486 364 M515 338 L519 364" stroke="{FG}" stroke-width="1.5" fill="none"/>
      <g class="head">
        <ellipse cx="505" cy="318" rx="27" ry="33" transform="rotate(-22 505 318)" fill="#06070b" stroke="{FG}" stroke-width="1.5"/>
        <ellipse cx="523" cy="303" rx="3" ry="4.4" transform="rotate(-30 523 303)" fill="{FG}"/>
      </g>
      <rect x="430" y="456" width="140" height="8" fill="#151729"/>
    </g>"""

    cpu = "".join(f'<text class="cpu" x="{W - 250}" y="18" text-anchor="end" fill="{MID}" style="animation-delay:-{(4 - k) * 3}s">cpu {v}%</text>'
                  for k, v in enumerate((23, 31, 18, 27)))
    top = f"""
    <rect width="{W}" height="28" fill="{BAR}"/><line x1="0" x2="{W}" y1="28" y2="28" stroke="{LINE}"/>
    <g class="bar">
      <rect x="8" y="6" width="22" height="16" rx="3" fill="{FG}"/><text x="19" y="18" text-anchor="middle" fill="{BAR}" font-weight="700">I</text>
      <text x="44" y="18" fill="{MID}">II</text><text x="64" y="18" fill="{MID}">III</text><text x="90" y="18" fill="{MID}">IV</text>
      <text x="124" y="18" fill="{DIM}">15 GB</text>
      <text x="{W / 2}" y="18" text-anchor="middle" fill="{MID}">nabrahma@void : ~/readme</text>
      {cpu}
      <text x="{W - 186}" y="18" text-anchor="end" fill="{MID}">49°C</text>
      <text x="{W - 110}" y="18" text-anchor="end" fill="{MID}">▮▮▮▯ 100%</text>
      <text x="{W - 14}" y="18" text-anchor="end" fill="{FG}">06<tspan class="blink">:</tspan>58</text>
    </g>"""
    bottom = f"""
    <rect y="{H - 28}" width="{W}" height="28" fill="{BAR}"/><line x1="0" x2="{W}" y1="{H - 28}" y2="{H - 28}" stroke="{LINE}"/>
    <g class="bar">
      <rect x="8" y="{H - 22}" width="78" height="16" rx="3" fill="{FG}"/><text x="47" y="{H - 10}" text-anchor="middle" fill="{BAR}" font-weight="700">nabrahma</text>
      <text x="100" y="{H - 10}" fill="{MID}">tools · technical art · systems</text>
      <text x="{W / 2}" y="{H - 10}" text-anchor="middle" fill="{DIM}">♪ the quiet before a build</text>
      <text x="{W - 14}" y="{H - 10}" text-anchor="end" fill="{MID}">github.com/nabrahma</text>
    </g>"""
    widget = f"""
    <g class="m">
      <text x="60" y="324" fill="{FG}" font-size="40" font-weight="300" letter-spacing="1">nabrahma</text>
      <text x="62" y="350" fill="{MID}" font-size="12" letter-spacing="2.4">TOOLS · TECH ART · SYSTEMS</text>
      <g clip-path="url(#typer)"><text x="62" y="392" fill="{DIM}" font-size="12">~ $ make things quietly</text></g>
      <rect class="blink" x="250" y="381" width="7" height="13" fill="{FG}" opacity=".8"/>
    </g>"""

    body = f"""
  <g clip-path="url(#frame)">
  <rect width="{W}" height="{H}" fill="url(#sky)"/>
  <g clip-path="url(#scene)">
    {"".join(stars)}
    <g class="shoot"><line x1="880" y1="70" x2="960" y2="33" stroke="url(#tail)" stroke-width="1.4" transform="rotate(180 920 51.5)"/></g>
    {planets}
    {saturn}
    {"".join(rings)}
    {ripples}
    {figure}
    {front}
    {widget}
  </g>
  {top}
  {bottom}
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="{LINE}"/>"""
    return svg(W, H, "nabrahma. A lone figure in still water, looking up at the planets.", body, css, defs)


# ---------------------------------------------------------------- smooth cards
# Every card below moves by continuous CSS transforms and opacity, which the
# browser interpolates at the display's own frame rate. Nothing swaps frames.

SINE = "cubic-bezier(.37,0,.63,1)"  # close to half a sine wave


def osc_delay(psi, T):
    """
    Delay that makes an alternate animation from -M to +M, period T, sine
    eased, read M*cos(2*pi*t/T + psi). Always negative, so it starts in phase.
    """
    f = ((math.pi - psi) / (2 * math.pi)) % 1
    return f * T - T


def grid_rows(g, b, x0, y0, cw, lh, row0=0):
    """A static glyph grid as text rows, one text per tone per row."""
    out = []
    tn = tones(b)
    for r in range(g.shape[0]):
        y = y0 + (row0 + r + 1) * lh - lh * .24
        for lv in range(4):
            s = "".join(c if (tn[r, i] == lv and c != " ") else " " for i, c in enumerate(g[r]))
            out.append(run(s, x0, y, cw, TONES[lv]))
    return "".join(out)


def gray(name):
    # a no-op filter draws text on its own transparent layer, which keeps
    # browsers from colouring glyph edges with subpixel antialiasing
    return f'<filter id="{name}"><feOffset dx="0" dy="0"/></filter>'


def grid_metrics(w, h, cols):
    x0, y0, cwid, chgt = 14, 34, w - 28, h - 64
    cw = cwid / cols
    lh = cw * ASPECT
    rows = int(chgt / lh)
    y0 += (chgt - rows * lh) / 2
    return x0, y0, cw, lh, rows, round(cw / .6, 2)


def card_torus():
    """
    A torus of glyphs tumbling in 3D. A point turning about a fixed axis
    traces a circle, and a circle seen from any angle is an ellipse: its
    screen x, screen y and shading are each a constant plus one sine wave.
    So every glyph is three nested sine animations, solved here per point.
    """
    W, H = 590, 300
    T = 9.0
    cx, cy = W / 2, 34 + (H - 64) / 2
    k, R, r = 36, 2.0, .95
    al = .42  # camera elevation
    L = np.array([-.5, .62, .6])
    L /= np.linalg.norm(L)
    ca, sa = math.cos(al), math.sin(al)

    def view(p, n, th):
        c, s = math.cos(th), math.sin(th)
        # spin about the screen's vertical axis, then tilt toward the camera
        x, y, z = p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c
        nx, ny, nz = n[0] * c + n[2] * s, n[1], -n[0] * s + n[2] * c
        y, z = y * ca - z * sa, y * sa + z * ca
        ny, nz = ny * ca - nz * sa, ny * sa + nz * ca
        light = nx * L[0] + ny * L[1] + nz * L[2]
        return cx + k * x, cy - k * y, .62 * light + .58 * nz

    def wave(f0, f90, f180):
        C = (f0 + f180) / 2
        P, Q = (f0 - f180) / 2, f90 - C
        return C, math.hypot(P, Q), math.atan2(-Q, P)

    nu, nv = 38, 15
    out = []
    for j in range(nv):
        v = 2 * math.pi * j / nv
        cv, sv = math.cos(v), math.sin(v)
        ch = "@%#*+=:."[min(7, int((1 - cv) / 2 * 8))]
        for i in range(nu):
            u = 2 * math.pi * (i + .5 * (j % 2)) / nu
            # the ring stands on its edge: its own axis is the x axis
            rho = R + r * cv
            p = (r * sv, rho * math.cos(u), rho * math.sin(u))
            n = (sv, cv * math.cos(u), cv * math.sin(u))
            a, b, c = view(p, n, 0), view(p, n, math.pi / 2), view(p, n, math.pi)
            X0, MX, PX = wave(a[0], b[0], c[0])
            Y0, MY, PY = wave(a[1], b[1], c[1])
            B0, MB, PB = wave(a[2], b[2], c[2])
            o0, o1 = .34 + .62 * B0, .62 * MB
            out.append(
                f'<g transform="translate({f1(X0)} {f1(Y0)})">'
                f'<g class="tx" style="--m:{MX:.1f};animation-delay:{osc_delay(PX, T):.3f}s">'
                f'<g class="ty" style="--m:{MY:.1f};animation-delay:{osc_delay(PY, T):.3f}s">'
                f'<text class="to" style="--a:{o0:.3f};--b:{o1:.3f};animation-delay:{osc_delay(PB, T):.3f}s">{ch}</text>'
                f'</g></g></g>')
    half = T / 2
    css = f"""
    .tx {{ animation: tx {half}s {SINE} infinite alternate }}
    @keyframes tx {{ from {{ transform: translateX(calc(var(--m) * -1px)) }} to {{ transform: translateX(calc(var(--m) * 1px)) }} }}
    .ty {{ animation: ty {half}s {SINE} infinite alternate }}
    @keyframes ty {{ from {{ transform: translateY(calc(var(--m) * -1px)) }} to {{ transform: translateY(calc(var(--m) * 1px)) }} }}
    .to {{ font: 700 11px {MONO}; fill: {FG}; text-anchor: middle; dominant-baseline: central;
           animation: to {half}s {SINE} infinite alternate }}
    @keyframes to {{ from {{ opacity: calc(var(--a) - var(--b)) }} to {{ opacity: calc(var(--a) + var(--b)) }} }}
    """
    body = f'<g filter="url(#gt)">{"".join(out)}</g>'
    return window(W, H, "~/ps2cc : render.c", "characters from another era.", "3D", "PS2CC", body, css, gray("gt"))


def card_ranges():
    """Mountain ranges in parallax, fog between them, a moon over all of it."""
    W, H = 590, 300
    cols = 120
    x0, y0, cw, lh, rows, fs = grid_metrics(W, H, cols)
    X = np.arange(2 * cols)
    rnd = np.random.default_rng(21)

    def ridge(seed, base, amp):
        rr = np.random.default_rng(seed)
        h = np.zeros(2 * cols)
        for kk, a in ((1, 1.0), (2, .5), (3, .3), (5, .16), (9, .08)):
            h += a * np.abs(np.sin(math.pi * kk * X / cols + rr.uniform(0, math.pi)))
        h = (h - h.min()) / (h.max() - h.min())
        return base - amp * h

    css = f".gl {{ font: 400 {fs}px {MONO} }} "
    parts = []
    # sky: stars, some twinkling, and the moon
    stars = []
    for _ in range(60):
        sx, sy = rnd.uniform(x0, W - 14), rnd.uniform(y0, y0 + rows * lh * .45)
        tw = rnd.random() < .45
        stars.append(f'<text{" class=" + chr(34) + "tw" + chr(34) if tw else ""} x="{f1(sx)}" y="{f1(sy)}" fill="{TONES[2] if tw else TONES[1]}" '
                     f'style="animation-delay:-{rnd.uniform(0, 3):.2f}s">{"+" if rnd.random() < .2 else "."}</text>')
    mx, my, mr = int(cols * .8), rows * .17, 2.6
    gm = np.full((rows, cols), " ")
    bm = np.zeros((rows, cols))
    for yy in range(rows):
        for xx in range(cols):
            d = math.hypot((xx - mx) / ASPECT, yy - my)
            if d < mr:
                gm[yy, xx] = "@" if d < mr - .9 else "%"
                bm[yy, xx] = 1
            elif d < mr + 1.3:
                gm[yy, xx] = "."
                bm[yy, xx] = .3
    parts.append(f'<g class="gl">{"".join(stars)}{grid_rows(gm, bm, x0, y0, cw, lh)}</g>')
    layers = (  # seed, base row, amplitude, seconds per period, fill, fill tone, ridge tone
        (3, rows * .64, rows * .4, 70, ".", .2, .78),
        (8, rows * .82, rows * .34, 34, ":", .3, .92),
        (5, rows * 1.02, rows * .3, 16, "%", .06, .6),
    )
    span = cols * cw
    for li, (seed, base, amp, dur, fill, ftone, rtone) in enumerate(layers):
        rg = ridge(seed, base, amp)
        top = max(0, int(rg.min()))
        g = np.full((rows - top, 2 * cols), " ")
        b = np.zeros((rows - top, 2 * cols))
        for xx in range(2 * cols):
            ry = rg[xx]
            yr = int(round(ry))
            dl = rg[(xx + 1) % (2 * cols)] - rg[xx - 1]
            for yy in range(max(top, yr), rows):
                d = yy - ry
                if yy == yr:
                    c = "/" if dl < -.45 else ("\\" if dl > .45 else ("^" if li == 0 and d < 0 else "_"))
                    lv = rtone
                elif li == 0 and d < 2.2:
                    c, lv = ":", .62  # snow on the far range
                else:
                    if rnd.random() > (.55 if li < 2 else .8):
                        continue
                    c, lv = fill, ftone * max(.4, 1 - d / 14) if li < 2 else ftone
                g[yy - top, xx] = c
                b[yy - top, xx] = lv
        # a solid shape under the glyphs, so a near range hides the far one
        pts = " ".join(f"{f1(x0 + xx * cw)} {f1(y0 + (rg[xx] + .35) * lh)}" for xx in range(2 * cols))
        shape = f'<path d="M{f1(x0)} {f1(y0 + rows * lh + 4)} L{pts} L{f1(x0 + (2 * cols - 1) * cw)} {f1(y0 + rows * lh + 4)} Z" fill="{PANEL}"/>'
        css += f".p{li} {{ animation: p{li} {dur}s linear infinite }} @keyframes p{li} {{ to {{ transform: translateX(-{f1(span)}px) }} }} "
        parts.append(f'<g class="p{li} gl">{shape}{grid_rows(g, b, x0, y0, cw, lh, row0=top)}</g>')
        if li < 2:  # a band of fog in front of this range
            fy = y0 + (base - amp * .15) * lh
            fog = "".join("~" if rnd.random() < .5 else " " for _ in range(2 * cols)).replace("~ ~", "~~~")
            css += f".f{li} {{ animation: f{li} {dur * .6:.0f}s linear infinite }} @keyframes f{li} {{ to {{ transform: translateX(-{f1(span)}px) }} }} "
            parts.append(f'<g class="f{li} gl" opacity=".55">{run(fog, x0, fy, cw, TONES[1])}</g>')
    css += f"""
    .tw {{ animation: tw 3s {SINE} infinite alternate }} @keyframes tw {{ from {{ opacity: .15 }} to {{ opacity: 1 }} }}
    """
    body = f'<g filter="url(#gr)">{"".join(parts)}</g>'
    return window(W, H, "~/realdust : night", "time, settled.", "VIEW", "RealDust", body, css, gray("gr"))


def card_contours():
    """Two contour maps drifting against each other."""
    W, H = 400, 300
    cols = 80
    x0, y0, cw, lh, rows, fs = grid_metrics(W, H, cols)
    span = cols * cw

    def field(seed, xs, ys):
        # products of waves close into islands, the way a real map does
        rr = np.random.default_rng(seed)
        p = rr.uniform(0, 6, 6)
        return (np.sin(2 * math.pi * xs + p[0]) * np.cos(ys * 1.05 + p[1])
                + .55 * np.sin(2 * math.pi * 2 * xs + p[2]) * np.cos(ys * .7 + p[3])
                + .3 * np.cos(2 * math.pi * 3 * xs + ys * .5 + p[4]))

    def contour(seed, scale, major_tone, minor_tone):
        xs = np.arange(2 * cols)[None, :] / cols
        ys = np.arange(rows)[:, None] * ASPECT / cols * 2 * math.pi
        v = field(seed, xs, ys) * scale
        gy, gx = np.gradient(v)
        mag = np.hypot(gx, gy) + 1e-6
        on = np.abs(v - np.round(v)) / mag < .48
        major = np.round(v).astype(int) % 3 == 0
        ang = (np.degrees(np.arctan2(-gy * ASPECT, gx)) + 180) % 180
        glyph = np.where(ang < 22.5, "|", np.where(ang < 67.5, "\\", np.where(ang < 112.5, "-", np.where(ang < 157.5, "/", "|"))))
        g = np.where(on, glyph, " ")
        b = np.where(on, np.where(major, major_tone, minor_tone), 0.0)
        return g, b

    ga, ba = contour(4, 3.2, .95, .5)
    gb, bb = contour(9, 2.2, .3, .3)
    css = f""".gl {{ font: 400 {fs}px {MONO} }}
    .ca {{ animation: ca 40s linear infinite }} @keyframes ca {{ to {{ transform: translateX(-{f1(span)}px) }} }}
    .cb {{ animation: cb 64s linear infinite }} @keyframes cb {{ from {{ transform: translateX(-{f1(span)}px) }} to {{ transform: translateX(0) }} }}
    """
    body = (f'<g filter="url(#gc)" class="gl"><g class="cb">{grid_rows(gb, bb, x0, y0, cw, lh)}</g>'
            f'<g class="ca">{grid_rows(ga, ba, x0, y0, cw, lh)}</g></g>')
    return window(W, H, "~/realworn : erode", "wear, painted on.", "PAINT", "RealWorn", body, css, gray("gc"))


def card_grass():
    """Columns of glyph grass, each one leaning as a gust runs through."""
    W, H = 590, 300
    cols = 118
    x0, y0, cw, lh, rows, fs = grid_metrics(W, H, cols)
    rnd = np.random.default_rng(9)
    horizon = int(rows * .46)
    sky = []
    for _ in range(46):
        sx, sy = rnd.uniform(x0, W - 14), rnd.uniform(y0, y0 + horizon * lh * .9)
        tw = rnd.random() < .4
        sky.append(f'<text{" class=" + chr(34) + "tw" + chr(34) if tw else ""} x="{f1(sx)}" y="{f1(sy)}" fill="{TONES[2] if tw else TONES[1]}" '
                   f'style="animation-delay:-{rnd.uniform(0, 3):.2f}s">.</text>')
    mx, my, mr = int(cols * .8), horizon * .42, 3.2
    gm = np.full((horizon, cols), " ")
    bm = np.zeros((horizon, cols))
    for yy in range(horizon):
        for xx in range(cols):
            d = math.hypot((xx - mx) / ASPECT, yy - my)
            if d < mr:
                nz = math.sqrt(max(0, mr * mr - d * d)) / mr
                l = min(1, .35 + .65 * (nz * .7 + .3 * (mx - xx) / (mr * ASPECT)))
                gm[yy, xx] = "@" if l > .8 else ("%" if l > .6 else "#")
                bm[yy, xx] = l
            elif d < mr + 1.2:
                gm[yy, xx] = "."
                bm[yy, xx] = .3
    gusts = []
    for j in range(5):
        gy = y0 + (1.5 + j * (horizon - 3) / 5) * lh
        streak = "~--~-  ~-~" if j % 2 else "~-~--~"
        gusts.append(f'<g class="gu" style="animation-delay:-{j * 1.3 + rnd.uniform(0, 1):.2f}s">{run(streak, W, gy, cw, TONES[1])}</g>')
    T = 1.6
    blades = []
    for layer, (amp, tone_tip, tone_mid, tone_base, hscale, off) in enumerate(((5, 1, .5, .25, .55, .5), (11, 3, 2, 0, 1.0, 0))):
        heights = (rows - horizon - 1) * hscale * (.55 + .45 * rnd.random(cols))
        for xx in range(cols):
            x = x0 + (xx + off) * cw
            h = int(round(heights[xx]))
            ts = []
            for q in range(h):
                yy = rows - h + q
                d = q / max(h, 1)
                c = "|" if d < .2 else ("!" if d < .5 and (xx + q) % 3 == 0 else ("|" if d < .55 else (";" if (xx + q) % 4 else ":")))
                lv = tone_tip if d < .2 else (tone_mid if d < .55 else tone_base)
                lv = int(lv) if layer else [0, 1, 1, 0][min(3, int(lv * 3))]
                ts.append(f'<tspan x="{f1(x)}" y="{f1(y0 + (yy + 1) * lh - lh * .24)}" fill="{TONES[lv]}">{c}</tspan>')
            lag = xx / cols * 1.2
            blades.append(f'<text class="bl" style="--a:{amp * rnd.uniform(.7, 1.15):.1f};animation-delay:{lag - 2 * T:.2f}s">{"".join(ts)}</text>')
    ground = run("_" * cols, x0, y0 + (horizon + 1) * lh - lh * .24, cw, TONES[0])
    css = f""".gl {{ font: 400 {fs}px {MONO} }}
    .bl {{ transform-box: fill-box; transform-origin: 50% 100%; animation: sw {T}s {SINE} infinite alternate }}
    @keyframes sw {{ from {{ transform: skewX(calc(var(--a) * .25deg)) }} to {{ transform: skewX(calc(var(--a) * -1deg)) }} }}
    .gu {{ animation: gu 6s linear infinite }} @keyframes gu {{ from {{ transform: translateX(0) }} to {{ transform: translateX(-{W + 80}px) }} }}
    .tw {{ animation: tw 3s {SINE} infinite alternate }} @keyframes tw {{ from {{ opacity: .15 }} to {{ opacity: 1 }} }}
    """
    body = (f'<g filter="url(#gg)" class="gl">{"".join(sky)}{grid_rows(gm, bm, x0, y0, cw, lh)}{"".join(gusts)}'
            f'{ground}{"".join(blades)}</g>')
    return window(W, H, "~/swayfield : wind", "wind you can direct.", "WIND", "Swayfield", body, css, gray("gg"))


def card_ripple():
    """A drop falls into still water; rings of glyphs carry outward."""
    W, H = 400, 300
    T = 5.0
    cx, cy = W / 2, 34 + (H - 64) * .6
    rnd = np.random.default_rng(2)
    fs = 10
    calm = []
    for _ in range(90):
        x, y = rnd.uniform(16, W - 16), rnd.uniform(cy - 70, H - 36)
        calm.append(f'<text x="{f1(x)}" y="{f1(y)}" fill="{TONES[0]}">{"." if rnd.random() < .8 else "-"}</text>')
    rings = []
    for ri, (off, rmax, n) in enumerate(((0, 240, 64), (.38, 228, 60), (.76, 214, 56))):
        for i in range(n):
            th = 2 * math.pi * i / n
            dx, dy = rmax * math.cos(th), rmax * .23 * math.sin(th)
            tx, ty = -math.sin(th), .23 * math.cos(th)
            a = (math.degrees(math.atan2(-ty, tx)) + 180) % 180
            ch = "-" if a < 20 or a > 160 else ("/" if a < 70 else ("|" if a < 110 else "\\"))
            tone = TONES[3] if ri == 0 else TONES[2 if ri == 1 else 1]
            rings.append(f'<text class="rg" x="{f1(cx)}" y="{f1(cy)}" fill="{tone}" '
                         f'style="--dx:{dx:.1f};--dy:{dy:.1f};animation-delay:{off - T:.2f}s">{ch}</text>')
    css = f"""
    .wt text {{ font: 700 {fs}px {MONO}; text-anchor: middle; dominant-baseline: central }}
    .rg {{ animation: rg {T}s cubic-bezier(.2,.55,.35,1) infinite }}
    @keyframes rg {{
      0% {{ transform: translate(0, 0); opacity: 0 }}
      2% {{ opacity: 1 }}
      82% {{ transform: translate(calc(var(--dx) * 1px), calc(var(--dy) * 1px)); opacity: 0 }}
      100% {{ transform: translate(calc(var(--dx) * 1px), calc(var(--dy) * 1px)); opacity: 0 }}
    }}
    .drop {{ animation: drop {T}s cubic-bezier(.55,0,1,.45) infinite }}
    @keyframes drop {{ 0%, 84% {{ transform: translateY(-{f1(cy - 40)}px); opacity: 0 }} 85% {{ opacity: 1 }} 100% {{ transform: translateY(0); opacity: 1 }} }}
    .spl {{ animation: spl {T}s linear infinite }}
    @keyframes spl {{ 0% {{ opacity: 1; transform: translateY(0) }} 8% {{ opacity: 0; transform: translateY(-6px) }} 100% {{ opacity: 0 }} }}
    """
    body = f"""<g filter="url(#gw)" class="wt">
    {"".join(calm)}
    {"".join(rings)}
    <g class="drop"><text x="{f1(cx)}" y="{f1(cy - 10)}" fill="{FG}">o</text><text x="{f1(cx)}" y="{f1(cy - 22)}" fill="{TONES[1]}">:</text></g>
    <g class="spl"><text x="{f1(cx - 9)}" y="{f1(cy - 9)}" fill="{FG}">\\</text><text x="{f1(cx)}" y="{f1(cy - 13)}" fill="{FG}">|</text><text x="{f1(cx + 9)}" y="{f1(cy - 9)}" fill="{FG}">/</text></g>
    </g>"""
    return window(W, H, "~/realindex : drop", "drop it. it's there.", "SYNC", "RealIndex", body, css, gray("gw"))


def market():
    W, H = 400, 300
    rnd = random.Random(3)
    P = 48
    vals = []
    for i in range(P):
        u = i / P
        v = (.48 + .22 * math.sin(2 * math.pi * u) + .14 * math.sin(2 * math.pi * 3 * u + 1)
             + .08 * math.sin(2 * math.pi * 7 * u + 2) + rnd.uniform(-.05, .05))
        vals.append(min(.98, max(.06, v)))
    cw, dh, nd = 7.2, 7, 22
    x0, ybase = 18, 236
    cells, peaks = [], []
    for rep in range(3):
        for i, v in enumerate(vals):
            x = x0 + (rep * P + i) * cw
            lit = int(round(v * nd))
            for j in range(lit):
                op = .3 + .6 * (j / nd)
                cells.append(f'<rect x="{f1(x)}" y="{f1(ybase - j * dh)}" width="4.4" height="4.4" fill="{FG}" opacity="{op:.2f}"/>')
            peaks.append(f'<rect x="{f1(x)}" y="{f1(ybase - lit * dh)}" width="4.4" height="4.4" fill="{FG}"/>')
    span = P * cw
    dur = P * .25
    css = f"""
    .scroll {{ animation: scroll {dur * 1.6:.1f}s linear infinite }}
    @keyframes scroll {{ to {{ transform: translateX(-{f1(span)}px) }} }}
    .lbl {{ font: 400 10px {MONO} }}
    .blink {{ animation: blink 1s steps(1) infinite }} @keyframes blink {{ 50% {{ opacity: 0 }} }}
    """
    defs = f"""<pattern id="dots" width="{cw}" height="{dh}" patternUnits="userSpaceOnUse" x="{x0}" y="{ybase}">
      <rect width="4.4" height="4.4" fill="{FG}" opacity=".06"/></pattern>
      <clipPath id="plot"><rect x="16" y="{ybase - nd * dh}" width="{W - 32}" height="{nd * dh + 6}"/></clipPath>"""
    body = f"""
    <rect x="10" y="38" width="{W - 20}" height="{H - 76}" rx="4" fill="none" stroke="{LINE}"/>
    <rect x="20" y="31" width="64" height="14" fill="{PANEL}"/>
    <text class="lbl" x="25" y="42" fill="{MID}">¹ market</text>
    <rect x="{W - 98}" y="31" width="80" height="14" fill="{PANEL}"/>
    <text class="lbl" x="{W - 22}" y="42" text-anchor="end" fill="{DIM}">1m · live<tspan class="blink" fill="{FG}"> ●</tspan></text>
    <rect x="16" y="{ybase - nd * dh}" width="{W - 32}" height="{nd * dh + 6}" fill="url(#dots)"/>
    <g clip-path="url(#plot)"><g class="scroll">{"".join(cells)}{"".join(peaks)}</g></g>
    <text class="lbl" x="22" y="{ybase + 24}" fill="{DIM}">scan ▏ gates ▏ fill ▏ stop ▏ state</text>
    <text class="lbl" x="{W - 22}" y="{ybase + 24}" text-anchor="end" fill="{FG}">ok</text>"""
    return window(W, H, "~/shortcircuit : btop", "proves it, or it doesn't trade.", "LIVE", "ShortCircuit", body, css, defs)


def ascii_planet(cols=38, rows=15):
    g = np.full((rows, cols), " ")
    cx, cy, r = cols / 2, rows / 2, 5.6
    for y in range(rows):
        for x in range(cols):
            dx, dy = (x - cx) / ASPECT, y - cy
            d = math.hypot(dx, dy)
            u = dx * .96 + dy * .28
            v = dy * .96 - dx * .28
            ring = abs(u * u / 9.5 ** 2 + v * v / 2.2 ** 2 - 1) < .2
            if d < r:
                nz = math.sqrt(max(0, r * r - d * d)) / r
                l = max(0, (-dx * .5 - dy * .6 + nz * .8) / 1.2)
                c = RAMP[min(9, 2 + int(l * 7.9))]
                band = int((dy + 6) * 1.3) % 3 == 0
                g[y, x] = "=" if band and c not in "@%" else c
                if ring and v > 0:
                    g[y, x] = "~"
            elif ring:
                g[y, x] = "~" if v > 0 else "-"
    return ["".join(row) for row in g]


def neofetch():
    W, H = 1000, 236
    art = ascii_planet()
    info = [
        ("os", "game dev tools, technical art"),
        ("editor", "blender 5.2, unity 6"),
        ("render", "cycles, eevee, three.js, urp"),
        ("shell", "python, go, typescript"),
        ("langs", "c#, c++, gdscript"),
        ("infra", "postgres, docker, kubernetes"),
        ("uptime", "since the first broken build"),
    ]
    rows = [run(line, 40, 54 + i * 11.5, 7.2, FG if i % 2 else MID) for i, line in enumerate(art)]
    lines = [f'<text x="330" y="44" fill="{FG}" font-weight="700">nabrahma<tspan fill="{MID}" font-weight="400">@void</tspan></text>',
             f'<text x="330" y="61" fill="{DIM}">{"-" * 14}</text>']
    y = 80
    for a, b in info:
        lines.append(f'<text x="330" y="{y}"><tspan fill="{FG}" font-weight="700">{a}</tspan><tspan fill="{DIM}">: </tspan><tspan fill="{MID}">{esc(b)}</tspan></text>')
        y += 17
    shades = ["#0b0c12", "#1d2030", "#33374d", "#4a4f6a", "#6a7090", "#8b90aa", "#b3b7cc", FG]
    blocks = "".join(f'<rect x="{330 + i * 26}" y="{y - 2}" width="22" height="12" fill="{c}" stroke="{LINE}"/>' for i, c in enumerate(shades))
    side = [f'<text x="760" y="44" fill="{DIM}">~ $ <tspan fill="{FG}">neofetch</tspan></text>']
    for i, (k, v) in enumerate((("cpu", "▮▮▮▮▮▮▯▯▯▯"), ("mem", "▮▮▮▮▯▯▯▯▯▯"), ("gpu", "▮▮▮▮▮▮▮▮▯▯"), ("disk", "▮▮▯▯▯▯▯▯▯▯"))):
        side.append(f'<text x="760" y="{80 + i * 18}"><tspan fill="{FG}" font-weight="700">{k:<5}</tspan><tspan fill="{DIM}"> {v}</tspan></text>')
    side.append(f'<text x="760" y="{80 + 4 * 18 + 10}" fill="{DIM}">~ $ <tspan class="cur" fill="{FG}">█</tspan></text>')
    css = f"""
    .nf {{ font: 400 12px {MONO} }}
    .cur {{ animation: blink 1s steps(1) infinite }} @keyframes blink {{ 50% {{ opacity: 0 }} }}
    .fl {{ animation: fl 6s ease-in-out infinite }} @keyframes fl {{ 50% {{ transform: translateY(-3px) }} }}
    """
    body = f"""
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{PANEL}" stroke="{LINE}"/>
  <g class="nf">
    <g class="fl">{"".join(rows)}</g>
    {"".join(lines)}
    {blocks}
    {"".join(side)}
  </g>"""
    return svg(W, H, "neofetch: game dev tools and technical art. Blender, Unity, Three.js, Python, Go, TypeScript, C#, C++, Postgres, Docker, Kubernetes.", body, css)


# ---------------------------------------------------------------- buttons and headings

def button(label):
    w = round(len(label) * 7.4 + 54)
    h = 34
    return svg(w, h, label, f"""
  <rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="6" fill="{PANEL}" stroke="#3a3e55" stroke-width="1.5"/>
  <text class="m" x="16" y="21.5" font-size="12" fill="{DIM}">[</text>
  <text class="m" x="{w / 2}" y="21.5" text-anchor="middle" font-size="12" fill="{FG}">{esc(label)}</text>
  <text class="m" x="{w - 16}" y="21.5" text-anchor="end" font-size="12" fill="{DIM}">]</text>""")


def heading(num, title):
    W, H = 1000, 40
    tx = 18 + len(num) * 7.4 + 14
    tw = len(title) * 8.4
    css = f"""
    .n {{ fill: {DIM} }} .t {{ fill: {FG} }} .r {{ stroke: {LINE} }}
    @media (prefers-color-scheme: light) {{ .n {{ fill: #8c90a6 }} .t {{ fill: #1b1d27 }} .r {{ stroke: #d6d8e2 }} }}
    .dot {{ animation: run 9s linear infinite }}
    @keyframes run {{ from {{ transform: translateX(0) }} to {{ transform: translateX({f1(W - tx - tw - 40)}px) }} }}
    """
    return svg(W, H, title, f"""
  <g class="m">
    <text class="n" x="0" y="25" font-size="13">{esc(num)}</text>
    <text class="t" x="{f1(tx)}" y="25" font-size="14" font-weight="700">{esc(title)}</text>
    <line class="r" x1="{f1(tx + tw + 16)}" x2="{W}" y1="20.5" y2="20.5"/>
    <g class="dot"><circle class="t" cx="{f1(tx + tw + 20)}" cy="20.5" r="2"/></g>
  </g>""", css)


# ---------------------------------------------------------------- main

def main():
    files = {
        "hero.svg": hero(),
        "card-ps2cc.svg": card_torus(),
        "card-shortcircuit.svg": market(),
        "card-realworn.svg": card_contours(),
        "card-realdust.svg": card_ranges(),
        "card-swayfield.svg": card_grass(),
        "card-realindex.svg": card_ripple(),
        "card-stack.svg": neofetch(),
        "btn-portfolio.svg": button("portfolio"),
        "btn-linkedin.svg": button("linkedin"),
        "btn-itch.svg": button("itch.io"),
        "btn-email.svg": button("email"),
        "h-tools.svg": heading("01", "things i make"),
        "h-blender.svg": heading("02", "blender extensions"),
        "h-oss.svg": heading("03", "open source"),
    }
    OUT.mkdir(exist_ok=True)
    for name, s in files.items():
        (OUT / name).write_text(s, encoding="utf-8")
        print(f"{name:26s} {len(s.encode()) / 1024:7.1f} KB")


if __name__ == "__main__":
    main()
