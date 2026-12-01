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
    <rect x="{w - 22 - len(meta) * 6.9}" y="10" width="{len(meta) * 6.9 + 12}" height="17" fill="{ground}" opacity=".82"/>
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


def card_ps2cc():
    """
    The creator itself: a PS2-style menu stepping through head, hair, jacket,
    skin and build, the character rebuilding as each value changes, and a
    wireframe pass that shows the low-poly mesh under the face.
    """
    from PIL import Image, ImageDraw
    from scipy import ndimage
    from scipy.spatial import Delaunay
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NAVY, TEAL, PINK, CRIM, WIRE = (6, 10, 28), (111, 163, 150), (236, 172, 232), (196, 22, 74), (255, 236, 250)
    T = 10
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
    mask = ndimage.binary_fill_holes(ndimage.binary_closing(raw > .06, iterations=3))
    mask = ndimage.binary_dilation(mask, iterations=1)
    subj = dots(dither(lum, 3), {1: TEAL, 2: PINK}, solid=mask, solid_ink=NAVY)
    sx = W - sw * CELL
    # the mesh under it: a low-poly triangulation of the silhouette, dense at the edge
    pr = random.Random(9)
    pts = []
    for y in range(2, rows, 9):
        for x in range(2, sw, 9):
            px_, py_ = x + pr.uniform(-3, 3), y + pr.uniform(-3, 3)
            if 0 <= int(py_) < rows and 0 <= int(px_) < sw and mask[int(py_), int(px_)]:
                pts.append((px_, py_))
    edge = mask & ~ndimage.binary_erosion(mask)
    ey, ex = np.nonzero(edge)
    for j in range(0, len(ex), 7):
        pts.append((ex[j], ey[j]))
    pts = np.array(pts, float)
    tri = Delaunay(pts)
    wim = Image.new("L", (sw, rows), 0)
    dw = ImageDraw.Draw(wim)
    for s in tri.simplices:
        p = pts[s]
        c = p.mean(0)
        if mask[int(min(c[1], rows - 1)), int(min(c[0], sw - 1))] and np.ptp(p[:, 0]) < 24 and np.ptp(p[:, 1]) < 24:
            dw.polygon([tuple(q) for q in p], outline=255)
    wire = dots((np.asarray(wim) > 0).astype(int), {1: WIRE})

    # the menu
    MX, MY, MW = 20, 34, 190
    items = [("head", "04", "05"), ("hair", "11", "12"), ("jacket", "07", "08"), ("skin", .62, .44), ("build", .38, .56)]
    RH = 17
    menu = []
    clips = []
    for i, (name, v0, v1) in enumerate(items):
        y = MY + 40 + i * RH
        menu.append(f'<text x="{MX + 12}" y="{y}" fill="{hex_(TEAL)}">{name}</text>')
        if isinstance(v0, str):
            menu.append(f'<g class="ar ar{i}"><text x="{MX + 108}" y="{y}" fill="{hex_(PINK)}">&lt;</text>'
                        f'<text x="{MX + 160}" y="{y}" fill="{hex_(PINK)}">&gt;</text></g>')
            clips.append(f'<clipPath id="od{i}"><rect x="{MX + 118}" y="{y - 10}" width="36" height="13"/></clipPath>')
            menu.append(f'<g clip-path="url(#od{i})"><g class="od od{i}"><text x="{MX + 136}" y="{y}" text-anchor="middle" fill="{hex_(PINK)}">{v0}</text>'
                        f'<text x="{MX + 136}" y="{y + 13}" text-anchor="middle" fill="{hex_(PINK)}">{v1}</text></g></g>')
        else:
            bx, bwid = MX + 108, 62
            menu.append(f'<rect x="{bx}" y="{y - 7}" width="{bwid}" height="7" fill="none" stroke="{hex_(TEAL)}" stroke-opacity=".6"/>'
                        f'<rect class="sl sl{i}" x="{bx + 1.5}" y="{y - 5.5}" width="{bwid - 3}" height="4" fill="url(#sld)"/>')
    sel_y = [MY + 40 + i * RH - 11 for i in range(len(items))]
    seg = 100 / len(items)
    sel_keys = " ".join(f"{f1(i * seg + (2.5 if i else 0))}%, {f1(min((i + 1) * seg, 97.5))}% {{ transform: translateY({sel_y[i]}px) }}" for i in range(len(items)))
    chg = [i * seg + 8 for i in range(len(items))]   # when each row changes

    def od(i):
        t = chg[i]
        return (f".od{i} {{ animation: od{i} {T}s cubic-bezier(.5,0,.2,1) infinite }}"
                f"@keyframes od{i} {{ 0%, {f1(t)}% {{ transform: translateY(0) }} {f1(t + 2.5)}%, 96% {{ transform: translateY(-13px) }} 99.5%, 100% {{ transform: translateY(0) }} }}"
                f".ar{i} {{ animation: ar{i} {T}s steps(1) infinite }}"
                f"@keyframes ar{i} {{ 0%, {f1(t - .5)}% {{ opacity: .35 }} {f1(t - .5)}% {{ opacity: 1 }} {f1(t + 3)}%, 100% {{ opacity: .35 }} }}")

    def sl(i, v0, v1):
        t = chg[i] - 4
        return (f".sl{i} {{ transform-box: fill-box; transform-origin: 0 50%; animation: sl{i} {T}s {SINE} infinite }}"
                f"@keyframes sl{i} {{ 0%, {f1(t)}% {{ transform: scaleX({v0}) }} {f1(t + 9)}%, 95% {{ transform: scaleX({v1}) }} 100% {{ transform: scaleX({v0}) }} }}")

    # the character rebuilds (a short glitch) each time a value changes
    def burst(t):
        return (f"{f1(t - .01)}% {{ opacity: 0 }} {f1(t)}% {{ opacity: 1; transform: translateX(9px) }} {f1(t + .9)}% {{ transform: translateX(-6px) }} "
                f"{f1(t + 1.8)}% {{ transform: translateX(4px) }} {f1(t + 2.6)}% {{ opacity: 0; transform: translateX(0) }}")
    css = f"""
    .bg {{ animation: bg 46s {SINE} infinite alternate }}
    @keyframes bg {{ to {{ transform: translate(-{f1((bw - cols) * CELL)}px, -{f1((bh - rows) * CELL)}px) }} }}
    .fl {{ animation: fl 6s {SINE} infinite alternate }}
    @keyframes fl {{ to {{ transform: translateY(-4px) }} }}
    .gl1, .gl2 {{ opacity: 0; animation: {T}s steps(1) infinite }}
    .gl1 {{ animation-name: gl1 }} .gl2 {{ animation-name: gl2 }}
    @keyframes gl1 {{ 0% {{ opacity: 0 }} {burst(chg[0])} {burst(chg[2])} {burst(chg[4])} 100% {{ opacity: 0 }} }}
    @keyframes gl2 {{ 0% {{ opacity: 0 }} {burst(chg[1] + .4)} {burst(chg[3])} 100% {{ opacity: 0 }} }}
    .band {{ animation: band {T}s cubic-bezier(.45,0,.55,1) infinite }}
    @keyframes band {{ 0%, 52% {{ transform: translateY(-150px) }} 84%, 100% {{ transform: translateY({H + 10}px) }} }}
    .mn {{ font: 400 10px {MONO} }}
    .mh {{ font: 700 9px {MONO}; letter-spacing: 1.6px }}
    .sel {{ animation: sel {T}s cubic-bezier(.6,0,.2,1) infinite }}
    @keyframes sel {{ {sel_keys} 100% {{ transform: translateY({sel_y[0]}px) }} }}
    .cur {{ animation: cur 1s steps(1) infinite }}
    @keyframes cur {{ 50% {{ opacity: 0 }} }}
    {"".join(od(i) for i, it in enumerate(items) if isinstance(it[1], str))}
    {"".join(sl(i, it[1], it[2]) for i, it in enumerate(items) if not isinstance(it[1], str))}
    """
    defs = f"""
    <clipPath id="b1"><rect x="{sx}" y="96" width="{W - sx}" height="14"/></clipPath>
    <clipPath id="b2"><rect x="{sx}" y="171" width="{W - sx}" height="9"/></clipPath>
    <linearGradient id="wg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".86" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <mask id="wm" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect class="band" x="{sx}" y="0" width="{W - sx}" height="140" fill="url(#wg)"/></mask>
    <pattern id="dl" width="6" height="3" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{hex_(PINK)}"/></pattern>
    <pattern id="sld" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{hex_(PINK)}"/></pattern>
    {"".join(clips)}"""
    body = f"""
    <g class="bg">{layer(bg)}</g>
    <g class="fl">
      {layer(subj, sx, 0, ident="face")}
      <g clip-path="url(#b1)"><use href="#face" class="gl1"/></g>
      <g clip-path="url(#b2)"><use href="#face" class="gl2"/></g>
      <g mask="url(#wm)">{layer(wire, sx, 0)}</g>
      <g class="band"><rect x="{sx}" y="138" width="{W - sx}" height="2" fill="url(#dl)" opacity=".8"/></g>
    </g>
    <g class="mn">
      <rect x="{MX}" y="{MY}" width="{MW}" height="{40 + len(items) * RH - 4}" fill="{hex_(NAVY)}" fill-opacity=".9" stroke="{hex_(PINK)}" stroke-opacity=".55"/>
      <rect x="{MX + 3}" y="{MY + 3}" width="{MW - 6}" height="{40 + len(items) * RH - 10}" fill="none" stroke="{hex_(PINK)}" stroke-opacity=".18"/>
      <text class="mh" x="{MX + 12}" y="{MY + 19}" fill="{hex_(PINK)}">CREATE · CHARACTER</text>
      <rect class="cur" x="{MX + 12}" y="{MY + 24}" width="6" height="2" fill="{hex_(PINK)}"/>
      <g class="sel"><rect x="{MX + 5}" y="0" width="{MW - 10}" height="15" fill="{hex_(CRIM)}" fill-opacity=".38"/>
        <rect x="{MX + 5}" y="0" width="2" height="15" fill="{hex_(PINK)}"/></g>
      {"".join(menu)}
    </g>"""
    return poster(W, H, hex_(NAVY), body, css, defs,
                  "PS2CC. A PS2-era character creator for Unity: its menu steps through head, hair, jacket, skin and build while one "
                  "of its characters, lit by a flashlight, rebuilds as a dithered print and a wireframe pass shows the low-poly mesh.",
                  "PS2CC", "characters from another era.", "TRIS 12K · UNITY", hex_(PINK))


