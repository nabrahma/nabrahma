#!/usr/bin/env python3
"""
Generate assets/oss.svg from live GitHub data.

Runs in GitHub Actions on a schedule. Because the SVG is committed to this
repo and served from raw.githubusercontent.com, it can never fail to render
the way a third-party stats service can.

The card is a street at night: a white LED billboard with the numbers on it,
a dark sign with one dot for every merged pull request, coloured by the
project it landed in, and a crowd below looking up at them. Standard library
only (with billboard.py and dotfont.py beside it), so the workflow installs
nothing.

Usage:  python scripts/gen_oss_svg.py
Env:    GITHUB_TOKEN (optional but recommended, raises the API rate limit)
        GH_USER      (defaults to nabrahma)
"""

import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import billboard as bb  # noqa: E402
import dotfont  # noqa: E402

USER = os.environ.get("GH_USER", "nabrahma")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = "assets/oss.svg"

API = "https://api.github.com/search/issues?q="

MONO = 'ui-monospace, "JetBrains Mono", "Cascadia Code", "SF Mono", SFMono-Regular, Menlo, Consolas, monospace'
GROUND, DIMMER, DIM = "#080b1c", "#121834", "#252c5c"
TEXT, SOFT = "#e2e6ff", "#8a93c8"
INKS = ["#5566ff", "#ff4d5e", "#22c08a", "#ff5fc8", "#f0b429"]   # one per project, busiest first; they read on white and on dark


