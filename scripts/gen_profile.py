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

def hero():
    """
    My kitchen render at 3am, brought to life. Every overlay is drawn in the
    render's own 1920 x 1006 pixel space inside one scaled group, so it sits
    exactly on the thing it animates. Many layers, each kept faint.
    """
    import base64
    import io
    from PIL import Image

    W, BAR_H = 1000, 28
    IW, IH = 1920, 1006
    s = W / IW
    SH = round(IH * s)
    H = SH + 2 * BAR_H
    src = Image.open(ROOT / "art" / "kitchen.jpg").convert("RGB")
    buf = io.BytesIO()
    src.save(buf, "JPEG", quality=80, optimize=True, progressive=True)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    rnd = random.Random(7)
    HUM = 7  # the fridge's clock: the room dips with its flicker

    # the fan in the vent: backlight, four blades turning, slats in front
    vx0, vy0, vx1, vy1 = 966, 173, 1042, 223
    fcx, fcy, fr = 1004, 198, 23
    blade = (f"M{fcx} {fcy} C{fcx + 11} {fcy - 6} {fcx + 17} {fcy - 19} {fcx + 5} {fcy - fr} "
             f"C{fcx - 7} {fcy - fr + 1} {fcx - 9} {fcy - 11} {fcx} {fcy} Z")
    blades = "".join(f'<path d="{blade}" transform="rotate({a} {fcx} {fcy})"/>' for a in (0, 90, 180, 270))
    slats = "".join(f'<rect x="{vx0}" y="{y}" width="{vx1 - vx0}" height="2.2"/>' for y in range(176, 223, 6))
    vent = f"""
    <g clip-path="url(#vent)">
      <rect x="{vx0}" y="{vy0}" width="{vx1 - vx0}" height="{vy1 - vy0}" fill="url(#backlight)"/>
      <g class="fan" fill="#07090c">{blades}<circle cx="{fcx}" cy="{fcy}" r="4.5"/></g>
      <g fill="#0b0e12" opacity=".92">{slats}<rect x="{fcx - 1.2}" y="{vy0}" width="2.4" height="{vy1 - vy0}"/></g>
    </g>"""

    # dust: most of it in the fridge light, a little everywhere else
    motes = []
    for i in range(96):
        if i < 70:
            x, y = rnd.uniform(890, 1260), rnd.uniform(380, 880)
        else:
            x, y = rnd.uniform(300, 1500), rnd.uniform(150, 900)
        r = rnd.choice([.9, 1.1, 1.3, 1.6, 1.9])
        dur = rnd.choice([8, 12, 16, 24])
        dx, dy = rnd.uniform(-34, 34), rnd.uniform(-48, 14)
        motes.append(f'<circle class="mote" cx="{f1(x)}" cy="{f1(y)}" r="{r}" fill="url(#mote)" '
                     f'style="--dx:{dx:.0f}px;--dy:{dy:.0f}px;animation-duration:{dur}s,{dur / 4:.0f}s;'
                     f'animation-delay:-{rnd.uniform(0, dur):.1f}s,-{rnd.uniform(0, 4):.1f}s"/>')
    # cold air rolling out of the fridge and along the floor
    fog = "".join(f'<ellipse class="fog" cx="{1050 + rnd.uniform(-40, 40):.0f}" cy="{862 + k * 7}" rx="{rnd.uniform(170, 230):.0f}" ry="{rnd.uniform(22, 32):.0f}" '
                  f'fill="url(#cold)" style="animation-delay:-{k * 2.3:.1f}s;--dir:{(-1) ** k * rnd.uniform(.7, 1.1):.2f}"/>'
                  for k in range(6))

    css = f"""
    .bar {{ font: 400 10.5px {MONO} }}
    .push {{ transform-origin: 1045px 560px; animation: push 32s {SINE} infinite alternate }}
    @keyframes push {{ to {{ transform: scale(1.05) }} }}
    .hand {{ transform-origin: 1000px 520px; animation: hand 11s ease-in-out infinite }}
    @keyframes hand {{
      0%, 100% {{ transform: translate(0, 0) rotate(0deg) }}
      23% {{ transform: translate(4px, -2px) rotate(.08deg) }}
      51% {{ transform: translate(-3px, 2px) rotate(-.1deg) }}
      77% {{ transform: translate(2px, 3px) rotate(.05deg) }}
    }}
    .fan {{ transform-origin: {fcx}px {fcy}px; animation: spin 1.8s linear infinite }}
    @keyframes spin {{ to {{ transform: rotate(360deg) }} }}
    .dip {{ animation: dip {HUM}s linear infinite }}
    @keyframes dip {{ 0%, 44.9% {{ opacity: 0 }} 45% {{ opacity: .22 }} 46.2% {{ opacity: 0 }} 47.4% {{ opacity: .14 }} 49% {{ opacity: 0 }}
                      86.7% {{ opacity: 0 }} 86.8% {{ opacity: .1 }} 87.6% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}
    .buzz {{ animation: buzz 9s steps(1) infinite }}
    @keyframes buzz {{
      0% {{ opacity: 0 }} 30% {{ opacity: 0 }} 30.4% {{ opacity: .35 }} 30.9% {{ opacity: 0 }}
      70% {{ opacity: 0 }} 70.6% {{ opacity: .6 }} 71.2% {{ opacity: .1 }} 72% {{ opacity: .45 }} 72.4% {{ opacity: 0 }} 100% {{ opacity: 0 }}
    }}
    .mote {{ animation-name: drift, twinkle; animation-timing-function: {SINE}; animation-iteration-count: infinite;
             animation-direction: alternate }}
    @keyframes drift {{ to {{ transform: translate(var(--dx), var(--dy)) }} }}
    @keyframes twinkle {{ from {{ opacity: .1 }} to {{ opacity: .7 }} }}
    .fog {{ mix-blend-mode: screen; transform-box: fill-box; transform-origin: center; animation: fog 13.8s {SINE} infinite }}
    @keyframes fog {{
      0% {{ transform: translateX(0) scale(.55); opacity: 0 }}
      30% {{ opacity: .9 }}
      100% {{ transform: translateX(calc(var(--dir) * 250px)) scale(1.8); opacity: 0 }}
    }}
    .grain {{ mix-blend-mode: overlay; animation: grain .5s steps(1) infinite }}
    @keyframes grain {{
      0% {{ transform: translate(0, 0) }} 20% {{ transform: translate(-37px, 21px) }} 40% {{ transform: translate(53px, -44px) }}
      60% {{ transform: translate(-71px, -13px) }} 80% {{ transform: translate(19px, 66px) }}
    }}
    .vig {{ animation: vig 8s {SINE} infinite alternate }}
    @keyframes vig {{ from {{ opacity: .8 }} to {{ opacity: 1 }} }}
    .blink {{ animation: blink 1s steps(1) infinite }}
    @keyframes blink {{ 50% {{ opacity: 0 }} }}
    .rec {{ animation: blink 2s steps(1) infinite }}
    .cpu {{ opacity: 0; animation: cpu 12s steps(1) infinite }}
    @keyframes cpu {{ 0% {{ opacity: 1 }} 25% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}
    .title {{ animation: rise 1.6s cubic-bezier(.2,.8,.2,1) .4s both }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(8px) }} to {{ opacity: 1; transform: none }} }}
    """
    defs = f"""
    <clipPath id="frame"><rect width="{W}" height="{H}" rx="10"/></clipPath>
    <clipPath id="scene"><rect y="{BAR_H}" width="{W}" height="{SH}"/></clipPath>
    <clipPath id="vent"><rect x="{vx0}" y="{vy0}" width="{vx1 - vx0}" height="{vy1 - vy0}"/></clipPath>
    <radialGradient id="backlight"><stop offset="0" stop-color="#eef3f6"/><stop offset="1" stop-color="#b4c0c8"/></radialGradient>
    <radialGradient id="mote"><stop offset="0" stop-color="#eef4ff"/><stop offset=".6" stop-color="#eef4ff" stop-opacity=".6"/><stop offset="1" stop-color="#eef4ff" stop-opacity="0"/></radialGradient>
    <radialGradient id="cold"><stop offset="0" stop-color="#dfeaff" stop-opacity=".13"/><stop offset="1" stop-color="#dfeaff" stop-opacity="0"/></radialGradient>
    <radialGradient id="vg" cx=".5" cy=".52" r=".72">
      <stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".6"/>
    </radialGradient>
    <filter id="noise" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="1" seed="3" stitchTiles="stitch"/>
      <feColorMatrix values="1 0 0 0 0  1 0 0 0 0  1 0 0 0 0  0 0 0 0 1"/>
    </filter>
    <pattern id="grainp" width="180" height="180" patternUnits="userSpaceOnUse"><rect width="180" height="180" filter="url(#noise)"/></pattern>"""

    scene = f"""
    <g transform="translate(0 {BAR_H}) scale({s:.6f})">
      <g class="push"><g class="hand">
        <image href="{uri}" width="{IW}" height="{IH}"/>
        {vent}
        <g class="buzz"><path d="M330 140 L510 140 L515 300 L330 300 Z" fill="#05070a" opacity=".85"/></g>
        {fog}
        {"".join(motes)}
      </g></g>
      <rect class="dip" width="{IW}" height="{IH}" fill="#000"/>
      <rect class="vig" width="{IW}" height="{IH}" fill="url(#vg)"/>
    </g>
    <g opacity=".05"><rect class="grain" x="-100" y="-100" width="{W + 200}" height="{H + 200}" fill="url(#grainp)"/></g>"""

    top = f"""
    <rect width="{W}" height="{BAR_H}" fill="{BAR}"/><line x1="0" x2="{W}" y1="{BAR_H}" y2="{BAR_H}" stroke="{LINE}"/>
    <g class="bar">
      <rect x="8" y="6" width="22" height="16" rx="3" fill="{FG}"/><text x="19" y="18" text-anchor="middle" fill="{BAR}" font-weight="700">I</text>
      <text x="44" y="18" fill="{MID}">II</text><text x="64" y="18" fill="{MID}">III</text><text x="90" y="18" fill="{MID}">IV</text>
      <text x="124" y="18" fill="{DIM}">15 GB</text>
      <text x="{W / 2}" y="18" text-anchor="middle" fill="{MID}">nabrahma@void : ~/renders/3am</text>
      {"".join(f'<text class="cpu" x="{W - 250}" y="18" text-anchor="end" fill="{MID}" style="animation-delay:-{(4 - k) * 3}s">gpu {v}%</text>' for k, v in enumerate((97, 99, 94, 98)))}
      <text x="{W - 186}" y="18" text-anchor="end" fill="{MID}">71°C</text>
      <text x="{W - 110}" y="18" text-anchor="end" fill="{MID}">▮▮▮▯ 100%</text>
      <text x="{W - 14}" y="18" text-anchor="end" fill="{FG}">03<tspan class="blink">:</tspan>00</text>
    </g>"""
    bottom = f"""
    <rect y="{H - BAR_H}" width="{W}" height="{BAR_H}" fill="{BAR}"/><line x1="0" x2="{W}" y1="{H - BAR_H}" y2="{H - BAR_H}" stroke="{LINE}"/>
    <g class="bar">
      <rect x="8" y="{H - 22}" width="78" height="16" rx="3" fill="{FG}"/><text x="47" y="{H - 10}" text-anchor="middle" fill="{BAR}" font-weight="700">nabrahma</text>
      <text x="100" y="{H - 10}" fill="{MID}">tools · technical art · systems</text>
      <text x="{W / 2}" y="{H - 10}" text-anchor="middle" fill="{DIM}">♪ the fridge hum, 3am</text>
      <text x="{W - 14}" y="{H - 10}" text-anchor="end" fill="{MID}">render · my own scene</text>
    </g>"""
    title = f"""
    <g class="title m">
      <text x="30" y="{BAR_H + SH - 44}" fill="{FG}" font-size="28" font-weight="300" letter-spacing="1">nabrahma</text>
      <text x="32" y="{BAR_H + SH - 24}" fill="{MID}" font-size="10.5" letter-spacing="2.2">TOOLS · TECH ART · SYSTEMS</text>
    </g>
    <g class="m" font-size="10" letter-spacing="1.5">
      <circle class="rec" cx="{W - 96}" cy="{BAR_H + 22}" r="3.2" fill="#d7dbe8"/>
      <text x="{W - 86}" y="{BAR_H + 25.5}" fill="{MID}">03:00 AM</text>
    </g>"""
    body = f"""
  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="#06070a"/>
    <g clip-path="url(#scene)">{scene}</g>
    {title}
    {top}
    {bottom}
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="{LINE}"/>"""
    return svg(W, H, "nabrahma. A kitchen at 3am that I built and rendered in 3D: an open fridge humming, a fan turning in the vent, dust in the light.", body, css, defs)