def card_shortcircuit():
    """
    One intraday session, the way the engine reads it: a stock runs far above
    VWAP (extension), rejects at the high, volume dries up (decay), and only a
    break of the trigger arms a short. Then the four proofs the engine needs
    before it will trade: setup, fill, stop, state.
    """
    from PIL import Image, ImageDraw
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    BLACK, GRID, DRED, RED, HOT, BLUE = (7, 4, 10), (44, 8, 18), (112, 14, 28), (222, 34, 50), (252, 220, 222), (96, 140, 240)
    T = 14
    # the session, in percent above the previous close
    C = [2.6, 3.9, 3.4, 4.8, 5.9, 5.3, 6.9, 8.0, 7.4, 8.9, 10.3, 11.8, 13.4, 15.6, 14.0, 14.8, 13.8, 14.3, 12.6,
         11.9, 12.3, 11.2, 10.5, 10.9, 9.8, 9.3, 9.6, 8.7, 8.2, 8.5, 7.8]
    V = [9, 6, 5, 6, 7, 5, 8, 9, 6, 9, 11, 12, 14, 16, 13, 8, 6, 5, 10, 7, 5, 6, 5, 4, 5, 4, 3, 4, 3, 3, 3]
    n = len(C)
    rng = random.Random(11)
    O, Hi, Lo = [], [], []
    for i, c in enumerate(C):
        o = 1.8 if i == 0 else C[i - 1] + rng.uniform(-.15, .15)
        O.append(o)
        Hi.append(max(o, c) + rng.uniform(.15, .45))
        Lo.append(min(o, c) - rng.uniform(.15, .4))
    O[14], Hi[14], Lo[14] = 15.4, 17.6, 13.5       # the rejection: a long upper wick
    Hi[13], Lo[16] = 16.0, 13.6
    TRIG, STOP = 13.5, 18.1
    PTOP, PBOT, R0, R1 = 18.6, 0.0, 10, 72          # price range onto rows

    def row(p):
        return R0 + (PTOP - p) / (PTOP - PBOT) * (R1 - R0)

    X0 = 8                                          # first candle column
    cx = [X0 + 4 * i for i in range(n)]             # candle body columns cx..cx+2
    tp = [(h + l + c) / 3 for h, l, c in zip(Hi, Lo, C)]
    cv = np.cumsum(V)
    vwap = np.cumsum(np.array(tp) * V) / cv
    sd = np.sqrt(np.cumsum(V * (np.array(tp) - vwap) ** 2) / cv)

    lv = np.zeros((rows, cols), int)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    # how stretched every cell is: shaded from one sigma above VWAP upward
    colx = np.clip((np.arange(cols) - X0 - 1.5) / 4, 0, n - 1)
    vw_c = np.interp(colx, np.arange(n), vwap)
    sd_c = np.maximum(np.interp(colx, np.arange(n), sd), .6)
    price = PTOP - (yy - R0) / (R1 - R0) * (PTOP - PBOT)
    z = (price - vw_c[None, :]) / sd_c[None, :]
    fade = np.clip((X0 + 4 * 21 - xx) / 16, 0, 1)   # the stretch eases once the move breaks
    stretch = np.clip((z - 1) / 1.4, 0, 1) * np.clip((4.2 - z) / 1.2, 0, 1) * .55 * fade * (xx >= X0) * (xx < X0 + 4 * n) * (yy >= R0 - 2) * (yy <= R1)
    lv[dither(stretch, 2) == 1] = 2
    # +2 sigma as a dotted rule, VWAP as a solid one
    for c in range(X0, X0 + 4 * n - 1):
        r2 = int(round(row(vw_c[c] + 2 * sd_c[c])))
        if R0 <= r2 <= R1 and c % 2 == 0:
            lv[r2, c] = 2
        lv[int(round(row(vw_c[c]))), c] = 5
    # candles: up candles hollow, down candles solid
    for i in range(n):
        x = cx[i]
        up = C[i] >= O[i]
        ink = 4 if up else 3
        rh, rl = int(round(row(Hi[i]))), int(round(row(Lo[i])))
        rt, rb = sorted((int(round(row(O[i]))), int(round(row(C[i])))))
        rb = max(rb, rt + 1)
        lv[rh:rl + 1, x + 1] = ink
        lv[rt:rb + 1, x:x + 3] = ink
        if up and rb - rt >= 2:
            lv[rt + 1:rb, x + 1] = 0
    # volume, under the candles
    VB, VH = 84, 8
    for i in range(n):
        top = VB - max(1, int(round(V[i] / max(V) * VH)))
        lv[top:VB, cx[i]:cx[i] + 3] = 2
        lv[top, cx[i]:cx[i] + 3] = 3
    chart = dots(lv, {2: DRED, 3: RED, 4: HOT, 5: BLUE})
    # the paper: a sparse grid of dim dots, always there
    gl = np.zeros((rows, cols), int)
    gl[R0 - 2:VB + 1:6, X0:X0 + 4 * n - 1:2] = 1
    gl[R0 - 2:VB + 1:2, X0:X0 + 4 * n - 1:12] = 1
    paper = dots(gl, {1: GRID})

    # the spark at the high, where the move shorts out
    k, sz = 6, 26
    im = Image.new("L", (sz * k, sz * k), 0)
    dr = ImageDraw.Draw(im)
    m = sz * k / 2
    for _ in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r0, r1 = rng.uniform(1.5, 3) * k, rng.uniform(5, 12.5) * k
        dr.line((m + r0 * math.cos(a), m + r0 * math.sin(a), m + r1 * math.cos(a), m + r1 * math.sin(a)),
                fill=rng.randint(140, 255), width=rng.choice([3, 4, 6]))
    dr.ellipse((m - 1.6 * k, m - 1.6 * k, m + 1.6 * k, m + 1.6 * k), fill=255)
    sp = np.asarray(im.resize((sz, sz), Image.LANCZOS), float) / 255
    spark = dots(dither(sp * 1.1, 3), {1: RED, 2: HOT})

    # time: the cursor reads the session from 4% to 62% of the loop
    xs, xe = X0 * CELL, (X0 + 4 * n) * CELL

    def at(col):  # percent of the loop when the cursor reaches a column
        return 4 + (col * CELL - xs) / (xe - xs) * 58

    def pc(v):
        return f"{v:.2f}%"

    def px(c):
        return c * CELL

    def py(r):
        return (r + .5) * CELL

    t13, t14, t17, t18 = at(cx[13] + 3), at(cx[14] + 1.5), at(cx[17] + 3), at(cx[18] + 1.5)
    hit = next(i for i in range(19, n) if Lo[i] <= vwap[i])     # where the short reaches its target
    tT = at(cx[hit] + 1.5)
    keys = [f"0% {{ transform: translateY({f1(py(row(O[0])))}px) }}", f"4% {{ transform: translateY({f1(py(row(O[0])))}px) }}"]
    keys += [f"{pc(at(cx[i] + 3))} {{ transform: translateY({f1(py(row(C[i])))}px) }}" for i in range(n)]
    keys.append(f"100% {{ transform: translateY({f1(py(row(C[-1])))}px) }}")
    spx, spy = px(cx[14] + 1.5), py(row(Hi[14]))

    def show(name, t0, hold=88):  # appear at t0, stay until the session fades
        return (f"@keyframes {name} {{ 0%, {pc(t0)} {{ opacity: 0 }} {pc(t0 + .6)}, {hold}% {{ opacity: 1 }} "
                f"{hold + 6}%, 100% {{ opacity: 0 }} }}\n    .{name} {{ animation: {name} {T}s linear infinite; opacity: 0 }}")

    proofs = [("setup", t18), ("fill", t18 + 3), ("stop", t18 + 6), ("state", t18 + 9)]
    css = f"""
    .tk {{ font: 400 8px {MONO} }}
    .tb {{ font: 700 8px {MONO}; letter-spacing: .6px }}
    .rev {{ animation: rev {T}s linear infinite }}
    @keyframes rev {{ 0%, 4% {{ transform: translateX({xs}px) }} 62%, 100% {{ transform: translateX({xe}px) }} }}
    .sess {{ animation: sess {T}s linear infinite }}
    @keyframes sess {{ 0%, 90% {{ opacity: 1 }} 96%, 99.9% {{ opacity: 0 }} 100% {{ opacity: 1 }} }}
    .yy {{ animation: yy {T}s linear infinite }}
    @keyframes yy {{ {" ".join(keys)} }}
    .spark {{ transform-origin: {f1(spx)}px {f1(spy)}px; animation: spark {T}s cubic-bezier(.2,.7,.3,1) infinite; opacity: 0 }}
    @keyframes spark {{ 0%, {pc(t14 - .2)} {{ opacity: 0; transform: scale(.2) rotate(0deg) }} {pc(t14)} {{ opacity: 1 }}
      {pc(t14 + 6)} {{ opacity: 0; transform: scale(1.35) rotate(25deg) }} 100% {{ opacity: 0; transform: scale(1.35) rotate(25deg) }} }}
    .live {{ animation: live 1.2s {SINE} infinite alternate }}
    @keyframes live {{ from {{ opacity: .2 }} to {{ opacity: 1 }} }}
    .ping {{ transform-box: fill-box; transform-origin: 50% 50%; animation: ping {T}s ease-out infinite; opacity: 0 }}
    @keyframes ping {{ 0%, {pc(t18)} {{ opacity: 0; transform: scale(.4) }} {pc(t18 + .3)} {{ opacity: 1 }} {pc(t18 + 7)}, 100% {{ opacity: 0; transform: scale(3) }} }}
    .ping2 {{ transform-box: fill-box; transform-origin: 50% 50%; animation: ping2 {T}s ease-out infinite; opacity: 0 }}
    @keyframes ping2 {{ 0%, {pc(tT)} {{ opacity: 0; transform: scale(.4) }} {pc(tT + .3)} {{ opacity: 1 }} {pc(tT + 7)}, 100% {{ opacity: 0; transform: scale(3) }} }}
    {show("a1", t13)}
    {show("a2", t14 + 1)}
    {show("a3", t17)}
    {show("a4", t18)}
    {show("a5", t18 + 2)}
    {show("a6", tT)}
    {"".join(show(f"p{j}", t) for j, (_, t) in enumerate(proofs))}
    """
    # annotations
    xm = px(cx[13]) - 1.5
    ya, yb = py(row(vwap[13])), py(row(Hi[13]))
    ytr, yst = py(row(TRIG)), py(row(STOP))
    vb_top = py(VB - int(round(V[13] / max(V) * VH))) - 3
    proof_svg = []
    for j, (name, _) in enumerate(proofs):
        bx, by = 270 + (j % 2) * 62, 259 + (j // 2) * 16
        proof_svg.append(f'<rect x="{bx}" y="{by}" width="8" height="8" fill="none" stroke="{hex_(DRED)}"/>'
                         f'<g class="p{j}"><rect x="{bx + 2}" y="{by + 2}" width="4" height="4" fill="{hex_(HOT)}"/></g>'
                         f'<text class="tk" x="{bx + 13}" y="{by + 7.5}" fill="{hex_(RED)}">{name}</text>')
    body = f"""
    {layer(paper)}
    <g class="sess">
      <g clip-path="url(#read)">{layer(chart)}</g>
      <g class="spark">{layer(spark, spx - sz * CELL / 2, spy - sz * CELL / 2)}</g>
      <g class="a1"><line x1="{f1(xm)}" x2="{f1(xm)}" y1="{f1(ya)}" y2="{f1(yb)}" stroke="{hex_(HOT)}" stroke-dasharray="1 2"/>
        <rect x="{f1(xm - 2)}" y="{f1(yb - 1)}" width="4" height="1" fill="{hex_(HOT)}"/><rect x="{f1(xm - 2)}" y="{f1(ya)}" width="4" height="1" fill="{hex_(HOT)}"/>
        <text class="tk" x="{f1(xm - 5)}" y="{f1(yb + 5)}" text-anchor="end" fill="{hex_(HOT)}">extension</text></g>
      <g class="a2"><text class="tk" x="{f1(spx + 10)}" y="{f1(spy + 10)}" fill="{hex_(HOT)}">rejection</text></g>
      <g class="a3"><line x1="{f1(px(cx[13]) + 1.5)}" y1="{f1(vb_top)}" x2="{f1(px(cx[17]) + 7.5)}" y2="{f1(py(VB - int(round(V[17] / max(V) * VH))) - 3)}" stroke="{hex_(HOT)}" stroke-dasharray="1 2"/>
        <text class="tk" x="{f1(px(cx[15]) + 4)}" y="{f1(vb_top - 6)}" text-anchor="middle" fill="{hex_(HOT)}">decay</text></g>
      <g class="a4"><line x1="{f1(px(cx[14]))}" x2="{W}" y1="{f1(ytr)}" y2="{f1(ytr)}" stroke="{hex_(HOT)}" stroke-dasharray="3 3" opacity=".8"/>
        <text class="tk" x="{W - 8}" y="{f1(ytr - 5)}" text-anchor="end" fill="{hex_(HOT)}">trigger break, short</text>
        <circle class="ping" cx="{f1(px(cx[18]) + 4.5)}" cy="{f1(ytr)}" r="5" fill="none" stroke="{hex_(HOT)}" stroke-width="1.2"/></g>
      <g class="a6"><circle class="ping2" cx="{f1(px(cx[hit]) + 4.5)}" cy="{f1(py(row(vwap[hit])))}" r="5" fill="none" stroke="{hex_(BLUE)}" stroke-width="1.2"/>
        <text class="tk" x="{f1(px(cx[hit]) - 6)}" y="{f1(py(row(vwap[hit])) + 15)}" text-anchor="end" fill="{hex_(BLUE)}">target, vwap</text></g>
      <g class="a5"><line x1="{f1(px(cx[18]))}" x2="{W}" y1="{f1(yst)}" y2="{f1(yst)}" stroke="{hex_(RED)}" stroke-width="1.5"/>
        <text class="tk" x="{W - 8}" y="{f1(yst + 11)}" text-anchor="end" fill="{hex_(RED)}">stop, held at the broker</text></g>
      <g class="rev"><line x1="0" x2="0" y1="{R0 * CELL - 6}" y2="{VB * CELL}" stroke="{hex_(HOT)}" stroke-opacity=".35" stroke-dasharray="1 2"/>
        <g class="yy"><line x1="0" x2="{W}" y1="0" y2="0" stroke="{hex_(RED)}" stroke-opacity=".5" stroke-dasharray="1 3"/>
          <rect x="-2.5" y="-2.5" width="5" height="5" fill="{hex_(HOT)}"/></g></g>
    </g>
    <g class="tk">
      <rect class="live" x="16" y="15.5" width="5" height="5" fill="{hex_(RED)}"/>
      <text x="26" y="21.5" fill="{hex_(RED)}" opacity=".85">1 of 2,400 symbols</text>
      {"".join(proof_svg)}
    </g>"""
    defs = f'<clipPath id="read"><rect class="rev" x="-{W}" y="0" width="{W}" height="{H}"/></clipPath>'
    return poster(W, H, hex_(BLACK), body, css, defs,
                  "ShortCircuit. A live trading engine, reading one session: a stock stretches far above VWAP, rejects at the high, "
                  "volume decays, and only the trigger break arms a short, then setup, fill, stop and state are each proved.",
                  "ShortCircuit", "proves it, or it doesn't trade.", "NSE · LIVE", hex_(RED))


def card_realdust():
    """
    The attic from the RealDust renders, at night under one lamp. The Age
    control steps from new through weeks, months and years to abandoned, and
    dust settles on every face that looks up: shelf, table, box, sill, chair,
    and the floor along the walls.
    """
    from PIL import Image, ImageDraw
    from scipy import ndimage
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NAVY, DEEP, PERI, LIGHT, CORAL, PEACH = (7, 11, 30), (52, 62, 150), (96, 112, 228), (206, 212, 250), (230, 98, 106), (250, 196, 184)
    T = 14
    im = Image.open(ROOT / "art" / "realdust_attic.jpg").convert("L")
    iw, ih = im.size
    ch = iw * rows / cols
    top = (ih - ch) / 2
    aw, ah = int(cols * 1.06), int(rows * 1.06)
    im = im.crop((0, top, iw, top + ch)).resize((aw, ah), Image.LANCZOS)
    a = np.asarray(im, float) / 255
    # grade it down to night: only what the lamp touches stays bright, and every edge keeps a line
    yy, xx = np.mgrid[0:ah, 0:aw].astype(float)
    lx, ly = aw * .615, ah * .2
    cone = np.clip(1 - np.abs(xx - lx) / (10 + (yy - ly).clip(0) * .78), 0, 1) ** 1.3 * (yy > ly)
    lamp = np.exp(-((xx - lx) ** 2 + ((yy - ly) * 1.6) ** 2) / 40)
    sm = ndimage.gaussian_filter(a, .6)
    edges = np.hypot(ndimage.sobel(sm, 0), ndimage.sobel(sm, 1))
    edges = np.clip((edges - .1) * 2.4, 0, 1)
    L = a ** 5 * .3 + cone * .72 * a ** 1.3 + lamp * .95
    L = np.maximum(L, edges * (.36 + .45 * cone))
    art = dots(dither(np.clip(L, 0, 1), 4), {1: DEEP, 2: PERI, 3: LIGHT})

    # where dust settles: the faces that look up, traced from the render
    def to_cells(pts):
        return [(x * aw / iw, (y - top) * ah / ch) for x, y in pts]

    surfaces = [
        ([(200, 330), (376, 299), (384, 306), (206, 338)], .9),     # top of the shelf
        ([(272, 400), (380, 381), (386, 392), (276, 412)], .7),     # shelf boards
        ([(276, 478), (382, 452), (388, 462), (280, 490)], .7),
        ([(552, 404), (600, 364), (836, 386), (832, 426)], .75),    # table
        ([(630, 330), (707, 330), (708, 346), (630, 347)], .95),    # box lid
        ([(628, 263), (816, 266), (818, 279), (630, 276)], .95),    # window sill
        ([(828, 565), (1003, 560), (1036, 645), (830, 655)], .6),   # chair seat
        ([(0, 640), (400, 455), (560, 400), (1040, 400), (1200, 520), (1200, 675), (0, 675)], .07),  # floor
    ]
    mk = Image.new("L", (aw, ah), 0)
    dm = ImageDraw.Draw(mk)
    for poly, dens in surfaces:
        dm.polygon(to_cells(poly), fill=int(255 * dens))
    dens = np.asarray(mk, float) / 255
    # more at the foot of the walls, where nothing sweeps it
    dens += (np.asarray(mk) > 0) * (dens < .2) * np.clip(1 - np.abs(yy - (ah * .66 - (xx - aw * .5) * .12)) / 6, 0, 1) * .3
    rnd = np.random.default_rng(12).random((ah, aw))
    stages = []
    NS = 4
    for k in range(NS):  # one coat per age, each laid down in turn
        lv = np.where((rnd >= dens * .6 * k / NS) & (rnd < dens * .6 * (k + 1) / NS), 1 + (k == NS - 1), 0)
        stages.append(dots(lv, {1: PEACH, 2: CORAL}))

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
    # the age control
    AX, AY, BW = 16, 14, 110
    years = ["new", "weeks", "months", "years", "abandoned"]
    t0, t1 = 8, 72
    steps = [t0 + (t1 - t0) * j / (len(years) - 1) for j in range(len(years))]
    od = " ".join(f"{f1(t)}%, {f1(steps[j + 1] - 3 if j + 1 < len(steps) else 90)}% {{ transform: translateY(-{j * 12}px) }}" for j, t in enumerate(steps))
    yrs = "".join(f'<text x="{AX + BW + 40}" y="{AY + 13 + j * 12}" fill="{hex_(LIGHT)}">{y}</text>' for j, y in enumerate(years))
    stage_css = "".join(
        f".st{k} {{ animation: st{k} {T}s linear infinite }}"
        f"@keyframes st{k} {{ 0%, {f1(steps[k] + 1)}% {{ opacity: 0 }} {f1(steps[k + 1])}%, 90% {{ opacity: 1 }} 96%, 100% {{ opacity: 0 }} }}"
        for k in range(NS))
    css = f"""
    .push {{ transform-origin: {f1(lx * CELL)}px {f1(ly * CELL)}px; animation: push 26s {SINE} infinite alternate }}
    @keyframes push {{ from {{ transform: translate(-8px, -6px) scale(1) }} to {{ transform: translate(-8px, -6px) scale(1.04) }} }}
    .mo {{ animation-name: drift, tw; animation-timing-function: {SINE}; animation-iteration-count: infinite; animation-direction: alternate }}
    @keyframes drift {{ to {{ transform: translate(var(--dx), var(--dy)) }} }}
    @keyframes tw {{ from {{ opacity: .1 }} to {{ opacity: 1 }} }}
    .lampf {{ animation: lampf 7s steps(1) infinite }}
    @keyframes lampf {{ 0%, 70% {{ opacity: 0 }} 71% {{ opacity: .5 }} 72% {{ opacity: 0 }} 74% {{ opacity: .3 }} 75%, 100% {{ opacity: 0 }} }}
    {stage_css}
    .age {{ font: 400 9.5px {MONO} }}
    .fill {{ transform-box: fill-box; transform-origin: 0 50%; animation: fill {T}s linear infinite }}
    @keyframes fill {{ 0%, {t0}% {{ transform: scaleX(0) }} {t1}%, 90% {{ transform: scaleX(1) }} 97%, 100% {{ transform: scaleX(0) }} }}
    .od {{ animation: od {T}s cubic-bezier(.5,0,.2,1) infinite }}
    @keyframes od {{ 0% {{ transform: translateY(0) }} {od} 96%, 100% {{ transform: translateY(0) }} }}
    """
    defs = f"""<clipPath id="yr"><rect x="{AX + BW + 36}" y="{AY + 3}" width="70" height="13"/></clipPath>
    <pattern id="dz" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{hex_(CORAL)}"/></pattern>"""
    body = f"""
    <g class="push">{layer(art)}{"".join(f'<g class="st{k}">{layer(s)}</g>' for k, s in enumerate(stages))}</g>
    <rect class="lampf" width="{W}" height="{H}" fill="{hex_(NAVY)}"/>
    {"".join(motes)}
    <g class="age">
      <rect x="{AX - 6}" y="{AY - 4}" width="{BW + 112}" height="24" fill="{hex_(NAVY)}" opacity=".85"/>
      <text x="{AX}" y="{AY + 13}" fill="{hex_(LIGHT)}" letter-spacing="1.2">AGE</text>
      <rect x="{AX + 30}" y="{AY + 5}" width="{BW}" height="9" fill="none" stroke="{hex_(PERI)}"/>
      <rect class="fill" x="{AX + 32}" y="{AY + 7}" width="{BW - 4}" height="5" fill="url(#dz)"/>
      <g clip-path="url(#yr)"><g class="od">{yrs}</g></g>
    </g>"""
    return poster(W, H, hex_(NAVY), body, css, defs,
                  "RealDust. Dust for Blender: an attic from the RealDust renders, at night under one lamp, as a dithered print. "
                  "The Age control steps from new to abandoned and dust settles on the shelf, table, box, sill, chair and floor.",
                  "RealDust", "time, settled.", "DUSTINESS · AGE", hex_(LIGHT))


def card_realworn():
    """
    A wall in three layers, paint over primer over brick. A brush wears
    through them, leaving a chipped purple primer rim around the brick, then the
    wear is wiped and it starts again.
    """
    from PIL import Image, ImageDraw
    from scipy import ndimage
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    GROUND, SAND, MINT, PURPLE, PALE, TEAL, LILAC = (27, 27, 31), (199, 180, 138), (159, 199, 184), (124, 62, 240), (214, 236, 226), (52, 88, 86), (176, 140, 255)
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    # the brick: courses, mortar, chips and a few cracks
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
    # the primer: a purple coat, so it shows as a rim where the paint chips
    pnoise = ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 1.5)
    full = np.ones((rows, cols), bool)  # opaque between dots, so nothing under a coat bleeds through it
    primer = dots(np.where(pnoise > -.6, 1, 2), {1: PURPLE, 2: LILAC}, solid=full, solid_ink=GROUND)
    # the paint: mint over deep teal, with drips from the top and grime at the foot
    drip = np.zeros((rows, cols))
    for _ in range(26):
        c = int(rng.integers(0, cols))
        ln = int(rng.integers(8, rows * .7))
        drip[:ln, c] += np.linspace(1, .2, ln)
    drip = ndimage.gaussian_filter1d(drip, .6, axis=1)
    pl = .5 + ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 3) * 1.1 - drip * .5 - (yy / rows) ** 2.5 * .4
    paint = dots(dither(np.clip(pl, 0, 1), 3) + 1, {1: TEAL, 2: MINT, 3: PALE}, solid=full, solid_ink=GROUND)
    # the wear: one ragged field, cut at two depths, so primer shows as a rim
    hx, hy = cols * .55, rows * .47
    rad = np.hypot((xx - hx) / 1.15, yy - hy) / (rows * .55)
    edge = rad + ndimage.gaussian_filter(rng.normal(0, 1, (rows, cols)), 3) * .22

    def hole(cut):
        lv = dither(np.clip((cut - edge) * 5 + .5, 0, 1), 2)
        m = np.asarray(dots(lv, {1: (0, 0, 0)})).copy()
        a = ndimage.binary_dilation(m[..., 3] > 0, iterations=SUPER)  # dots leave gaps; a mask must not
        m[a] = (0, 0, 0, 255)
        return Image.fromarray(m, "RGBA")

    to_primer, to_brick = hole(.6), hole(.47)
    cxp, cyp = hx * CELL, hy * CELL
    T = 11
    css = f"""
    .wear {{ transform-origin: {f1(cxp)}px {f1(cyp)}px; animation: wear {T}s cubic-bezier(.4,0,.2,1) infinite }}
    @keyframes wear {{
      0%, 10% {{ transform: scale(.04) }}
      56%, 80% {{ transform: scale(1) }}
      100% {{ transform: scale(.04) }}
    }}
    .brush {{ animation: brush {T}s {SINE} infinite }}
    @keyframes brush {{
      0%, 10% {{ transform: translate({f1(cxp)}px, {f1(cyp)}px); opacity: 0 }}
      14% {{ opacity: 1 }}
      27% {{ transform: translate({f1(cxp + 62)}px, {f1(cyp - 32)}px) }}
      41% {{ transform: translate({f1(cxp - 72)}px, {f1(cyp + 18)}px) }}
      56% {{ transform: translate({f1(cxp + 30)}px, {f1(cyp + 42)}px); opacity: 1 }}
      61%, 100% {{ opacity: 0; transform: translate({f1(cxp + 30)}px, {f1(cyp + 42)}px) }}
    }}
    .lg {{ font: 400 8.5px {MONO} }}
    .on1, .on2 {{ animation: {T}s linear infinite }}
    .on1 {{ animation-name: on1 }} .on2 {{ animation-name: on2 }}
    @keyframes on1 {{ 0%, 18% {{ opacity: .3 }} 22%, 84% {{ opacity: 1 }} 92%, 100% {{ opacity: .3 }} }}
    @keyframes on2 {{ 0%, 34% {{ opacity: .3 }} 38%, 80% {{ opacity: 1 }} 88%, 100% {{ opacity: .3 }} }}
    """
    defs = f"""
    <mask id="m1" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#fff"/><g class="wear">{layer(to_primer)}</g></mask>
    <mask id="m2" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect width="{W}" height="{H}" fill="#fff"/><g class="wear">{layer(to_brick)}</g></mask>"""
    legend = "".join(
        f'<g class="{cls}"><rect x="16" y="{y - 7}" width="7" height="7" fill="{hex_(c)}"/><text x="29" y="{y}" fill="{hex_(PALE)}">{t}</text></g>'
        for y, c, t, cls in ((22, MINT, "paint", ""), (35, PURPLE, "primer", "on1"), (48, SAND, "brick", "on2")))
    body = f"""
    {layer(brick)}
    <g mask="url(#m2)">{layer(primer)}</g>
    <g mask="url(#m1)">{layer(paint)}</g>
    <g class="brush"><rect x="-14" y="-14" width="28" height="28" fill="none" stroke="{hex_(PALE)}" stroke-width="1.5" stroke-dasharray="2 3"/>
      <rect x="-1.5" y="-1.5" width="3" height="3" fill="{hex_(PALE)}"/></g>
    <rect x="10" y="9" width="62" height="45" fill="{hex_(GROUND)}" opacity=".82"/>
    <g class="lg">{legend}</g>"""
    return poster(W, H, hex_(GROUND), body, css, defs,
                  "RealWorn. Paintable wear for Blender: a wall of paint over primer over brick, worn through by a brush, "
                  "leaving a chipped purple primer rim around the brick, as a dithered print.",
                  "RealWorn", "wear, painted on.", "LAYER · REVEAL", hex_(SAND))


