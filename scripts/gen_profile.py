#!/usr/bin/env python3
"""
Generate every animated card the profile README shows, into assets/.

    python scripts/gen_profile.py

The look is a terminal rice: deep navy, white line art, monospace bars, and
animated ASCII scenes. Every frame of every ASCII scene is computed here with
numpy and written out as SVG text; nothing is rendered or traced.

Rules this file keeps, because GitHub serves these through <img>:
  * no scripts, no external fonts, no external images. Everything is inline.
  * CSS animations and SMIL only.
  * frames are switched with negative animation delays, so a frame is never
    painted before its turn and every loop starts at phase zero.
  * prefers-reduced-motion turns motion off and leaves the first frame.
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
      * { animation: none !important }
      .fr { opacity: 0 } .fr0 { opacity: 1 }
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


def ascii_block(frames, x0, y0, cw, lh, fs, period, name):
    """
    frames: list of (glyphs, brightness) grids. Each frame is a group, shown
    for its slot on a shared clock. Every glyph is drawn in one of four tones.
    """
    n = len(frames)
    dt = period / n
    css = (f".{name} {{ opacity: 0; animation: {name} {period}s steps(1, end) infinite }} "
           f"@keyframes {name} {{ 0% {{ opacity: 1 }} {100 / n:.4f}% {{ opacity: 0 }} 100% {{ opacity: 0 }} }} "
           f".{name}t {{ font: 400 {fs}px {MONO} }}")
    out = []
    for k, (g, b) in enumerate(frames):
        tn = tones(b)
        rows = []
        for r in range(g.shape[0]):
            y = y0 + (r + 1) * lh - lh * .24
            for lv in range(4):
                s = "".join(c if (tn[r, i] == lv and c != " ") else " " for i, c in enumerate(g[r]))
                rows.append(run(s, x0, y, cw, TONES[lv]))
        delay = (k - n) * dt
        cls = f"{name} fr" + (" fr0" if k == 0 else "")
        out.append(f'<g class="{cls}" style="animation-delay:{delay:.3f}s">{"".join(rows)}</g>')
    # a no-op filter draws the text on its own transparent layer, which keeps
    # browsers from colouring the glyph edges with subpixel antialiasing
    return (f'<filter id="{name}g"><feOffset dx="0" dy="0"/></filter>'
            f'<g class="{name}t" filter="url(#{name}g)">{"".join(out)}</g>'), css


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


# ---------------------------------------------------------------- ascii scenes
# Each scene returns a list of (glyphs, brightness) frames.

def scene_donut(cols, rows, n):
    """A spinning torus, z-buffered and lit."""
    lum = ".,-~:;=!*#$@"
    remap = {".": ".", ",": ".", "-": ":", "~": ":", ":": "-", ";": "=", "=": "=",
             "!": "+", "*": "*", "#": "#", "$": "%", "@": "@"}
    th = np.arange(0, 2 * math.pi, .03)
    ph = np.arange(0, 2 * math.pi, .01)
    T, P = np.meshgrid(th, ph)
    ct, st, cp, sp = np.cos(T), np.sin(T), np.cos(P), np.sin(P)
    R1, R2, K2 = 1, 2, 5
    K1 = rows * 1.02
    frames = []
    for k in range(n):
        A = 1 + 2 * math.pi * k / n
        B = 4 * math.pi * k / n
        cA, sA, cB, sB = math.cos(A), math.sin(A), math.cos(B), math.sin(B)
        cx = R2 + R1 * ct
        cy = R1 * st
        x = cx * (cB * cp + sA * sB * sp) - cy * cA * sB
        y = cx * (sB * cp - sA * cB * sp) + cy * cA * cB
        z = K2 + cA * cx * sp + cy * sA
        ooz = 1 / z
        xp = (cols / 2 + K1 * ASPECT * ooz * x).astype(int)
        yp = (rows / 2 - K1 * ooz * y).astype(int)
        L = cp * ct * sB - cA * ct * sp - sA * st + cB * (cA * st - ct * sA * sp)
        ok = (L > 0) & (xp >= 0) & (xp < cols) & (yp >= 0) & (yp < rows)
        xs, ys, zs, ls = xp[ok], yp[ok], ooz[ok], L[ok]
        order = np.argsort(zs)  # nearest last, so it wins the cell
        g = np.full((rows, cols), " ")
        b = np.zeros((rows, cols))
        g[ys[order], xs[order]] = [remap[lum[min(11, int(l * 8))]] for l in ls[order]]
        b[ys[order], xs[order]] = .12 + .88 * np.clip(ls[order] / 1.35, 0, 1)
        frames.append((g, b))
    return frames


def scene_terrain(cols, rows, n):
    """A raymarched night flight over ridges, lit by a low moon, in fog."""
    PZ = 4 * math.pi  # the terrain repeats along z, so the flight loops

    def height(x, z):
        a = np.sin(x * .55 + 1.0) * np.cos(z * .5)
        b = np.sin(x * 1.25 + z * 1.0 + .7)
        c = np.sin(x * 2.6 - z * 1.5 + 2.1)
        d = np.sin(x * 5.3 + z * 3.0)
        ridge = 1 - np.abs(.65 * a + .35 * b)
        return 1.35 * ridge ** 2 + .28 * c + .07 * d - .55

    u = (np.arange(cols)[None, :] + .5) / cols * 2 - 1
    v = 1 - (np.arange(rows)[:, None] + .5) / rows * 2
    aspect = cols / (rows * ASPECT)
    dx = u * aspect * .62 * np.ones_like(v)
    dy = v * .62 - .26 + 0 * u
    dz = np.ones_like(dx)
    ln = np.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = dx / ln, dy / ln, dz / ln
    light = np.array([-.5, .62, -.6])
    light /= np.linalg.norm(light)
    rnd = np.random.default_rng(12)
    star = rnd.random((rows, cols)) < .05
    sph = rnd.random((rows, cols)) * 2 * math.pi
    mx, my, mr = cols * .78, rows * .17, 2.4
    frames = []
    for k in range(n):
        cz = PZ * k / n
        ox, oy = 0.0, 1.25
        tt = np.full(dx.shape, .2)
        hit = np.zeros(dx.shape, bool)
        th = np.full(dx.shape, np.inf)
        for _ in range(110):
            px, py, pz = ox + dx * tt, oy + dy * tt, cz + dz * tt
            under = (py < height(px, pz)) & ~hit
            th = np.where(under, tt, th)
            hit |= under
            tt = tt + np.where(hit, 0, .03 + tt * .028)
        # refine and shade
        th0 = np.where(hit, th, 1.0)
        px, pz = ox + dx * th0, cz + dz * th0
        e = .02
        hx = (height(px + e, pz) - height(px - e, pz)) / (2 * e)
        hz = (height(px, pz + e) - height(px, pz - e)) / (2 * e)
        nx, ny, nz = -hx, np.ones_like(hx), -hz
        nl = np.sqrt(nx * nx + ny * ny + nz * nz)
        diff = np.clip((nx * light[0] + ny * light[1] + nz * light[2]) / nl, 0, 1)
        fog = np.exp(-th0 * .12)
        lum = np.where(hit, (.1 + .9 * diff ** 1.2) * fog, 0)
        g = to_glyphs(np.clip(lum * 1.25, 0, 1))
        b = np.where(hit, np.clip(lum * 1.3, 0, 1), 0)
        # the sky: stars and the moon
        sky = ~hit
        tw = .5 + .5 * np.sin(sph + 4 * math.pi * k / n)
        on = sky & star
        g = np.where(on, np.where(tw > .85, "+", "."), g)
        b = np.where(on, .2 + .6 * tw, b)
        X = np.arange(cols)[None, :]
        Y = np.arange(rows)[:, None]
        dm = np.hypot((X - mx) / ASPECT, Y - my)
        moon = sky & (dm < mr)
        g = np.where(moon, np.where(dm < mr - .9, "@", "%"), g)
        b = np.where(moon, 1, b)
        halo = sky & (dm >= mr) & (dm < mr + 1.3)
        g = np.where(halo, ".", g)
        b = np.where(halo, .35, b)
        frames.append((g, b))
    return frames


def scene_grass(cols, rows, n):
    rnd = np.random.default_rng(9)
    horizon = int(rows * .44)
    heights = (rows - horizon - 1) * (.5 + .5 * rnd.random(cols))
    base_lean = rnd.normal(0, .25, cols)
    stars = rnd.random((horizon, cols)) < .03
    sph = rnd.random((horizon, cols)) * 2 * math.pi
    mx, my, mr = int(cols * .8), horizon * .42, 3.4
    frames = []
    for k in range(n):
        t = 2 * math.pi * k / n
        g = np.full((rows, cols), " ")
        b = np.zeros((rows, cols))
        tw = .5 + .5 * np.sin(sph + 2 * t)
        g[:horizon][stars] = "."
        b[:horizon][stars] = (.25 + .6 * tw)[stars]
        for y in range(horizon):
            for x in range(cols):
                d = math.hypot((x - mx) / ASPECT, y - my)
                if d < mr:
                    nz = math.sqrt(max(0, mr * mr - d * d)) / mr
                    l = min(1, .35 + .65 * (nz * .7 + .3 * (mx - x) / (mr * ASPECT)))
                    g[y, x] = "@" if l > .8 else ("%" if l > .6 else "#")
                    b[y, x] = l
                elif d < mr + 1.2:
                    g[y, x] = "."
                    b[y, x] = .3
        for j in range(6):  # gusts crossing the sky
            sy = 1 + j * (horizon - 2) // 6
            sx = int((cols + 30 - ((k / n) * (cols + 30) * 2 + j * 41)) % (cols + 30)) - 15
            for q in range(9):
                if 0 <= sx + q < cols and g[sy, sx + q] == " ":
                    g[sy, sx + q] = "~" if q % 3 == 0 else "-"
                    b[sy, sx + q] = .35
        g[horizon] = "_"
        b[horizon] = .18
        for x in range(cols):
            gust = math.sin(x * .085 + t) + .6 * math.sin(x * .21 + 2 * t)
            lean = base_lean[x] + .6 * gust
            h = heights[x] * (1 - .14 * max(0, gust))
            top = rows - 1 - h
            for y in range(int(math.ceil(top)), rows):
                depth = (y - top) / max(h, 1)
                if depth < .16:
                    c = "/" if lean > .35 else ("\\" if lean < -.35 else "|")
                    lv = .95
                elif depth < .5:
                    c = "/" if lean > .75 else ("\\" if lean < -.75 else ("|" if (x + y) % 3 else "!"))
                    lv = .62
                else:
                    c = ";" if (x * 7 + y) % 4 else ":"
                    lv = .3
                g[y, x] = c
                b[y, x] = lv
        frames.append((g, b))
    return frames


def scene_contours(cols, rows, n):
    """A height field that drifts, drawn as a topographic map."""
    sx = 3.4 / cols
    xs = np.arange(cols)[None, :] * sx
    ys = np.arange(rows)[:, None] * sx * ASPECT
    frames = []
    for k in range(n):
        t = 2 * math.pi * k / n
        f = (np.sin(xs * 1.3 + t) + np.sin(ys * 1.9 - t) + .8 * np.sin((xs + ys) * 1.1 + 2 * t)
             + .6 * np.sin(xs * 2.1 - ys * 1.7 + t) + .9 * np.exp(-((xs - 1.7) ** 2 + (ys - .8) ** 2) * 1.4) * math.cos(t))
        v = f * 2.2
        gy, gx = np.gradient(v)  # per cell
        mag = np.hypot(gx, gy) + 1e-6
        dist = np.abs(v - np.round(v)) / mag  # in cells from the nearest contour
        on = dist < .5
        major = (np.round(v).astype(int) % 4 == 0)
        ang = (np.degrees(np.arctan2(-gy * ASPECT, gx)) + 180) % 180  # gradient direction on screen
        glyph = np.where(ang < 22.5, "|", np.where(ang < 67.5, "\\", np.where(ang < 112.5, "-", np.where(ang < 157.5, "/", "|"))))
        g = np.where(on, glyph, " ")
        b = np.where(on, np.where(major, .95, .45), 0.0)
        dots = (~on) & (((np.arange(cols)[None, :] * 3 + np.arange(rows)[:, None] * 7) % 23) == 0)
        g = np.where(dots, ".", g)
        b = np.where(dots, .2, b)
        frames.append((g, b))
    return frames


def scene_ripple(cols, rows, n):
    """A drop falls into still water; rings carry outward in perspective."""
    cx, cy = cols / 2, rows * .58
    dx = (np.arange(cols)[None, :] - cx) / ASPECT
    dy = (np.arange(rows)[:, None] - cy) * 3.2
    r = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(dy, dx)) % 180
    speck = (np.random.default_rng(2).random((rows, cols)) < .035) & (np.arange(rows)[:, None] > 2)
    frames = []
    for k in range(n):
        t = k / n
        age = t * 34
        crest = np.cos((r - age) * .75)
        env = np.exp(-np.abs(r - age * .6) * .05) * (r < age + 1)
        w = crest * env
        on = w > .55
        # the tangent of a ring is perpendicular to the radius
        glyph = np.where((ang < 25) | (ang > 155), "|", np.where(ang < 65, "/", np.where(ang < 115, "-", "\\")))
        g = np.where(on, glyph, " ")
        b = np.where(on, .3 + .7 * np.clip((w - .55) / .45, 0, 1) * np.exp(-r * .01), 0.0)
        calm = (~on) & speck
        g = np.where(calm, ".", g)
        b = np.where(calm, .15, b)
        if t < .22:  # the drop
            yy = int(t / .22 * cy)
            for j, c in enumerate(("o", ":", ".")):
                if 0 <= yy - j < rows:
                    g[yy - j, int(cx)] = c
                    b[yy - j, int(cx)] = 1 - j * .3
        elif t < .3:
            for ddx, c in ((-2, "\\"), (0, "|"), (2, "/")):
                g[int(cy) - 1, int(cx) + ddx] = c
                b[int(cy) - 1, int(cx) + ddx] = .9
        frames.append((g, b))
    return frames


# ---------------------------------------------------------------- cards

def ascii_card(w, h, scene, cols, n, period, title, mode, name, tag):
    top, bot = 34, h - 30
    cw = (w - 28) / cols
    lh = cw * ASPECT
    rows = int((bot - top) / lh)
    top += ((bot - top) - rows * lh) / 2
    frames = scene(cols, rows, n)
    fs = round(cw / .6, 2)
    body, css = ascii_block(frames, 14, top, cw, lh, fs, period, "a")
    return window(w, h, title, tag, mode, name, body, css)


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
    .scroll {{ animation: scroll {dur}s steps({P}) infinite }}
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
        "card-ps2cc.svg": ascii_card(590, 300, scene_donut, 118, 40, 4,
                                      "~/ps2cc : render.c", "3D", "PS2CC", "characters from another era."),
        "card-shortcircuit.svg": market(),
        "card-realworn.svg": ascii_card(400, 300, scene_contours, 80, 24, 4.8,
                                         "~/realworn : erode", "PAINT", "RealWorn", "wear, painted on."),
        "card-realdust.svg": ascii_card(590, 300, scene_terrain, 124, 24, 4.8,
                                         "~/realdust : night", "VIEW", "RealDust", "time, settled."),
        "card-swayfield.svg": ascii_card(590, 300, scene_grass, 118, 24, 3.6,
                                          "~/swayfield : wind", "WIND", "Swayfield", "wind you can direct."),
        "card-realindex.svg": ascii_card(400, 300, scene_ripple, 80, 30, 4.5,
                                          "~/realindex : drop", "SYNC", "RealIndex", "drop it. it's there."),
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
