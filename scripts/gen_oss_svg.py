#!/usr/bin/env python3
"""
Generate assets/oss.svg from live GitHub data.

Runs in GitHub Actions on a schedule. Because the SVG is committed to this
repo and served from raw.githubusercontent.com, it can never fail to render
the way a third-party stats service can.

The card is an isometric plaza at night: each project is a tower as tall
as its share of merged pull requests, every lit window is one of them, and a
billboard shows the totals. Standard library only (with iso.py and
dotfont.py beside it), so the workflow installs nothing.

Usage:  python scripts/gen_oss_svg.py            (live data, writes assets/oss.svg)
        python scripts/gen_oss_svg.py --sample OUT (made-up numbers, no network)
Env:    GITHUB_TOKEN (optional but recommended, raises the API rate limit)
        GH_USER      (defaults to nabrahma)
"""

import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dotfont  # noqa: E402
import iso  # noqa: E402

USER = os.environ.get("GH_USER", "nabrahma")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = "assets/oss.svg"

API = "https://api.github.com/search/issues?q="

MONO = 'ui-monospace, "JetBrains Mono", "Cascadia Code", "SF Mono", SFMono-Regular, Menlo, Consolas, monospace'
INKS = ["#84def2", "#ffad4e", "#66e6ac", "#fd8e70", "#f5dd95"]   # One per project, busiest first.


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


P = 3   # one printed dot, in SVG units


def ptext(text, x, y, cell, fill, cls="", dot=None, op=None):
    """Pixel-font lettering (5x7 dots), crisp, for signs and the HUD."""
    c = f' class="{cls}"' if cls else ""
    o = f' opacity="{op}"' if op is not None else ""
    return f'<path{c} d="{dotfont.dots(text, x, y, cell, dot or cell)}" fill="{fill}"{o}/>'


