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


# ---------------------------------------------------------------- dithered posters
# Each project card is a dot-matrix print: a navy ground, two or three inks,
# ordered (Bayer) dithering, every pixel a square dot with a gap around it.
# The art is computed here into a few PNG layers, and only those layers
# move, by transforms and opacity. A few images moving is cheap to draw,
# so the browser keeps it smooth.

CELL = 3      # css px per dot cell
SUPER = 2     # image px per css px, for sharp dots on high-density screens


def _bayer(n):
    if n == 1:
        return np.zeros((1, 1))
    b = _bayer(n // 2)
    return np.block([[4 * b, 4 * b + 2], [4 * b + 3, 4 * b + 1]])


BAYER = (_bayer(8) + .5) / 64


def dither(L, levels):
    """Brightness in [0,1] to integer ink levels 0..levels-1, ordered dither."""
    h, w = L.shape
    t = np.tile(BAYER, (h // 8 + 1, w // 8 + 1))[:h, :w]
    return np.clip(np.floor(np.clip(L, 0, 1) * (levels - 1) + t), 0, levels - 1).astype(int)


def dots(lv, inks, solid=None, solid_ink=None):
    """
    Ink levels to an RGBA image of square dots. inks maps level to RGB; level
    0 is left clear. solid, a bool grid, is filled flat (to hide what is behind).
    """
    from PIL import Image
    c = CELL * SUPER
    d = c - SUPER  # leave a one css px gap
    o = (c - d) // 2
    h, w = lv.shape
    up = np.kron(lv, np.ones((c, c), int))
    pat = np.zeros((c, c), bool)
    pat[o:o + d, o:o + d] = True
    pat = np.tile(pat, (h, w))
    img = np.zeros((h * c, w * c, 4), np.uint8)
    if solid is not None:
        img[np.kron(solid, np.ones((c, c), bool))] = (*solid_ink, 255)
    for k, col in inks.items():
        img[(up == k) & pat] = (*col, 255)
    return Image.fromarray(img, "RGBA")


def png(img):
    import base64
    import io
    from PIL import Image
    q = img.quantize(colors=16, method=Image.Quantize.FASTOCTREE)
    buf = io.BytesIO()
    q.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def layer(img, x=0, y=0, cls="", ident=""):
    w, h = img.size[0] / SUPER, img.size[1] / SUPER
    i = f' id="{ident}"' if ident else ""
    c = f' class="{cls}"' if cls else ""
    return f'<image{i}{c} href="{png(img)}" x="{f1(x)}" y="{f1(y)}" width="{f1(w)}" height="{f1(h)}"/>'


def hex_(rgb):
    return "#%02x%02x%02x" % rgb


def lum_of(path, size, gamma=1.0, lo=0.0, hi=1.0):
    from PIL import Image
    im = Image.open(path).convert("L").resize(size, Image.LANCZOS)
    a = np.asarray(im, float) / 255
    return np.clip((a - lo) / (hi - lo), 0, 1) ** gamma


def poster(w, h, ground, body, css, defs, label, name, tag, meta, ink):
    """The frame every poster shares: a rounded print with a small colophon."""
    hud = f"""
  <g class="m">
    <rect x="16" y="{h - 46}" width="30" height="30" fill="{ground}" stroke="{ink}" stroke-width="1.6"/>
    <text x="31" y="{h - 26.5}" text-anchor="middle" font-size="12" font-weight="700" fill="{ink}">{esc(name[:2].lower())}</text>
    <rect x="52" y="{h - 46}" width="{max(len(name) * 7.6, len(tag) * 6.2) + 14}" height="30" fill="{ground}" opacity=".82"/>
    <text x="58" y="{h - 34}" font-size="11" font-weight="700" fill="{ink}" letter-spacing="1.2">{esc(name.upper())}</text>
    <text x="58" y="{h - 21}" font-size="9.5" fill="{ink}" opacity=".7">{esc(tag)}</text>
    <text x="{w - 16}" y="22" text-anchor="end" font-size="9.5" fill="{ink}" opacity=".75" letter-spacing="1.2">{esc(meta)}</text>
  </g>"""
    frame = f"""
  <defs><clipPath id="print"><rect width="{w}" height="{h}" rx="10"/></clipPath>{defs}</defs>
  <g clip-path="url(#print)">
    <rect width="{w}" height="{h}" fill="{ground}"/>
    {body}
    {hud}
  </g>
  <rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="none" stroke="#ffffff" stroke-opacity=".08"/>"""
    return svg(w, h, label, frame, css)


GLITCH = """
    .gl1, .gl2 { opacity: 0; animation: glitch 6s steps(1) infinite }
    .gl2 { animation-delay: -2.7s }
    @keyframes glitch {
      0%, 86% { opacity: 0; transform: translateX(0) }
      87% { opacity: 1; transform: translateX(9px) }
      88.5% { transform: translateX(-6px) }
      90% { transform: translateX(4px) }
      91% { opacity: 0 }
      100% { opacity: 0 }
    }"""


def card_ps2cc():
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NAVY, TEAL, PINK, CRIM = (6, 10, 28), (111, 163, 150), (236, 172, 232), (196, 22, 74)
    # the ground: crimson rosettes, larger than the print so it can drift
    bw, bh = int(cols * 1.25), int(rows * 1.3)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(float)
    sp = 30
    cx, cy = (xx + sp / 2) % sp - sp / 2, (yy + sp / 2) % sp - sp / 2
    r, a = np.hypot(cx, cy), np.arctan2(cy, cx)
    rng = np.random.default_rng(5)
    ros = (.5 + .5 * np.cos(r * .62)) * (.55 + .45 * np.cos(6 * a + r * .3))
    L = .02 + .78 * ros ** 1.4 * (.55 + .45 * np.sin(xx * .05 + yy * .04)) + rng.normal(0, .05, ros.shape)
    bg = dots(dither(L * .9, 2), {1: CRIM})
    # the subject: one of my own PS2CC characters, lit by a flashlight
    sw = 118
    lum = lum_of(ROOT / "art" / "ps2cc_flashlight.jpg", (sw, rows), gamma=1.45, lo=.04, hi=1.0)
    raw = lum_of(ROOT / "art" / "ps2cc_flashlight.jpg", (sw, rows))
    from scipy import ndimage
    mask = ndimage.binary_fill_holes(ndimage.binary_closing(raw > .06, iterations=3))
    mask = ndimage.binary_dilation(mask, iterations=1)
    subj = dots(dither(lum, 3), {1: TEAL, 2: PINK}, solid=mask, solid_ink=NAVY)
    sx = W - sw * CELL
    css = f"""
    .bg {{ animation: bg 46s {SINE} infinite alternate }}
    @keyframes bg {{ to {{ transform: translate(-{f1((bw - cols) * CELL)}px, -{f1((bh - rows) * CELL)}px) }} }}
    .fl {{ animation: fl 6s {SINE} infinite alternate }}
    @keyframes fl {{ to {{ transform: translateY(-4px) }} }}
    .scan {{ animation: scan 5s linear infinite }}
    @keyframes scan {{ from {{ transform: translateY(-10px) }} to {{ transform: translateY({H + 10}px) }} }}
    {GLITCH}
    """
    defs = f"""
    <clipPath id="b1"><rect x="{sx}" y="96" width="{W - sx}" height="14"/></clipPath>
    <clipPath id="b2"><rect x="{sx}" y="171" width="{W - sx}" height="9"/></clipPath>
    <pattern id="dl" width="6" height="3" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{hex_(PINK)}"/></pattern>"""
    body = f"""
    <g class="bg">{layer(bg)}</g>
    <g class="fl">
      {layer(subj, sx, 0, ident="face")}
      <g clip-path="url(#b1)"><use href="#face" class="gl1"/></g>
      <g clip-path="url(#b2)"><use href="#face" class="gl2"/></g>
    </g>
    <g class="scan"><rect x="0" y="0" width="{W}" height="2" fill="url(#dl)" opacity=".55"/></g>"""
    return poster(W, H, hex_(NAVY), body, css, defs, "PS2CC. A PS2-era character creator: one of its characters, lit by a flashlight, as a dithered print.",
                  "PS2CC", "characters from another era.", "TRIS 12K · UNITY", hex_(PINK))


def card_shortcircuit():
    from PIL import Image, ImageDraw
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    BLACK, DRED, RED, HOT, BLUE = (6, 4, 10), (120, 12, 24), (214, 30, 44), (250, 214, 214), (70, 120, 230)
    k = 6  # draw large, then shrink into cells
    ccx, ccy = cols * .5, rows * .42

    def canvas():
        return Image.new("L", (cols * k, rows * k), 0)

    def shrink(im):
        return np.asarray(im.resize((cols, rows), Image.LANCZOS), float) / 255

    rng = random.Random(4)
    rays = canvas()
    dr = ImageDraw.Draw(rays)
    for _ in range(150):
        ang = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(16, 22) * k
        r1 = r0 + rng.uniform(10, 72) * k
        x0, y0 = ccx * k + r0 * math.cos(ang), ccy * k + r0 * math.sin(ang)
        x1, y1 = ccx * k + r1 * math.cos(ang), ccy * k + r1 * math.sin(ang)
        dr.line((x0, y0, x1, y1), fill=rng.randint(110, 255), width=rng.choice([2, 3, 4, 6]))
        if rng.random() < .25:  # a spark at the tip
            dr.ellipse((x1 - 5, y1 - 5, x1 + 5, y1 + 5), fill=255)
    core = canvas()
    dc = ImageDraw.Draw(core)
    R = 16 * k
    for j, rr in enumerate(range(R, 0, -int(2.2 * k))):
        dc.ellipse((ccx * k - rr, ccy * k - rr, ccx * k + rr, ccy * k + rr), outline=255 if j % 2 == 0 else 150, width=int(1.2 * k))
    for _ in range(14):  # broken traces across the core, like a burnt board
        a0 = rng.uniform(0, 2 * math.pi)
        pts = [(ccx * k + rng.uniform(.2, .9) * R * math.cos(a0 + t * .4), ccy * k + rng.uniform(.2, .9) * R * math.sin(a0 + t * .4)) for t in range(3)]
        dc.line(pts, fill=255, width=k)
    dc.ellipse((ccx * k - 3.5 * k, ccy * k - 3.5 * k, ccx * k + 3.5 * k, ccy * k + 3.5 * k), fill=255)
    rl = dots(dither(shrink(rays) * .95, 3), {1: DRED, 2: RED})
    cl = dots(dither(shrink(core), 3), {1: RED, 2: HOT})
    specks = []
    for _ in range(16):
        x, y = rng.uniform(20, W - 20), rng.uniform(20, H - 60)
        specks.append(f'<rect class="tw" x="{f1(x)}" y="{f1(y)}" width="2" height="2" fill="{hex_(BLUE)}" style="animation-delay:-{rng.uniform(0, 3):.1f}s"/>')

    def ticks(n):
        out = []
        p = 112.4
        for i in range(n):
            p += rng.uniform(-.9, .8)
            kind = rng.random()
            s = (f"{p:7.2f}" if kind < .4 else f"{rng.uniform(-2, 2):+.2f}%" if kind < .6 else
                 f"{rng.randint(1000, 99999):>6}" if kind < .8 else rng.choice(["fill ok", "stop ok", "state ok", "gate 3/9", "9 ms"]))
            out.append(s)
        return out

    col_h = 40 * 11
    cols_svg = []
    for ci, x in enumerate((14, 52, W - 92, W - 50)):
        lines = ticks(40)
        t = "".join(f'<text x="{x}" y="{12 + i * 11}" fill="{hex_(RED)}" opacity="{rng.uniform(.25, .8):.2f}">{esc(s)}</text>' for i, s in enumerate(lines))
        dur = rng.choice([18, 24, 30])
        cols_svg.append(f'<g class="up" style="animation-duration:{dur}s;animation-delay:-{rng.uniform(0, dur):.1f}s">{t}<g transform="translate(0 {col_h})">{t}</g></g>')
    css = f"""
    .tk {{ font: 400 8.5px {MONO} }}
    .up {{ animation-name: up; animation-timing-function: linear; animation-iteration-count: infinite }}
    @keyframes up {{ to {{ transform: translateY(-{col_h}px) }} }}
    .spin {{ transform-origin: {f1(ccx * CELL)}px {f1(ccy * CELL)}px; animation: spin 90s linear infinite }}
    .spin2 {{ transform-origin: {f1(ccx * CELL)}px {f1(ccy * CELL)}px; animation: spin 140s linear infinite reverse; opacity: .45 }}
    @keyframes spin {{ to {{ transform: rotate(360deg) }} }}
    .pulse {{ transform-origin: {f1(ccx * CELL)}px {f1(ccy * CELL)}px; animation: pulse 2.4s {SINE} infinite alternate }}
    @keyframes pulse {{ from {{ transform: scale(.97) }} to {{ transform: scale(1.04) }} }}
    .flick {{ animation: flick 4s steps(1) infinite }}
    @keyframes flick {{ 0%, 60% {{ opacity: 1 }} 61% {{ opacity: .55 }} 62% {{ opacity: 1 }} 79% {{ opacity: 1 }} 80% {{ opacity: .7 }} 81%, 100% {{ opacity: 1 }} }}
    .tw {{ animation: tw 2.6s {SINE} infinite alternate }}
    @keyframes tw {{ from {{ opacity: .1 }} to {{ opacity: 1 }} }}
    """
    rays_svg = layer(rl)
    body = f"""
    <g class="tk">{"".join(cols_svg)}</g>
    <g class="spin2">{rays_svg}</g>
    <g class="spin flick">{rays_svg}</g>
    <g class="pulse">{layer(cl)}</g>
    {"".join(specks)}"""
    return poster(W, H, hex_(BLACK), body, css, "", "ShortCircuit. A live trading engine: a short circuit of red sparks, with price ticks scrolling past.",
                  "ShortCircuit", "proves it, or it doesn't trade.", "NSE · LIVE", hex_(RED))


def card_realdust():
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NAVY, DEEP, PERI, LIGHT, CORAL = (7, 11, 30), (52, 62, 150), (96, 112, 228), (206, 212, 250), (230, 98, 106)
    from PIL import Image
    im = Image.open(ROOT / "art" / "realdust_attic.jpg").convert("L")
    iw, ih = im.size
    ch = iw * rows / cols
    im = im.crop((0, (ih - ch) / 2, iw, (ih + ch) / 2)).resize((int(cols * 1.06), int(rows * 1.06)), Image.LANCZOS)
    a = np.asarray(im, float) / 255
    # grade it down to night: only what the lamp touches stays bright
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(float)
    lx, ly = a.shape[1] * .615, a.shape[0] * .2
    cone = np.clip(1 - np.abs(xx - lx) / (10 + (yy - ly).clip(0) * .78), 0, 1) ** 1.3 * (yy > ly)
    lamp = np.exp(-((xx - lx) ** 2 + ((yy - ly) * 1.6) ** 2) / 40)
    L = a ** 6 * .3 + cone * .75 * a ** 1.4 + lamp * .95
    art = dots(dither(np.clip(L, 0, 1), 4), {1: DEEP, 2: PERI, 3: LIGHT})
    rng = random.Random(8)
    motes = []
    for i in range(34):
        x = lx * CELL + rng.uniform(-90, 110)
        y = rng.uniform(ly * CELL + 20, H - 70)
        col = hex_(CORAL) if i % 3 == 0 else hex_(LIGHT)
        dur = rng.choice([8, 12, 16])
        motes.append(f'<rect class="mo" x="{f1(x)}" y="{f1(y)}" width="2" height="2" fill="{col}" '
                     f'style="--dx:{rng.uniform(-24, 24):.0f}px;--dy:{rng.uniform(-30, 12):.0f}px;animation-duration:{dur}s,{dur / 4:.0f}s;'
                     f'animation-delay:-{rng.uniform(0, dur):.1f}s,-{rng.uniform(0, 4):.1f}s"/>')
    css = f"""
    .push {{ transform-origin: {f1(lx * CELL)}px {f1(ly * CELL)}px; animation: push 26s {SINE} infinite alternate }}
    @keyframes push {{ from {{ transform: translate(-8px, -6px) scale(1) }} to {{ transform: translate(-8px, -6px) scale(1.04) }} }}
    .mo {{ animation-name: drift, tw; animation-timing-function: {SINE}; animation-iteration-count: infinite; animation-direction: alternate }}
    @keyframes drift {{ to {{ transform: translate(var(--dx), var(--dy)) }} }}
    @keyframes tw {{ from {{ opacity: .1 }} to {{ opacity: 1 }} }}
    .lampf {{ animation: lampf 7s steps(1) infinite }}
    @keyframes lampf {{ 0%, 70% {{ opacity: 0 }} 71% {{ opacity: .5 }} 72% {{ opacity: 0 }} 74% {{ opacity: .3 }} 75%, 100% {{ opacity: 0 }} }}
    """
    body = f"""
    <g class="push">{layer(art)}</g>
    <rect class="lampf" width="{W}" height="{H}" fill="{hex_(NAVY)}"/>
    {"".join(motes)}"""
    return poster(W, H, hex_(NAVY), body, css, "", "RealDust. Dust for Blender: an attic from the RealDust renders, under one lamp, as a dithered print, with dust drifting in the light.",
                  "RealDust", "time, settled.", "AGE · YEARS", hex_(LIGHT))


def card_realworn():
    from PIL import Image, ImageDraw
    from scipy import ndimage
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    GROUND, SAND, MINT, PURPLE, DARK = (27, 27, 31), (199, 180, 138), (159, 199, 184), (124, 62, 240), (60, 54, 48)
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    # the brick under the paint: courses, mortar, chips and a few cracks
    bh, bwid = 7, 17
    course = (yy // bh).astype(int)
    off = (course % 2) * bwid / 2
    u, v = (xx + off) % bwid, yy % bh
    mortar = (u < 1.2) | (v < 1.2)
    hgt = np.where(mortar, 0, 1.0) + ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 1.2) * .35
    crack = Image.new("L", (cols, rows), 0)
    dc = ImageDraw.Draw(crack)
    rr = random.Random(2)
    for _ in range(5):
        x, y = rr.uniform(0, cols), rr.uniform(0, rows)
        pts = [(x, y)]
        for _ in range(12):
            x += rr.uniform(-4, 4)
            y += rr.uniform(1, 5)
            pts.append((x, y))
        dc.line(pts, fill=255, width=1)
    hgt -= np.asarray(crack, float) / 255 * 1.2
    gy, gx = np.gradient(ndimage.gaussian_filter(hgt, .7))
    shade = np.clip(.72 - gx * 1.2 - gy * 1.2, 0, 1) * np.where(mortar, .12, 1)
    brick = dots(dither(shade, 3), {1: (128, 104, 72), 2: SAND})
    # the paint: a pale coat in two inks, with its own grain
    pn = ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 2.5)
    paint_lv = np.where(((xx + yy) % 2 == 0), 1, 2) * (pn > -.35)
    paint = dots(paint_lv, {1: MINT, 2: PURPLE})
    # the hole: a ragged, dithered edge, scaled up and down to wear and heal
    hx, hy = cols * .52, rows * .45
    rad = np.hypot((xx - hx) / 1.15, yy - hy) / (rows * .55)
    edge = rad + ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 3) * .22
    hole = dither(np.clip(1.6 - 2.2 * edge, 0, 1), 2)
    mask_img = dots(hole, {1: (0, 0, 0)})
    # dots leave gaps; in a mask those gaps would let paint through, so fill them
    m = np.asarray(mask_img).copy()
    a = ndimage.binary_dilation(m[..., 3] > 0, iterations=SUPER)
    m[a] = (0, 0, 0, 255)
    from PIL import Image as _I
    mask_img = _I.fromarray(m, "RGBA")
    cxp, cyp = hx * CELL, hy * CELL
    css = f"""
    .wear {{ transform-origin: {f1(cxp)}px {f1(cyp)}px; animation: wear 10s cubic-bezier(.4,0,.2,1) infinite }}
    @keyframes wear {{
      0% {{ transform: scale(.05) }} 12% {{ transform: scale(.05) }}
      55% {{ transform: scale(1.05) }} 78% {{ transform: scale(1.05) }} 100% {{ transform: scale(.05) }}
    }}
    .brush {{ animation: brush 10s {SINE} infinite }}
    @keyframes brush {{
      0%, 12% {{ transform: translate({f1(cxp)}px, {f1(cyp)}px); opacity: 0 }}
      16% {{ opacity: 1 }}
      30% {{ transform: translate({f1(cxp + 60)}px, {f1(cyp - 30)}px) }}
      44% {{ transform: translate({f1(cxp - 70)}px, {f1(cyp + 20)}px) }}
      55% {{ transform: translate({f1(cxp + 30)}px, {f1(cyp + 40)}px); opacity: 1 }}
      60%, 100% {{ opacity: 0; transform: translate({f1(cxp + 30)}px, {f1(cyp + 40)}px) }}
    }}
    """
    defs = f"""<mask id="worn" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
      <rect width="{W}" height="{H}" fill="#fff"/>
      <g class="wear">{layer(mask_img)}</g>
    </mask>"""
    body = f"""
    {layer(brick)}
    <g mask="url(#worn)">{layer(paint)}</g>
    <g class="brush"><rect x="-14" y="-14" width="28" height="28" fill="none" stroke="{hex_(SAND)}" stroke-width="1.5" stroke-dasharray="2 3"/>
      <rect x="-1.5" y="-1.5" width="3" height="3" fill="{hex_(SAND)}"/></g>"""
    return poster(W, H, hex_(GROUND), body, css, defs, "RealWorn. Paintable wear for Blender: a painted wall wearing through to the brick and back, as a dithered print.",
                  "RealWorn", "wear, painted on.", "LAYER · REVEAL", hex_(SAND))


def card_swayfield():
    from PIL import Image, ImageDraw
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NIGHT, DUSK, LAV, MINT, BRIGHT = (8, 12, 22), (40, 52, 96), (184, 168, 240), (110, 190, 160), (214, 244, 226)
    rng = random.Random(6)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    sky = .28 * (yy / rows) ** 1.6
    mx, my, mr = cols * .8, rows * .24, 11
    d = np.hypot(xx - mx, yy - my)
    mz = np.sqrt(np.clip(1 - (d / mr) ** 2, 0, 1))
    moon = (d < mr) * np.clip(.35 + .65 * (mz * .6 - (xx - mx) / mr * .45 - (yy - my) / mr * .3), 0, 1)
    halo = np.exp(-((d - mr).clip(0) / 9) ** 2) * .35 * (d >= mr)
    hills = rows * .62 - 6 * np.sin(xx * .03 + 1) - 3 * np.sin(xx * .09)
    L_sky = np.where(yy > hills, .1, sky) + halo
    stars = np.random.default_rng(1).random((rows, cols)) < .012
    skylv = dither(L_sky, 2)
    skylv[stars & (yy < hills)] = 1
    mlv = dither(moon, 3) + 1
    skylv[d < mr] = mlv[d < mr]
    skyimg = dots(np.clip(skylv, 0, 3), {1: DUSK, 2: LAV, 3: BRIGHT})
    k = 5

    def strip(y0, hmin, hmax, n, tone):
        im = Image.new("L", (cols * k, rows * k), 0)
        dr = ImageDraw.Draw(im)
        for _ in range(n):
            x = rng.uniform(-10, cols + 10) * k
            hh = rng.uniform(hmin, hmax) * k
            lean = rng.uniform(-4, 9) * k
            pts = [(x + lean * (t / 8) ** 2, y0 * k - hh * t / 8) for t in range(9)]
            dr.line(pts, fill=int(255 * tone * rng.uniform(.7, 1)), width=rng.choice([3, 4, 5]))
        a = np.asarray(im.resize((cols, rows), Image.LANCZOS), float) / 255
        return dots(dither(a * 1.15, 3), {1: MINT, 2: BRIGHT})

    back = strip(rows * .7, 6, 14, 260, .45)
    mid = strip(rows * .86, 10, 26, 300, .7)
    front = strip(rows + 2, 18, 44, 240, 1)
    streaks = "".join(f'<rect class="wind" x="{W}" y="{rng.uniform(30, H * .55):.0f}" width="{rng.choice([12, 18, 24])}" height="2" fill="{hex_(LAV)}" '
                      f'style="animation-delay:-{rng.uniform(0, 7):.1f}s;animation-duration:{rng.choice([5, 7, 9])}s"/>' for _ in range(7))
    flies = "".join(f'<rect class="fly" x="{rng.uniform(30, W - 30):.0f}" y="{rng.uniform(H * .45, H * .8):.0f}" width="2" height="2" fill="{hex_(LAV)}" '
                    f'style="animation-delay:-{rng.uniform(0, 6):.1f}s"/>' for _ in range(12))
    css = f"""
    .sw1, .sw2, .sw3 {{ transform-box: fill-box; transform-origin: 50% 100% }}
    .sw1 {{ animation: sw 3.4s {SINE} infinite alternate; --a: 3deg }}
    .sw2 {{ animation: sw 2.8s {SINE} infinite alternate -.6s; --a: 5deg }}
    .sw3 {{ animation: sw 2.3s {SINE} infinite alternate -1.1s; --a: 7deg }}
    @keyframes sw {{ from {{ transform: skewX(calc(var(--a) * .2)) }} to {{ transform: skewX(calc(var(--a) * -1)) }} }}
    .wind {{ animation-name: wind; animation-timing-function: linear; animation-iteration-count: infinite }}
    @keyframes wind {{ to {{ transform: translateX(-{W + 40}px) }} }}
    .fly {{ animation: fly 3s {SINE} infinite alternate }}
    @keyframes fly {{ from {{ opacity: .05; transform: translate(0, 0) }} to {{ opacity: 1; transform: translate(10px, -6px) }} }}
    """
    body = f"""
    {layer(skyimg)}
    {streaks}
    <g class="sw1">{layer(back)}</g>
    {flies}
    <g class="sw2">{layer(mid)}</g>
    <g class="sw3">{layer(front)}</g>"""
    return poster(W, H, hex_(NIGHT), body, css, "", "Swayfield. One-click animated grass for Blender: a meadow under a moon, swaying in the wind, as a dithered print.",
                  "Swayfield", "wind you can direct.", "WIND · ROLLING MEADOW", hex_(BRIGHT))


def card_realindex():
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    NAVY, INDIGO, PERI, WHITE, CORAL = (7, 10, 26), (52, 62, 160), (98, 114, 232), (222, 226, 255), (232, 100, 100)
    rad = 15
    slots = [(cols * x, rows * y) for y in (.3, .66) for x in (.2, .5, .8)]
    empty = 4
    L = np.zeros((rows, cols))
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    light = np.array([-.5, -.6, .62])
    light /= np.linalg.norm(light)

    def ball(cx, cy, kind):
        dx, dy = (xx - cx) / rad, (yy - cy) / rad
        rr = dx * dx + dy * dy
        inside = rr < 1
        nz = np.sqrt(np.clip(1 - rr, 0, 1))
        lam = np.clip(dx * light[0] + dy * light[1] + nz * light[2], 0, 1)
        spec = np.clip(lam, 0, 1) ** 24
        if kind == 0:   # matte clay
            v = .15 + .7 * lam
        elif kind == 1:  # metal: a horizon band reflected
            v = .1 + .8 * (np.abs(np.sin(dy * 3.2 + dx * .4)) ** 3) * (.4 + .6 * lam) + spec
        elif kind == 2:  # checker texture
            v = (.2 + .65 * lam) * np.where((np.floor((dx / (nz + .4)) * 3) + np.floor(dy * 3)) % 2 == 0, 1, .45)
        elif kind == 3:  # glass: rim and highlight
            v = .12 + .75 * (rr ** 2.2) + spec * 1.2
        elif kind == 5:  # rough stone
            v = (.15 + .7 * lam) * (.7 + .3 * np.sin(dx * 13) * np.sin(dy * 11))
        else:
            v = 0
        return np.where(inside, np.clip(v, 0, 1), 0)

    for i, (cx, cy) in enumerate(slots):
        if i != empty:
            L = np.maximum(L, ball(cx, cy, i))
        sh = np.exp(-(((xx - cx) / (rad * 1.1)) ** 2 + ((yy - cy - rad * 1.05) / 2.2) ** 2))
        L = np.maximum(L, sh * .22)
    lib = dots(dither(L, 4), {1: INDIGO, 2: PERI, 3: WHITE})
    # the new asset, on its own layer so it can fall into the empty slot
    ex, ey = slots[empty]
    nb = np.zeros((rows, cols))
    dxx, dyy = (xx - ex) / rad, (yy - ey) / rad
    rr = dxx * dxx + dyy * dyy
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    lam = np.clip(dxx * light[0] + dyy * light[1] + nz * light[2], 0, 1)
    nb = np.where(rr < 1, .2 + .75 * lam + lam ** 24, 0)
    newball = dots(dither(np.clip(nb, 0, 1), 3), {1: CORAL, 2: WHITE})
    px, py = ex * CELL, ey * CELL
    labels = ["bricks_2k", "chrome", "checker", "glass", "", "slate_4k"]
    tags = "".join(f'<text x="{f1(x * CELL)}" y="{f1((y + rad + 6) * CELL)}" text-anchor="middle" fill="{hex_(PERI)}" opacity=".8">{t}</text>'
                   for (x, y), t in zip(slots, labels) if t)
    css = f"""
    .lbl {{ font: 400 8.5px {MONO} }}
    .drop {{ animation: drop 6s linear infinite }}
    @keyframes drop {{
      0% {{ transform: translateY(-{f1(py + 40)}px); opacity: 0; animation-timing-function: cubic-bezier(.5,0,1,.5) }}
      2% {{ opacity: 1 }}
      16% {{ transform: translateY(0); animation-timing-function: cubic-bezier(0,.5,.5,1) }}
      21% {{ transform: translateY(-14px); animation-timing-function: cubic-bezier(.5,0,1,.5) }}
      26% {{ transform: translateY(0) }}
      86% {{ transform: translateY(0); opacity: 1 }}
      92%, 100% {{ transform: translateY(0); opacity: 0 }}
    }}
    .ring {{ transform-origin: {f1(px)}px {f1(py + rad * CELL)}px; animation: ring 6s cubic-bezier(.2,.6,.4,1) infinite }}
    @keyframes ring {{ 0%, 15.9% {{ transform: scale(.3); opacity: 0 }} 16% {{ opacity: .9 }} 40%, 100% {{ transform: scale(2.4); opacity: 0 }} }}
    .tagn {{ animation: tagn 6s steps(1) infinite }}
    @keyframes tagn {{ 0%, 26% {{ opacity: 0 }} 27%, 86% {{ opacity: .9 }} 92%, 100% {{ opacity: 0 }} }}
    """
    body = f"""
    {layer(lib)}
    <ellipse class="ring" cx="{f1(px)}" cy="{f1(py + rad * CELL)}" rx="{f1(rad * CELL)}" ry="{f1(rad * CELL * .22)}" fill="none" stroke="{hex_(CORAL)}" stroke-width="2" stroke-dasharray="2 3"/>
    <g class="drop">{layer(newball)}</g>
    <g class="lbl">{tags}<text class="tagn" x="{f1(px)}" y="{f1((ey + rad + 6) * CELL)}" text-anchor="middle" fill="{hex_(CORAL)}">new_download</text></g>"""
    return poster(W, H, hex_(NAVY), body, css, "", "RealIndex. A self-building asset library for Blender: material balls, with a new download dropping into its slot, as a dithered print.",
                  "RealIndex", "drop it. it's there.", "ASSETS · 6", hex_(WHITE))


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
        "card-ps2cc.svg": card_ps2cc(),
        "card-shortcircuit.svg": card_shortcircuit(),
        "card-realworn.svg": card_realworn(),
        "card-realdust.svg": card_realdust(),
        "card-swayfield.svg": card_swayfield(),
        "card-realindex.svg": card_realindex(),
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