SINE = "cubic-bezier(.37,0,.63,1)"  # close to half a sine wave


# ---------------------------------------------------------------- the stack card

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


# ---------------------------------------------------------------- headings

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
    import iso_scenes as scenes
    files = {
        "hero.svg": hero(),
        "card-ps2cc.svg": scenes.ps2cc(),
        "card-shortcircuit.svg": scenes.shortcircuit(),
        "card-realworn.svg": scenes.realworn(),
        "card-realdust.svg": scenes.realdust(),
        "card-swayfield.svg": scenes.swayfield(),
        "card-realindex.svg": scenes.realindex(),
        "card-stack.svg": neofetch(),
        "btn-portfolio.svg": scenes.link_tile("portfolio", 0),
        "btn-linkedin.svg": scenes.link_tile("linkedin", 1),
        "btn-itch.svg": scenes.link_tile("itch.io", 2),
        "btn-email.svg": scenes.link_tile("email", 3),
        "h-tools.svg": heading("01", "things i make"),
        "h-blender.svg": heading("02", "blender extensions"),
        "h-oss.svg": heading("03", "open source"),
    }
    OUT.mkdir(exist_ok=True)
    import iso
    for name, s in files.items():
        (OUT / name).write_text(iso.check_svg(name, s), encoding="utf-8")
        print(f"{name:26s} {len(s.encode()) / 1024:7.1f} KB")


if __name__ == "__main__":
    main()