def build(d):
    """
    A plaza at night in isometric pixel art. Each project I've had pull
    requests merged into is a tower, as tall as its share of them, and every
    lit window is one merged PR in that project's colour. A billboard shows
    the totals, and a crowd stands in the rain looking up at it.
    """
    W, H = 990, 460
    repos = d["repos"][:5]
    top = max([n for _, n in repos] or [1])
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y").upper()
    NUM, LABEL, SOFT = "#fff6d2", "#ffad4e", "#acd0d1"
    rng = random.Random(7)
    S = iso.Scene(20, 430, 150)
    S.prefix = "o"
    S.line_min = P
    css, defs = [], []
    Dx, Dy = 18, 12
    iso.slab(S, 0, 0, Dx, Dy, depth=.9)
    S.wet.append([(0, 0, 0), (Dx, 0, 0), (Dx, Dy, 0), (0, Dy, 0)])
    over = []

    def board(cx, cy, z0, bw, ph, face, glow, lift=.3):
        """A camera-facing board: its slab in the scene, and its screen rectangle for crisp lettering."""
        px_w = round(bw * 1.414 * S.s)
        z1 = z0 + ph * bw / px_w
        bd = iso.Node((cx - bw * .36, cy - bw * .36, z0, cx + bw * .36, cy + bw * .36, z1))
        iso.board_top(bd, cx, cy, z1, bw, lift)
        iso.facing_plane(bd, cx, cy, z1, bw, face(px_w, ph), px_w, reflect=True, glow=glow * .5)
        iso.board_side(bd, cx, cy, z0, z1, bw, lift)
        S.add(bd)
        x, y, w, h = iso.facing_rect(S, cx, cy, z1, bw, px_w, ph)
        return bd, iso.snap(x, P), iso.snap(y, P), w, h, px_w, z1

    screens = []
    # the towers: one per project, busiest nearest the billboard
    for i, (full, n) in enumerate(repos):
        ink = INKS[i % len(INKS)]
        x0, y0 = (6.6 + 3.0 * i, .4) if i < 4 else (.5, 9.0)
        x1, y1 = x0 + 2.4, y0 + 2.4
        h = 1.2 + 6.2 * n / top
        t = iso.box(x0, y0, 0, x1, y1, h, "#2c2b42", top="#211f33", edge=.12)
        floors = max(1, int((h - .5) / .55))
        cols = 3
        while floors * cols * 2 < n:
            cols += 1
        slots = floors * cols * 2
        lit = set(random.Random(full).sample(range(slots), min(n, slots)))
        marks = [ink if k in lit else None for k in range(slots)]
        half = floors * cols
        iso.windows(t, "right", y0 + .15, y1 - .15, .4, .4 + floors * .55, cols, floors, marks[:half], rng,
                    at=x1, gap=(.38, .42), reflect=True, glow=.3)
        iso.windows(t, "left", x0 + .15, x1 - .15, .4, .4 + floors * .55, cols, floors, marks[half:], rng,
                    at=y1, gap=(.38, .42), reflect=True, glow=.3)
        S.add(t)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for tt in (-.3, .3):
            lx, ly = cx + tt * 2.2 / 1.414, cy - tt * 2.2 / 1.414
            S.add(iso.box(lx - .05, ly - .05, h, lx + .05, ly + .05, h + .25, "#15141d"))
        txt = str(n)
        _, bx, by, bw_, bh_, _, _ = board(cx, cy, h + .25, 2.2, 39, lambda w, hh, ink=ink: (
            f'<rect width="{w}" height="{hh}" fill="#0a0714"/><rect x="1.5" y="1.5" width="{w - 3}" height="{hh - 3}" '
            f'fill="none" stroke="{ink}" stroke-width="3" stroke-opacity=".75"/>'), .9, .15)
        screens.append((bx, by, bw_, bh_))
        digit = min(2.55, (bw_ - 14) / dotfont.width(txt, 1))
        tx = bx + (bw_ - dotfont.width(txt, digit)) / 2
        over.append(ptext(txt, tx, by + (bh_ - 7 * digit) / 2, digit, ink))
        S.light((cx + 1.2, y1 + 1.2, 1.6), ink, .9, 4.5)

    # the billboard, on two legs and a catwalk at the back of the square
    bw, ph = 13.1, 156
    cx, cy, z0 = .5, 5.9, 2.1
    for tt in (-.28, .28):
        lx, ly = cx + tt * bw / 1.414, cy - tt * bw / 1.414
        S.add(iso.box(lx - .14, ly - .14, 0, lx + .14, ly + .14, z0, "#16151f", edge=.12))
    cw = iso.Node((cx - 4, cy - 4, z0 - .12, cx + 4, cy + 4, z0 - .05))
    iso.board_top(cw, cx + .35, cy + .35, z0 - .05, bw * .92, .7, "#1d1b29")
    S.add(cw)
    stats = [(d["merged"], "PRS MERGED", f'OF {d["opened"]} OPENED'),
             (d["issues_closed"], "ISSUES CLOSED", f'OF {d["issues"]} FILED'),
             (len(d["repos"]), "PROJECTS", "MERGED INTO")]
    _, bx, by, bwid, bhgt, px_w, _ = board(cx, cy, z0, bw, ph, lambda w, hh: (
        f'<rect width="{w}" height="{hh}" fill="#0b0716"/>'
        f'<rect x="1.5" y="1.5" width="{w - 3}" height="{hh - 3}" fill="none" stroke="{LABEL}" stroke-width="3"/>'
        f'<rect x="22" y="{95 / .866:.1f}" width="{w - 44}" height="2" fill="{LABEL}" opacity=".35"/>'), .7, .3)
    # Centre the three columns independently, leaving space for the outer frame.
    pad = 22
    screens.append((bx, by, bwid, bhgt))
    widths = [max(dotfont.width(l, 1.43), dotfont.width(s, 1.2)) for _, l, s in stats]
    gap = (bwid - 2*pad - sum(widths)) / 2
    x = bx + pad
    for (num, label, sub), w in zip(stats, widths):
        def line(text, y, size, ink):
            size = min(size, w / dotfont.width(text, 1))
            return ptext(text, x + (w - dotfont.width(text, size))/2, by+y, size, ink)
        over.append(line(str(num), 16, 4.8, NUM) + line(label, 58, 1.43, LABEL)
                    + line(sub, 75, 1.2, SOFT))
        x += w + gap
    mq = "EVERY LIT WINDOW IS A MERGED PR  +  " + "  +  ".join(f'{full.split("/")[-1].upper()} {n}' for full, n in repos) + "  +  "
    mq_w = dotfont.width(mq, 1.5) + 1.5
    my = by + 110
    defs.append(f'<clipPath id="omq"><rect x="{bx + pad}" y="{my - 2}" width="{bwid - 2 * pad}" height="15"/></clipPath>')
    over.append(f'<g clip-path="url(#omq)"><g class="mq">{ptext(mq * 2, bx + pad, my, 1.5, LABEL)}</g></g>')
    css.append(f".mq {{ animation: mq {mq_w / 24:.1f}s steps({int(mq_w / 1.5)}) infinite }}"
               f"@keyframes mq {{ to {{ transform: translateX(-{mq_w:.1f}px) }} }}")
    S.light((cx + 2.2, cy + 2.2, z0 + 1.2), LABEL, 2.8, 9)

    # the crowd, looking up at it
    coats = ["#3a3d5a", "#4c3a50", "#5a3f5e", "#34425a", "#4a3442", "#2f3d4c", "#52466a", "#6a3a4a"]
    umbr = ["clear", "clear", "#3b4a8a", "#2a6a72", "#8a3a62", "#1d1c26"]
    spots, tries = [], 0
    while len(spots) < 13 and tries < 500:
        tries += 1
        x, y = rng.uniform(3.2, 10.5), rng.uniform(5.6, 10.8)
        if x - y > 3.5 or any((x - a) ** 2 + (y - b) ** 2 < .9 for a, b in spots):
            continue
        spots.append((x, y))
    for x, y in spots:
        S.add(iso.figure(x, y, 0, rng, rng.choice(coats), umbrella=rng.choice(umbr) if rng.random() < .35 else None,
                         phone=rng.random() < .3, hood=rng.random() < .7, h=rng.uniform(.92, 1.08)))

    # the rest of the square
    iso.lamp(S, 11.2, 4.6, 2.9)
    iso.lamp(S, 17.2, 6.4, 2.9)
    iso.car(S, 12.6, 6.2, paint="#363b4e")
    vm = iso.box(.4, 9.6, 0, 1.2, 10.5, 1.9, "#1c2a3a", top="#22344a", edge=.15)
    vm.face([(1.21, 10.4, 1.75), (1.21, 9.7, 1.75), (1.21, 9.7, .55), (1.21, 10.4, .55)], (1, 0, 0), "#000",
            emit="#9fdcff", flat=True, glow=.4, reflect=True)
    for k in range(4):
        for j in range(3):
            vm.face([(1.22, 10.3 - j * .22, 1.62 - k * .27), (1.22, 10.18 - j * .22, 1.62 - k * .27),
                     (1.22, 10.18 - j * .22, 1.5 - k * .27), (1.22, 10.3 - j * .22, 1.5 - k * .27)], (1, 0, 0), "#000",
                    emit=rng.choice(["#ff5fc8", "#ffd36b", "#7dffb4", "#ff4d5e"]), flat=True)
    S.add(vm)
    S.light((1.9, 10, 1.1), "#9fdcff", 1.3, 3.5)
    cx0, cy0 = 14.6, 8.9   # a noodle cart with a lantern, and two people at it
    S.add(iso.box(cx0, cy0, 0, cx0 + 1.6, cy0 + 1.0, .95, "#4a2f2a", top="#5a3a30", edge=.15))
    S.add(iso.box(cx0 - .1, cy0 - .1, 1.55, cx0 + 1.7, cy0 + 1.1, 1.65, "#7a1f36", top="#a02a48", edge=.15,
                  emit={"left": "#3a0a18", "right": "#3a0a18"}))
    for px, py in ((cx0 + .05, cy0 + .05), (cx0 + 1.5, cy0 + .05), (cx0 + .05, cy0 + .9), (cx0 + 1.5, cy0 + .9)):
        S.add(iso.box(px, py, .95, px + .06, py + .06, 1.55, "#1a1620"))
    S.add(iso.prism(cx0 + 1.2, cy0 + 1.15, 1.15, 1.45, .14, 8, "#ff6a4a", emit="#ff7a4a", glow=.9, reflect=True))
    S.light((cx0 + 1.2, cy0 + 1.4, 1.3), "#ff7a4a", 1.6, 3.6)
    S.add(iso.figure(cx0 + .6, cy0 + 1.7, 0, rng, "#3d4a6a", hood=False))
    S.add(iso.figure(cx0 + 1.6, cy0 + 1.8, 0, rng, "#5a3a4e", umbrella="clear"))
    for by_ in (2.2, 3.4, 4.6):
        S.add(iso.prism(17.4, by_, 0, .5, .12, 6, "#2a2838"))
    th = [i * math.pi / 8 for i in range(16)]
    mh = iso.Node((9.2, 9.8, 0, 10.4, 11, .02), layer=-1)
    mh.face([(9.8 + .5 * math.cos(a), 10.4 + .5 * math.sin(a), .01) for a in th], (0, 0, 1), "#15131d")
    S.add(mh)
    for x, y, rx, ry in ((6.5, 4.6, 1.6, .8), (9.4, 8.2, 1.3, .7), (4.2, 11.0, 1.4, .6), (15.0, 9.0, 1.4, .7), (12.0, 3.9, 1.1, .5)):
        S.puddle(x, y, rx, ry, rng)

    # Define the ground lights before render collects the SVG gradients.
    pools = S.pool(cx + 2.6, cy + 2.6, 5.5, LABEL, .22) + S.pool(11.2, 4.6, 2.4, "#ffb35c", .25) + S.pool(17.2, 6.4, 2.4, "#ffb35c", .25)
    dfs, ground, body, glow = S.render(reflect_op=.6, wet_op=.2)
    defs.append(dfs)
    st_defs, st_css, st = iso.steam(S, 9.8, 10.4, 0, rng, n=8, rise=60, size=1.2, color="#c9bcff", peak=.22)
    defs.append(st_defs)
    lx1, lx2 = S.p(11.2 - .45, 4.6)[0], S.p(17.2 - .45, 6.4)[0]
    ly1, ly2 = S.p(11.2 - .45, 4.6, 2.9)[1], S.p(17.2 - .45, 6.4, 2.9)[1]
    rain_css, rain = iso.pixel_rain(W, H, 170, rng, P, op=.08, lit=[(lx1 - 27, lx1 + 27, ly1, ly1 + 90, "#ffc27a"),
                                                                     (lx2 - 27, lx2 + 27, ly2, ly2 + 90, "#ffc27a")])
    sp_css, sp = iso.ground_fx(S, rng, 22, (0, 0, Dx, Dy))
    defs.append(iso.pixel_filter())
    css += [rain_css, sp_css, st_css,
            ".live { animation: live 1.2s steps(2, jump-none) infinite alternate } @keyframes live { from { opacity: .2 } }",
            ".ripple { animation: rp 3s cubic-bezier(.37,0,.63,1) infinite alternate } @keyframes rp { to { transform: translateX(1px) } }"]

    # Keep the glass clear over both the moving ticker and the rooftop digits.
    covers = "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="black"/>'
                     for x, y, w, h in screens)
    defs.append(f'<mask id="clear-glass" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
                f'<rect width="{W}" height="{H}" fill="white"/>{covers}</mask>')
    # the HUD
    hud = [ptext("EVERY LIT WINDOW IS A MERGED PR", 24, H - 112, 1.5, SOFT)]
    for i, (full, n) in enumerate(repos):
        y = H - 90 + i * 18
        name = full.split("/")[-1].upper()
        hud.append(f'<rect x="24" y="{y}" width="9" height="9" fill="{INKS[i % len(INKS)]}"/>'
                   + ptext(name, 42, y - .5, 1.5, NUM) + ptext(str(n), 42 + dotfont.width(name + " ", 1.5), y - .5, 1.5, SOFT))
    hud.append(f'<rect class="live" x="{W - 24 - dotfont.width("UPDATED " + stamp, 1.5) - 15}" y="24" width="6" height="6" fill="{LABEL}"/>'
               + ptext("UPDATED " + stamp, W - 24 - dotfont.width("UPDATED " + stamp, 1.5), 22.5, 1.5, SOFT)
               + ptext("LIVE FROM GITHUB", W - 24 - dotfont.width("LIVE FROM GITHUB", 1.5), 40.5, 1.5, SOFT))
    label = (f"Open source: {d['merged']} pull requests merged of {d['opened']} opened, {d['issues_closed']} of "
             f"{d['issues']} issues closed, into {len(d['repos'])} projects. Drawn as a plaza at night in pixel art where each "
             f"project is a tower and every lit window is a merged pull request.")
    L, R, B = S.p(0, Dy, 0), S.p(Dx, 0, 0), S.p(Dx, Dy, -.9)
    column = f"M{L[0]:.0f} 0H{R[0]:.0f}V{R[1]:.0f}L{B[0]:.0f} {B[1]:.0f}L{L[0]:.0f} {L[1]:.0f}Z"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">
  <title>{esc(label)}</title>
  <style>
    {chr(10).join("    " + c for c in css)}
    @media (prefers-reduced-motion: reduce) {{
      * {{ animation-play-state: paused !important }}
    }}
  </style>
  <defs>{"".join(defs)}<clipPath id="ocard"><rect width="{W}" height="{H}" rx="10"/></clipPath>
    <clipPath id="ocol"><path d="{column}"/></clipPath></defs>
  <g clip-path="url(#ocard)">
    <rect width="{W}" height="{H}" fill="{iso.PAGE}"/>
    <g shape-rendering="crispEdges" filter="url(#px)">
      {ground}{pools}{sp}{body}{st}{glow}
      <g clip-path="url(#ocol)" mask="url(#clear-glass)">{rain}</g>
    </g>
    {"".join(over)}
    {"".join(hud)}
  </g>
</svg>
"""


SAMPLE = {"merged": 41, "opened": 54, "issues": 22, "issues_closed": 17,
          "repos": [("someone/Presently-Campus", 18), ("volcano-sh/kthena", 14),
                    ("openfoodfacts/openfoodfacts-explorer", 8), ("headlamp-k8s/headlamp", 1)]}


def main():
    if "--sample" in sys.argv:
        out = sys.argv[sys.argv.index("--sample") + 1]
        with open(out, "w", encoding="utf-8") as f:
            f.write(iso.check_svg(out, build(SAMPLE)))
        print(f"wrote {out} from sample numbers")
        return
    d = collect()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(iso.check_svg(OUT, build(d)))
    print(f"wrote {OUT}: {d['merged']} merged / {d['opened']} opened, "
          f"{d['issues']} issues, {len(d['repos'])} repos")


if __name__ == "__main__":
    main()