def card_swayfield():
    """
    The Rolling Meadow preset at night: long soft grass leaning in a strong
    crosswind, bright gust streaks racing across it, crests that glow where
    the blades bend, wisps above the canopy, and the wind's direction gizmo.
    """
    from PIL import Image, ImageDraw
    W, H = 590, 300
    cols, rows = W // CELL, H // CELL
    NIGHT, DUSK, LAV, MINT, BRIGHT, DEEP = (8, 12, 22), (40, 52, 96), (184, 168, 240), (110, 190, 160), (214, 244, 226), (44, 92, 84)
    T = 6
    rng = random.Random(6)
    yy, xx = np.mgrid[0:rows, 0:cols].astype(float)
    sky = .28 * (yy / rows) ** 1.6
    mx, my, mr = cols * .8, rows * .24, 11
    d = np.hypot(xx - mx, yy - my)
    mz = np.sqrt(np.clip(1 - (d / mr) ** 2, 0, 1))
    moon = (d < mr) * np.clip(.35 + .65 * (mz * .6 - (xx - mx) / mr * .45 - (yy - my) / mr * .3), 0, 1)
    halo = np.exp(-((d - mr).clip(0) / 9) ** 2) * .35 * (d >= mr)
    hills = rows * .6 - 6 * np.sin(xx * .03 + 1) - 3 * np.sin(xx * .09)
    L_sky = np.where(yy > hills, .1, sky) + halo
    stars = np.random.default_rng(1).random((rows, cols)) < .012
    skylv = dither(L_sky, 2)
    skylv[stars & (yy < hills)] = 1
    mlv = dither(moon, 3) + 1
    skylv[d < mr] = mlv[d < mr]
    skyimg = dots(np.clip(skylv, 0, 3), {1: DUSK, 2: LAV, 3: BRIGHT})
    k = 5

    def field(y0, hmin, hmax, n, tone, lean):
        """Blades as tapered, bent strips, brighter toward the tip where the wind bends them."""
        im = Image.new("L", (cols * k, rows * k), 0)
        dr = ImageDraw.Draw(im)
        for _ in range(n):
            x0 = rng.uniform(-12, cols + 4) * k
            base = (y0 + rng.uniform(-2, 2)) * k
            hh = rng.uniform(hmin, hmax) * k
            ln = lean * rng.uniform(.3, 1.4) * hh
            w0 = rng.uniform(.8, 1.5) * k
            seg = 7
            pts = [(x0 + ln * (t / seg) ** 2, base - hh * (t / seg) * (1 - .25 * (t / seg) ** 2)) for t in range(seg + 1)]
            for t in range(seg):
                (ax, ay), (bx, by) = pts[t], pts[t + 1]
                wa, wb = w0 * (1 - t / seg), w0 * (1 - (t + 1) / seg)
                g = tone * (.35 + .65 * ((t + 1) / seg) ** 1.4) * rng.uniform(.85, 1)
                dr.polygon([(ax - wa, ay), (ax + wa, ay), (bx + wb, by), (bx - wb, by)], fill=int(255 * min(g, 1)))
        a = np.asarray(im.resize((cols, rows), Image.LANCZOS), float) / 255
        return a

    back = field(rows * .66, 4, 10, 260, .5, .45)
    mid = field(rows * .84, 9, 26, 170, .75, .55)
    front = field(rows + 3, 20, 64, 92, 1.0, .6)

    def ink(a, inks):
        return dots(dither(np.clip(a * 1.2, 0, 1), 3), inks)

    back_i = ink(back, {1: DEEP, 2: MINT})
    mid_i = ink(mid, {1: MINT, 2: BRIGHT})
    front_i = ink(front, {1: MINT, 2: BRIGHT})
    # the same blades, all lit, shown only where a gust passes
    mid_g = ink(mid, {1: BRIGHT, 2: (255, 255, 255)})
    front_g = ink(front, {1: BRIGHT, 2: (255, 255, 255)})
    wisps = "".join(
        f'<path class="wisp" d="M0 0 c 22 -4 44 3 70 -2" fill="none" stroke="{hex_(LAV)}" stroke-width="1.2" stroke-dasharray="1 3" '
        f'transform="translate(0 {rng.uniform(H * .38, H * .62):.0f})" style="animation-delay:-{rng.uniform(0, 5):.1f}s;animation-duration:{rng.choice([3.5, 4.5, 5.5])}s"/>'
        for _ in range(9))
    flies = "".join(f'<rect class="fly" x="{rng.uniform(30, W - 30):.0f}" y="{rng.uniform(H * .45, H * .8):.0f}" width="2" height="2" fill="{hex_(LAV)}" '
                    f'style="animation-delay:-{rng.uniform(0, 6):.1f}s"/>' for _ in range(10))
    css = f"""
    .sw1, .sw2, .sw3 {{ transform-box: fill-box; transform-origin: 50% 100% }}
    .sw1 {{ animation: sw 3.4s {SINE} infinite alternate; --a: 3deg }}
    .sw2 {{ animation: sw 2.6s {SINE} infinite alternate -.6s; --a: 5deg }}
    .sw3 {{ animation: sw 2.1s {SINE} infinite alternate -1.1s; --a: 8deg }}
    @keyframes sw {{ from {{ transform: skewX(calc(var(--a) * .1)) }} to {{ transform: skewX(calc(var(--a) * -1)) }} }}
    .gust {{ animation: gust {T}s cubic-bezier(.4,0,.7,1) infinite }}
    @keyframes gust {{ 0% {{ transform: translateX(-260px) }} 55%, 100% {{ transform: translateX({W + 40}px) }} }}
    .gust2 {{ animation-delay: -{T / 2}s }}
    .wisp {{ animation-name: wisp; animation-timing-function: linear; animation-iteration-count: infinite }}
    @keyframes wisp {{ 0% {{ translate: -50px 0; opacity: 0 }} 15% {{ opacity: .9 }} 80% {{ opacity: .6 }} 100% {{ translate: {W + 10}px -14px; opacity: 0 }} }}
    .fly {{ animation: fly 3s {SINE} infinite alternate }}
    @keyframes fly {{ from {{ opacity: .05; transform: translate(0, 0) }} to {{ opacity: 1; transform: translate(10px, -6px) }} }}
    .dir {{ transform-origin: 30px 30px; animation: dir 9s {SINE} infinite alternate }}
    @keyframes dir {{ from {{ transform: rotate(-16deg) }} to {{ transform: rotate(14deg) }} }}
    .lb {{ font: 400 9px {MONO} }}
    """
    band = (f'<linearGradient id="gb" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".7" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    defs = f"""{band}
    <mask id="gm" maskUnits="userSpaceOnUse" x="-100" y="0" width="{W + 200}" height="{H}">
      <rect class="gust" x="0" y="0" width="200" height="{H}" fill="url(#gb)"/>
      <rect class="gust gust2" x="0" y="0" width="140" height="{H}" fill="url(#gb)" opacity=".7"/>
    </mask>"""
    body = f"""
    {layer(skyimg)}
    <g class="sw1">{layer(back_i)}</g>
    {flies}
    <g class="sw2">{layer(mid_i)}<g mask="url(#gm)">{layer(mid_g)}</g></g>
    {wisps}
    <g class="sw3">{layer(front_i)}<g mask="url(#gm)">{layer(front_g)}</g></g>
    <g class="lb">
      <rect x="10" y="10" width="148" height="40" fill="{hex_(NIGHT)}" opacity=".82"/>
      <circle cx="30" cy="30" r="12" fill="none" stroke="{hex_(LAV)}" stroke-dasharray="2 2.4"/>
      <g class="dir"><line x1="22" y1="30" x2="38" y2="30" stroke="{hex_(BRIGHT)}" stroke-width="1.6"/>
        <path d="M38 30 l-5 -3.5 v7 z" fill="{hex_(BRIGHT)}"/></g>
      <text x="50" y="27" fill="{hex_(BRIGHT)}">crosswind</text>
      <text x="50" y="40" fill="{hex_(LAV)}">1,500 blades / m²</text>
    </g>"""
    return poster(W, H, hex_(NIGHT), body, css, defs,
                  "Swayfield. One-click animated grass for Blender: the Rolling Meadow preset at night, long grass leaning in a crosswind, "
                  "gust streaks racing across it, crests that glow where blades bend, and the wind direction gizmo, as a dithered print.",
                  "Swayfield", "wind you can direct.", "WIND · ROLLING MEADOW", hex_(BRIGHT))


def card_realindex():
    W, H = 400, 300
    cols, rows = W // CELL, H // CELL
    NAVY, INDIGO, PERI, WHITE, CORAL = (7, 10, 26), (52, 62, 160), (98, 114, 232), (222, 226, 255), (232, 100, 100)
    rad = 13
    slots = [(cols * x, rows * y) for y in (.26, .62) for x in (.2, .5, .8)]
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
    tags = "".join(f'<text x="{f1(x * CELL)}" y="{f1((y + rad + 6.5) * CELL)}" text-anchor="middle" fill="{hex_(PERI)}" opacity=".8">{t}</text>'
                   for (x, y), t in zip(slots, labels) if t)
    T = 8
    # the Asset Browser header, the way RealIndex reports a drop: converting, then up to date
    head = (f'<rect x="12" y="11" width="196" height="16" fill="{hex_(NAVY)}" opacity=".85"/>'
            f'<g class="h1"><text x="16" y="22" fill="{hex_(WHITE)}">RealIndex: 1 new, converting 1 of 1</text>'
            f'<rect x="16" y="26" width="178" height="2" fill="{hex_(INDIGO)}"/><rect class="bar" x="16" y="26" width="178" height="2" fill="{hex_(CORAL)}"/></g>'
            f'<g class="h2"><text x="16" y="22" fill="{hex_(PERI)}">RealIndex: up to date</text></g>')
    css = f"""
    .lbl {{ font: 400 8.5px {MONO} }}
    .drop {{ animation: drop {T}s linear infinite }}
    @keyframes drop {{
      0%, 30% {{ transform: translateY(-{f1(py + 40)}px); opacity: 0; animation-timing-function: cubic-bezier(.5,0,1,.5) }}
      31% {{ opacity: 1 }}
      44% {{ transform: translateY(0); animation-timing-function: cubic-bezier(0,.5,.5,1) }}
      49% {{ transform: translateY(-14px); animation-timing-function: cubic-bezier(.5,0,1,.5) }}
      54% {{ transform: translateY(0) }}
      88% {{ transform: translateY(0); opacity: 1 }}
      94%, 100% {{ transform: translateY(0); opacity: 0 }}
    }}
    .ring {{ transform-origin: {f1(px)}px {f1(py + rad * CELL)}px; animation: ring {T}s cubic-bezier(.2,.6,.4,1) infinite }}
    @keyframes ring {{ 0%, 43.9% {{ transform: scale(.3); opacity: 0 }} 44% {{ opacity: .9 }} 62%, 100% {{ transform: scale(2.4); opacity: 0 }} }}
    .tagn {{ animation: tagn {T}s steps(1) infinite }}
    @keyframes tagn {{ 0%, 54% {{ opacity: 0 }} 55%, 88% {{ opacity: .9 }} 94%, 100% {{ opacity: 0 }} }}
    .bar {{ transform-box: fill-box; transform-origin: 0 50%; animation: bar {T}s cubic-bezier(.3,0,.6,1) infinite }}
    @keyframes bar {{ 0%, 2% {{ transform: scaleX(0) }} 30%, 100% {{ transform: scaleX(1) }} }}
    .h1, .h2 {{ animation: {T}s steps(1) infinite }}
    .h1 {{ animation-name: h1 }} .h2 {{ animation-name: h2 }}
    @keyframes h1 {{ 0%, 44% {{ opacity: 1 }} 44.1%, 100% {{ opacity: 0 }} }}
    @keyframes h2 {{ 0%, 44% {{ opacity: 0 }} 44.1%, 100% {{ opacity: 1 }} }}
    """
    body = f"""
    {layer(lib)}
    <ellipse class="ring" cx="{f1(px)}" cy="{f1(py + rad * CELL)}" rx="{f1(rad * CELL)}" ry="{f1(rad * CELL * .22)}" fill="none" stroke="{hex_(CORAL)}" stroke-width="2" stroke-dasharray="2 3"/>
    <g class="drop">{layer(newball)}</g>
    <g class="lbl">{tags}<text class="tagn" x="{f1(px)}" y="{f1((ey + rad + 6.5) * CELL)}" text-anchor="middle" fill="{hex_(CORAL)}">plaster_2k</text>{head}</g>"""
    return poster(W, H, hex_(NAVY), body, css, "", "RealIndex. Drop a download in a folder and it shows up in Blender: the Asset Browser header reports it converting, "
                  "then a new material ball drops into its slot among the others, as a dithered print.",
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

SIGNS = {
    #            width, screen x, y, w, h, kind
    "portfolio": (236, 14, 34, 208, 84, "white"),
    "linkedin": (204, 16, 48, 172, 64, "blue"),
    "itch.io": (196, 14, 40, 168, 74, "red"),
    "email": (180, 14, 54, 152, 70, "green"),
}


def button(label, i=0):
    """
    A street sign for one link, hung from a steel beam that runs on through
    the next link's image, so the four read as one strip of signage at night:
    a white panel with the word sprayed on it, a blue LED board, a red striped
    screen, a green LED sign. Each is its own image so each stays its own link.
    """
    import billboard as bb
    import dotfont
    W, sx, sy, sw, sh, kind = SIGNS[label]
    H = 150
    rng = random.Random(30 + i)
    defs, body, css = [], [], []
    hd, hz = bb.haze(W, H)
    defs.append(hd)
    body.append(hz)
    td, ts = bb.towers(W, H, random.Random(40 + i), 0, "#163947", 120, 26, "#ffb27a", .22, 5, 7)
    defs.append(td + '<linearGradient id="fog" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a5866" stop-opacity=".2"/>'
                     '<stop offset="1" stop-color="#0d1117" stop-opacity=".95"/></linearGradient>')
    body.append(ts + f'<rect width="{W}" height="{H}" fill="url(#fog)" opacity=".75"/>')
    glow = {"white": "#e6fdff", "blue": "#4f7bff", "red": "#ff3b5c", "green": "#2ff08f"}[kind]
    gd, gs = bb.halo(sx + sw / 2, sy + sh / 2, sw * .9, sh * 1.1, glow, "gl", .3 if kind == "white" else .26)
    defs.append(gd)
    body.append(f'<g class="dim">{gs}</g>')
    # the beam, a cable sagging between the clamps at each edge, rods down to the case
    body.append(bb.cable(0, 20, W, 20, 16 + i * 5, 3))
    body.append(bb.beam(W, 8, 12))
    body.append(f'<rect x="-3" y="6" width="6" height="16" fill="#1c2a36"/><rect x="{W - 3}" y="6" width="6" height="16" fill="#1c2a36"/>')
    body.append(bb.rods(sx + 22, sx + sw - 22, 20, sy - 4))
    body.append(bb.bezel(sx - 4, sy - 4, sw + 8, sh + 8, 4))
    x0, y0, x1, y1 = sx, sy, sx + sw, sy + sh
    defs.append(f'<clipPath id="scr"><rect x="{x0}" y="{y0}" width="{sw}" height="{sh}"/></clipPath>')
    face = []
    txt = label.upper()
    if kind == "white":
        defs.append('<linearGradient id="wp" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/>'
                    '<stop offset=".5" stop-color="#cdf4ff"/><stop offset="1" stop-color="#effcff"/></linearGradient>'
                    '<filter id="mist" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1"/></filter>')
        defs.append(bb.columns("cols", x0, y0))
        face.append(f'<rect x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="url(#wp)"/>'
                    f'<rect x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="url(#cols)" opacity=".55"/>')
        size = 25
        _, tw = bb.spray_svg(txt, 0, 0, size, "#000", seed=9)
        sp, _ = bb.spray_svg(txt, x0 + (sw - tw) / 2 - 2, y0 + (sh - size) / 2 - 4, size, "#0b1218", seed=9, blur_id="mist")
        face.append(sp)
        face.append(bb.dead_columns(x0, y0, sw, sh, rng, 3))
        face.append(bb.crack(x1 - 26, y0 + 18, random.Random(3), 22, "#5c7c8a", .8))
    else:
        if kind == "blue":
            bg, off, ink, shadow = "#0a2380", "#1a3fc0", "#eef3ff", "#7fb0ff"
        elif kind == "red":
            bg, off, ink, shadow = "#e8304f", None, "#ffffff", "#5a0012"
        else:
            bg, off, ink, shadow = "#1fd67a", "#13a95e", "#ffffff", "#ff4fa0"
        face.append(f'<rect x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="{bg}"/>')
        if off:
            defs.append(bb.led_grid("led", x0, y0, off))
            face.append(f'<rect x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="url(#led)"/>')
        else:
            defs.append(bb.hstripes("hs", x0, y0, "#ff5a74", "#b30f2c", 3))
            face.append(f'<rect x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="url(#hs)" opacity=".85"/>')
        tw = dotfont.width(txt, 3)
        tx = x0 + round((sw - tw) / 6) * 3
        ty = y0 + (9 if kind != "green" else 12)
        face.append(f'<path d="{dotfont.dots(txt, tx + 1, ty + 1, 3, 2)}" fill="{shadow}" opacity=".8"/>'
                    f'<path class="tf" d="{dotfont.dots(txt, tx, ty, 3, 2)}" fill="{ink}"/>')
        sub = {"blue": "CONNECT", "red": "PLAY  GAMES  JAMS", "green": "SAY HI"}[kind]
        if kind == "green":
            st = dotfont.width(sub, 2)
            face.append(f'<path d="{dotfont.dots(sub, x0 + round((sw - st) / 4) * 2, ty + 30, 2, 2)}" fill="#04361e"/>')
        else:
            row = f"{sub}  ·  " * 6
            mw = len(f"{sub}  ·  ") * 6.6
            face.append(f'<rect x="{x0}" y="{y1 - 20}" width="{sw}" height="20" fill="#000" opacity=".35"/>'
                        f'<g class="mq"><text class="k" x="{x0 + 6}" y="{y1 - 6}" fill="{ink}">{esc(row)}</text></g>')
            css.append(f".mq {{ animation: mq {mw / 30:.1f}s linear infinite }} @keyframes mq {{ to {{ transform: translateX(-{mw:.1f}px) }} }}")
    defs.append('<linearGradient id="rf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                '<stop offset=".8" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                f'<clipPath id="gb"><rect x="{x0}" y="{y0 + sh * .45:.0f}" width="{sw}" height="7"/></clipPath>')
    body.append(f'<g clip-path="url(#scr)"><g id="face">{"".join(face)}</g>'
                f'<g class="gl"><use href="#face" clip-path="url(#gb)"/></g>'
                f'<rect class="ref" x="{x0}" y="{y0 - 40}" width="{sw}" height="40" fill="url(#rf)"/>'
                f'<rect class="flk" x="{x0}" y="{y0}" width="{sw}" height="{sh}" fill="#06141c"/></g>')
    # cables falling out of the case, out of frame
    body.append(bb.drop(sx + 18 + rng.uniform(0, 20), y1 + 4, rng.uniform(-14, 14), H - y1, 2.6, rng.uniform(-8, 8)))
    body.append(bb.drop(x1 - 30 - rng.uniform(0, 20), y1 + 4, rng.uniform(-14, 14), H - y1, 3.2, rng.uniform(-8, 8)))
    # rain
    rr = random.Random(5 + i)
    streaks = "".join(f'<path d="M{rr.uniform(0, 120):.0f} {rr.uniform(0, 120):.0f}l-1.4 {rr.uniform(9, 14):.0f}"/>' for _ in range(16))
    defs.append(f'<pattern id="r1" width="120" height="120" patternUnits="userSpaceOnUse"><g stroke="#cff6ff" stroke-width=".7" opacity=".3">{streaks}</g></pattern>')
    body.append(f'<rect class="rain" x="0" y="-120" width="{W}" height="{H + 120}" fill="url(#r1)"/>')
    t0 = 20 + i * 17   # each sign stutters at its own moment
    css.append(f"""
    .k {{ font: 700 9.5px {MONO}; letter-spacing: 1px }}
    .ref {{ animation: ref {3.6 + i * .5:.1f}s linear infinite }} @keyframes ref {{ to {{ transform: translateY({sh + 40}px) }} }}
    .flk {{ opacity: 0; animation: flk 6s steps(1) infinite }}
    @keyframes flk {{ 0%, {t0}% {{ opacity: 0 }} {t0 + 1}% {{ opacity: .45 }} {t0 + 2}% {{ opacity: 0 }} {t0 + 4}% {{ opacity: .28 }} {t0 + 5}%, 100% {{ opacity: 0 }} }}
    .dim {{ animation: dim 6s steps(1) infinite }}
    @keyframes dim {{ 0%, {t0}% {{ opacity: 1 }} {t0 + 1}% {{ opacity: .5 }} {t0 + 2}% {{ opacity: 1 }} {t0 + 4}% {{ opacity: .7 }} {t0 + 5}%, 100% {{ opacity: 1 }} }}
    .gl {{ opacity: 0; animation: gl 6s steps(1) infinite }}
    @keyframes gl {{ 0%, {t0}% {{ opacity: 0; transform: translateX(0) }} {t0 + 1}% {{ opacity: 1; transform: translateX(8px) }} {t0 + 2.5}% {{ transform: translateX(-5px) }} {t0 + 4}%, 100% {{ opacity: 0 }} }}
    .rain {{ animation: rain .9s linear infinite }} @keyframes rain {{ to {{ transform: translateY(120px) }} }}
    """)
    return svg(W, H, label, "".join(body), "".join(css), "".join(defs))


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
        "btn-linkedin.svg": button("linkedin", 1),
        "btn-itch.svg": button("itch.io", 2),
        "btn-email.svg": button("email", 3),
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