def query(q, retries=4):
    """Call the GitHub search API, backing off on secondary rate limits."""
    headers = {
        "User-Agent": f"{USER}-profile-stats",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(API + q, headers=headers)
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < retries - 1:
                time.sleep(15 * (attempt + 1))
                continue
            raise
    raise RuntimeError("unreachable")


def esc(s):
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def collect():
    # every merged PR, not just the first page, so the per-project counts add up
    items, page = [], 1
    while True:
        res = query(f"author:{USER}+is:pr+is:merged&per_page=100&page={page}")
        items += res["items"]
        if len(items) >= res["total_count"] or not res["items"] or page >= 10:
            break
        page += 1
        time.sleep(2)
    opened = query(f"author:{USER}+is:pr&per_page=1")
    time.sleep(2)
    issues = query(f"author:{USER}+is:issue&per_page=1")
    closed = query(f"author:{USER}+is:issue+is:closed&per_page=1")

    per_repo = {}
    for i in items:
        name = i["repository_url"].split("/repos/")[1]
        per_repo[name] = per_repo.get(name, 0) + 1
    ranked = sorted(per_repo.items(), key=lambda kv: (-kv[1], kv[0]))

    return {
        "merged": res["total_count"],
        "opened": opened["total_count"],
        "issues": issues["total_count"],
        "issues_closed": closed["total_count"],
        "repos": ranked,
    }


def build(d):
    """
    A street at night in the rain. A white LED billboard hangs from a steel
    beam with SHIP IT sprayed across it and the numbers on its face; a dark
    sign beside it shows one dot for every merged PR; a crowd of pixel
    characters below, seen from behind, looks up at them, lit by the screens.
    """
    W, H = 990, 440
    rng = random.Random(7)
    repos = d["repos"]
    total = sum(k for _, k in repos)
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y")
    INK, PALE, PINK = "#0b1218", "#9cc6d4", "#d42a66"
    css, defs, body = [], [], []

    # ---- the city behind
    hd, hz = bb.haze(W, H)
    defs.append(hd)
    body.append(hz)
    city = random.Random(3)
    for k, (col, ylo, yhi, wc, wo, cw, ch, fog) in enumerate((
            ("#163947", 150, 40, "#ffb27a", .22, 5, 7, .55),
            ("#0f2835", 220, 90, "#ff8f45", .55, 6, 8, .4),
            ("#0a1a24", 300, 200, "#ffad66", .3, 6, 8, 0))):
        td, tsvg = bb.towers(W, H, city, k, col, ylo, yhi, wc, wo, cw, ch)
        defs.append(td)
        body.append(tsvg)
        if fog:
            body.append(f'<rect width="{W}" height="{H}" fill="url(#fog)" opacity="{fog}"/>')
    defs.append('<linearGradient id="fog" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a5866" stop-opacity=".1"/>'
                '<stop offset=".6" stop-color="#1d4350" stop-opacity=".7"/><stop offset="1" stop-color="#0d1117" stop-opacity=".9"/></linearGradient>')
    defs.append('<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>'
                '<filter id="mist" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.4"/></filter>')
    for x, y, w, h, c in ((960, 150, 22, 60, "#ff4f9a"), (2, 200, 16, 46, "#3fffd2"), (700, 330, 30, 14, "#ff4f9a"), (440, 300, 40, 10, "#7fe8ff")):
        body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" opacity=".5" filter="url(#soft)"/>'
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" opacity=".35"/>')

    # ---- light the screens throw into the wet air
    g1, h1 = bb.halo(350, 170, 470, 260, "#dffbff", "lw", .3)
    g2, h2 = bb.halo(838, 180, 200, 220, "#ff4f9a", "lp", .22)
    defs += [g1, g2]
    body.append(f'<g class="dim">{h1}</g>{h2}')

    # ---- the beam and what hangs from it
    MX, MY, MW, MH = 22, 40, 660, 226          # main billboard case
    SX, SY, SW, SH = 724, 60, 228, 232         # side sign case
    body.append(bb.cable(0, 22, MX + 40, 22, 26))
    body.append(bb.cable(MX + MW - 50, 22, SX + 30, 22, 40, 4))
    body.append(bb.cable(SX + SW - 20, 22, W, 22, 30))
    body.append(bb.beam(W))
    body.append(bb.rods(MX + 60, MX + MW - 60, 22, MY))
    body.append(bb.rods(SX + 40, SX + SW - 40, 22, SY))

    # ---- the main billboard: a bright white panel
    body.append(bb.bezel(MX, MY, MW, MH, 6))
    x0, y0, x1, y1 = MX + 6, MY + 6, MX + MW - 6, MY + MH - 6
    sw_, sh_ = x1 - x0, y1 - y0
    defs.append(f'<linearGradient id="wp" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/>'
                f'<stop offset=".5" stop-color="#d3f6ff"/><stop offset="1" stop-color="#eefcff"/></linearGradient>')
    defs.append(bb.columns("cols", x0, y0))
    defs.append(f'<clipPath id="scr"><rect x="{x0}" y="{y0}" width="{sw_}" height="{sh_}"/></clipPath>')
    face = []
    face.append(f'<rect x="{x0}" y="{y0}" width="{sw_}" height="{sh_}" fill="url(#wp)"/>')
    face.append(f'<rect x="{x0}" y="{y0}" width="{sw_}" height="{sh_}" fill="url(#cols)" opacity=".55"/>')
    sp, _ = bb.spray_svg("SHIP IT", x0 + 24, y0 + 14, 44, INK, seed=4, blur_id="mist")
    face.append(sp)
    face.append(f'<text class="t" x="{x1 - 18}" y="{y0 + 26}" text-anchor="end" fill="#12303c">pull requests merged, live from GitHub</text>'
                f'<rect class="live" x="{x1 - 152}" y="{y0 + 35}" width="6" height="6" fill="{PINK}"/>'
                f'<text class="t" x="{x1 - 18}" y="{y0 + 41}" text-anchor="end" fill="#3b5866">updated {esc(stamp)}</text>')
    stats = [
        (d["merged"], "PRS MERGED", f'of {d["opened"]} opened', d["merged"] / max(d["opened"], 1)),
        (d["issues_closed"], "ISSUES CLOSED", f'of {d["issues"]} filed', d["issues_closed"] / max(d["issues"], 1)),
        (len(repos), "PROJECTS", "merged into", None),
    ]
    CELL, NC = 6, 30
    cw = (sw_ - 40) / 3
    ny, by = y0 + 86, y0 + 148

    def grow(k, cells, x):
        defs.append(f'<clipPath id="bar{k}"><rect class="grow{k}" x="{x}" y="{by}" width="{cells * CELL}" height="{CELL}"/></clipPath>')
        css.append(f".grow{k} {{ animation: grow{k} 1.4s steps({cells}, end) {0.3 + k * 0.25:.2f}s backwards }}"
                   f"@keyframes grow{k} {{ from {{ transform: translateX(-{cells * CELL}px) }} to {{ transform: translateX(0) }} }}")

    for k, (num, label, sub, ratio) in enumerate(stats):
        x = round(x0 + 20 + k * cw)
        s = str(num)
        face.append(f'<path d="{dotfont.dots(s, x, ny, 6, 5)}" fill="{INK}"/>')
        nx = x + dotfont.width(s, 6) + 12
        face.append(f'<text class="l" x="{nx}" y="{ny + 14}" fill="{PINK}">{label}</text>'
                    f'<text class="t" x="{nx}" y="{ny + 31}" fill="#3b5866">{esc(sub)}</text>')
        defs.append(f'<pattern id="off{k}" x="{x}" y="{by}" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse">'
                    f'<rect width="{CELL - 1}" height="{CELL - 1}" fill="{PALE}"/></pattern>'
                    f'<pattern id="on{k}" x="{x}" y="{by}" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse">'
                    f'<rect width="{CELL - 1}" height="{CELL - 1}" fill="{INK}"/></pattern>')
        face.append(f'<rect x="{x}" y="{by}" width="{NC * CELL}" height="{CELL}" fill="url(#off{k})"/>')
        if ratio is not None:
            on = max(1, round(ratio * NC))
            grow(k, on, x)
            face.append(f'<g clip-path="url(#bar{k})"><rect x="{x}" y="{by}" width="{on * CELL}" height="{CELL}" fill="url(#on{k})"/></g>')
        else:
            share = [c / max(total, 1) * NC for _, c in repos]
            cells = [int(v) for v in share]
            for j in sorted(range(len(repos)), key=lambda j: share[j] - cells[j], reverse=True)[:NC - sum(cells)]:
                cells[j] += 1
            rects, c = [], 0
            for j, m in enumerate(cells):
                for _ in range(m):
                    rects.append(f'<rect x="{x + c * CELL}" y="{by}" width="{CELL - 1}" height="{CELL - 1}" fill="{INKS[j % len(INKS)]}"/>')
                    c += 1
            grow(k, NC, x)
            face.append(f'<g clip-path="url(#bar{k})">{"".join(rects)}</g>')
    # a ticker along the foot of the screen
    tick = "   ·   ".join([f'{d["merged"]} PRS MERGED', f'{d["issues_closed"]} ISSUES CLOSED']
                          + [f'{full.split("/")[-1]} {c}' for full, c in repos]) + "   ·   "
    tw = len(tick) * 6.6
    ty0 = y1 - 24
    face.append(f'<rect x="{x0}" y="{ty0}" width="{sw_}" height="24" fill="{INK}"/>'
                f'<rect x="{x0}" y="{ty0}" width="{sw_}" height="1" fill="{PINK}"/>')
    face.append(f'<g class="tick"><text class="k" x="{x0 + 10}" y="{ty0 + 16}" fill="#dffbff">{esc(tick)}{esc(tick)}</text></g>')
    css.append(f".tick {{ animation: tick {tw / 34:.1f}s linear infinite }}"
               f"@keyframes tick {{ to {{ transform: translateX(-{tw:.1f}px) }} }}")
    # what the weather has done to it
    face.append(bb.dead_columns(x0, y0, sw_, sh_ - 24, rng, 4))
    face.append(bb.crack(x1 - 34, y0 + 112, random.Random(5), 26, "#5c7c8a", .8))
    body.append(f'<g clip-path="url(#scr)"><g id="face">{"".join(face)}</g>'
                f'<g class="gl"><use href="#face" clip-path="url(#gb)"/></g>'
                f'<rect class="ref" x="{x0}" y="{y0 - 60}" width="{sw_}" height="60" fill="url(#rf)"/>'
                f'<rect class="flk" x="{x0}" y="{y0}" width="{sw_}" height="{sh_}" fill="#06141c"/></g>')
    defs.append(f'<clipPath id="gb"><rect x="{x0}" y="{y0 + 92}" width="{sw_}" height="10"/></clipPath>'
                f'<linearGradient id="rf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                f'<stop offset=".8" stop-color="#ffffff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    css.append(f".ref {{ animation: ref 4.5s linear infinite }} @keyframes ref {{ to {{ transform: translateY({sh_ + 60}px) }} }}")

    # ---- the side sign: dark LED, one dot per merged PR
    body.append(bb.bezel(SX, SY, SW, SH, 6))
    a0, b0, a1, b1 = SX + 6, SY + 6, SX + SW - 6, SY + SH - 6
    defs.append(bb.led_grid("led", a0, b0, "#161b38"))
    side = [f'<rect x="{a0}" y="{b0}" width="{a1 - a0}" height="{b1 - b0}" fill="#080b1c"/>',
            f'<rect x="{a0}" y="{b0}" width="{a1 - a0}" height="{b1 - b0}" fill="url(#led)"/>']
    title = "MERGED"
    tx = a0 + ((a1 - a0) - dotfont.width(title, 3)) / 2
    side.append(f'<path class="tflk" d="{dotfont.dots(title, round(tx / 3) * 3, b0 + 12, 3, 2)}" fill="#ff5fc8"/>')
    side.append(f'<text class="t" x="{(a0 + a1) / 2}" y="{b0 + 48}" text-anchor="middle" fill="#9aa3d6">one dot for every PR</text>')
    per = 9
    pc = 17
    gx = a0 + ((a1 - a0) - per * pc) / 2 + 2
    gy = b0 + 60
    dots_, hot = [], []
    i = 0
    for j, (_, c) in enumerate(repos):
        for _ in range(c):
            cx_, cy_ = gx + (i % per) * pc, gy + (i // per) * pc
            r = f'x="{cx_:.1f}" y="{cy_:.1f}" width="{pc - 4}" height="{pc - 4}"'
            dots_.append(f'<rect class="pr" {r} fill="{INKS[j % len(INKS)]}" style="animation-delay:{0.9 + i * 0.03:.2f}s"/>')
            hot.append(f'<rect {r}/>')
            i += 1
    side.append(f'<g>{"".join(dots_)}</g><g mask="url(#shine)" fill="#fff" opacity=".6">{"".join(hot)}</g>')
    ly = gy + ((i + per - 1) // per) * pc + 12
    for j, (full, c) in enumerate(repos[:5]):
        name = full.split("/")[-1]
        side.append(f'<rect x="{gx}" y="{ly + j * 13 - 7}" width="7" height="7" fill="{INKS[j % len(INKS)]}"/>'
                    f'<text class="t" x="{gx + 12}" y="{ly + j * 13}" fill="#e2e6ff">{esc(name)} <tspan fill="#9aa3d6">{c}</tspan></text>')
    defs.append(f'<clipPath id="sscr"><rect x="{a0}" y="{b0}" width="{a1 - a0}" height="{b1 - b0}"/></clipPath>')
    body.append(f'<g clip-path="url(#sscr)">{"".join(side)}</g>')
    body.append(f'<rect x="{SX - .5}" y="{SY - .5}" width="{SW + 1}" height="{SH + 1}" rx="2" fill="none" stroke="#ff5fc8" stroke-opacity=".45"/>')

    # ---- cables falling out of the signs
    body.append(bb.drop(MX + 120, MY + MH, 18, 120, 3.4, 10))
    body.append(bb.drop(MX + 140, MY + MH, -30, 140, 2.6, -8))
    body.append(bb.drop(MX + MW - 90, MY + MH, 26, 130, 3, 12))
    body.append(bb.drop(SX + 60, SY + SH, -14, 110, 2.8, -6))
    body.append(bb.drop(SX + SW - 40, SY + SH, 20, 100, 3.2, 8))

    # ---- the street, and a crowd of pixel characters looking up at the screens
    body.append(f'<rect x="0" y="{H - 26}" width="{W}" height="26" fill="#070b10"/>'
                f'<rect x="0" y="{H - 26}" width="{W}" height="1" fill="#7fe8ff" opacity=".18"/>')
    g3, h3 = bb.halo(350, H - 12, 380, 18, "#dffbff", "wet", .22)
    defs.append(g3)
    body.append(f'<g class="dim">{h3}</g>')
    PX = 3                                   # css px per sprite pixel
    folk = random.Random(11)
    bodies = ["#05070c", "#0b0710", "#06090b", "#0a0b14"]
    back_row = [(x + folk.uniform(-10, 10), folk.choice(["coat", "plain", "hoodie", "bun", "cap", "pack"])) for x in range(18, W, 44)]
    front_row = [(x + folk.uniform(-8, 8), k) for x, k in (
        (60, "coat"), (150, "armor"), (238, "umbrella"), (330, "bun"), (412, "phone"), (500, "hoodie"),
        (590, "coat"), (676, "pack"), (762, "umbrella"), (850, "cap"), (930, "armor"))]
    placed, leds_svg, screens = [], [], []
    for ground, (hlo, hhi), spots, lit, tone in ((H - 22, (19, 22), back_row, .32, "#0d1a22"), (H - 4, (28, 32), front_row, .62, None)):
        for x, kind in spots:
            light = "#ffc4e6" if x > 700 else "#e6fdff"
            side = 1 if x < 350 else -1
            grid, leds, scr = bb.figure(folk, kind, folk.randint(hlo, hhi), side)
            gh, gw = len(grid), len(grid[0])
            uri = bb.png_uri(grid, bb.figure_palette(light, tone or folk.choice(bodies), lit), 2 * PX)
            ix, iy = round(x - gw * PX / 2), ground - gh * PX
            placed.append(f'<image href="{uri}" x="{ix}" y="{iy}" width="{gw * PX}" height="{gh * PX}"/>')
            for lx, ly_ in leds:
                leds_svg.append(f'<rect class="blink" x="{ix + lx * PX}" y="{iy + ly_ * PX}" width="{PX}" height="{PX}" fill="#05070c" '
                                f'style="animation-delay:-{folk.uniform(0, 3):.1f}s"/>')
            if scr:
                sx_, sy_, sw2, sh2 = scr
                screens.append(f'<circle cx="{ix + (sx_ + 1) * PX}" cy="{iy + (sy_ + 2) * PX}" r="16" fill="url(#phg)"/>'
                               f'<rect class="ph" x="{ix + sx_ * PX}" y="{iy + sy_ * PX}" width="{sw2 * PX}" height="{sh2 * PX}" fill="#5fd8ff"/>')
    body.append("".join(placed) + "".join(leds_svg) + "".join(screens))
    defs.append('<radialGradient id="phg"><stop offset="0" stop-color="#dffbff" stop-opacity=".35"/><stop offset="1" stop-color="#dffbff" stop-opacity="0"/></radialGradient>')

    # ---- rain over everything
    def rain(pid, tile, count, ln, width, op, seed):
        rr = random.Random(seed)
        streaks = "".join(f'<path d="M{rr.uniform(0, tile):.0f} {rr.uniform(0, tile):.0f}l-{ln * .12:.1f} {ln * rr.uniform(.7, 1.2):.0f}"/>' for _ in range(count))
        return (f'<pattern id="{pid}" width="{tile}" height="{tile}" patternUnits="userSpaceOnUse">'
                f'<g stroke="#cff6ff" stroke-width="{width}" opacity="{op}">{streaks}</g></pattern>')
    defs.append(rain("r1", 120, 22, 12, .7, .3, 1) + rain("r2", 160, 10, 24, 1, .2, 2))
    body.append(f'<rect class="rain1" x="-20" y="-120" width="{W + 40}" height="{H + 120}" fill="url(#r1)"/>'
                f'<rect class="rain2" x="-20" y="-160" width="{W + 40}" height="{H + 160}" fill="url(#r2)"/>')

    defs.append(f'<linearGradient id="hg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
                f'<stop offset=".6" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                f'<mask id="shine" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect class="band" x="{SX - 160}" y="0" width="120" height="{H}" fill="url(#hg)"/></mask>'
                f'<clipPath id="card"><rect width="{W}" height="{H}" rx="10"/></clipPath>')

    flicker = "0%, 62% { opacity: 1 } 63% { opacity: .55 } 64% { opacity: 1 } 66% { opacity: .7 } 67%, 100% { opacity: 1 }"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img"
     aria-label="open source, as a billboard over a rainy street: {d['merged']} pull requests merged of {d['opened']} opened, {d['issues_closed']} of {d['issues']} issues closed, into {len(repos)} projects; a crowd below looks up at it">
  <title>open source: {d['merged']} pull requests merged into {len(repos)} projects</title>
  <style>
    .t {{ font: 400 10.5px {MONO} }}
    .l {{ font: 700 11px {MONO}; letter-spacing: 1.6px }}
    .k {{ font: 700 11px {MONO}; letter-spacing: 1.2px }}
    .live {{ animation: live 1.2s cubic-bezier(.37,0,.63,1) infinite alternate }}
    @keyframes live {{ from {{ opacity: .2 }} to {{ opacity: 1 }} }}
    .flk {{ opacity: 0; animation: flk 7s steps(1) infinite }}
    @keyframes flk {{ 0%, 62% {{ opacity: 0 }} 63% {{ opacity: .45 }} 64% {{ opacity: 0 }} 66% {{ opacity: .3 }} 67%, 100% {{ opacity: 0 }} }}
    .dim {{ animation: dim 7s steps(1) infinite }}
    @keyframes dim {{ {flicker} }}
    .gl {{ opacity: 0; animation: gl 7s steps(1) infinite }}
    @keyframes gl {{ 0%, 62% {{ opacity: 0; transform: translateX(0) }} 63% {{ opacity: 1; transform: translateX(14px) }} 64.5% {{ transform: translateX(-8px) }} 66% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}
    .tflk {{ animation: tflk 5s steps(1) infinite }}
    @keyframes tflk {{ 0%, 80% {{ opacity: 1 }} 81% {{ opacity: .3 }} 82% {{ opacity: 1 }} 84% {{ opacity: .5 }} 85%, 100% {{ opacity: 1 }} }}
    .band {{ animation: band 4s cubic-bezier(.45,0,.55,1) infinite }}
    @keyframes band {{ 0% {{ transform: translateX(0) }} 60%, 100% {{ transform: translateX(440px) }} }}
    .pr {{ animation: pop .35s ease-out backwards }}
    @keyframes pop {{ from {{ opacity: 0; transform: translateY(-6px) }} }}
    .rain1 {{ animation: rain1 .9s linear infinite }} @keyframes rain1 {{ to {{ transform: translateY(120px) }} }}
    .rain2 {{ animation: rain2 .8s linear infinite }} @keyframes rain2 {{ to {{ transform: translateY(160px) }} }}
    .blink {{ opacity: 0; animation: blink 3s steps(1) infinite }}
    @keyframes blink {{ 0%, 55% {{ opacity: 0 }} 56%, 72% {{ opacity: 1 }} 73%, 100% {{ opacity: 0 }} }}
    .ph {{ animation: ph 2.2s steps(1) infinite }}
    @keyframes ph {{ 0%, 70% {{ opacity: 1 }} 71% {{ opacity: .6 }} 73%, 100% {{ opacity: 1 }} }}
    {chr(10).join(css)}
    @media (prefers-reduced-motion: reduce) {{
      * {{ animation: none !important }}
    }}
  </style>
  <defs>{"".join(defs)}</defs>
  <g clip-path="url(#card)">
    {chr(10).join("    " + b for b in body)}
  </g>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="#ffffff" stroke-opacity=".08"/>
</svg>
"""


def main():
    d = collect()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(build(d))
    print(f"wrote {OUT}: {d['merged']} merged / {d['opened']} opened, "
          f"{d['issues']} issues, {len(d['repos'])} repos")


if __name__ == "__main__":
    main()
