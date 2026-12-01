#!/usr/bin/env python3
"""
Generate assets/oss.svg from live GitHub data.

Runs in GitHub Actions on a schedule. Because the SVG is committed to this
repo and served from raw.githubusercontent.com, it can never fail to render
the way a third-party stats service can.

The card is drawn in the same dot-matrix grain as the project cards: a 5x7
dot font for the numbers, bars made of square cells, and one dot for every
merged pull request, coloured by the project it landed in. Standard library
only, so the workflow installs nothing.

Usage:  python scripts/gen_oss_svg.py
Env:    GITHUB_TOKEN (optional but recommended, raises the API rate limit)
        GH_USER      (defaults to nabrahma)
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dotfont  # noqa: E402

USER = os.environ.get("GH_USER", "nabrahma")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = "assets/oss.svg"

API = "https://api.github.com/search/issues?q="

MONO = 'ui-monospace, "JetBrains Mono", "Cascadia Code", "SF Mono", SFMono-Regular, Menlo, Consolas, monospace'
GROUND, DIMMER, DIM = "#080b1c", "#121834", "#252c5c"
TEXT, SOFT = "#e2e6ff", "#8a93c8"
INKS = ["#7c8cff", "#ec6e6e", "#9fd2be", "#ecace8", "#d8c08a"]   # one per project, busiest first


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
    W, H, PAD = 990, 236, 28
    repos = d["repos"]
    total = sum(n for _, n in repos)
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y")
    css, defs, body = [], [], []

    # title, in dots
    body.append(f'<path d="{dotfont.dots("UPSTREAM", PAD, 26, 4, 3)}" fill="{TEXT}"/>')
    tw = dotfont.width("UPSTREAM", 4)
    body.append(f'<text class="t" x="{PAD + tw + 16}" y="52" fill="{SOFT}">open source, merged into other people\'s projects</text>')
    body.append(f'<rect class="live" x="{W - PAD - 132}" y="44" width="6" height="6" fill="{INKS[1]}"/>'
                f'<text class="t" x="{W - PAD}" y="51" text-anchor="end" fill="{SOFT}">updated {esc(stamp)}</text>')
    body.append(f'<rect x="{PAD}" y="70" width="{W - 2 * PAD}" height="1" fill="url(#rule)"/>')

    # three stats: a big dotted number, what it counts, and a bar of cells
    cw = (W - 2 * PAD) / 3
    stats = [
        (d["merged"], "PRS MERGED", f'of {d["opened"]} opened', d["merged"] / max(d["opened"], 1)),
        (d["issues_closed"], "ISSUES CLOSED", f'of {d["issues"]} filed', d["issues_closed"] / max(d["issues"], 1)),
        (len(repos), "PROJECTS", "landed upstream", None),
    ]
    CELL, NC = 6, 44
    by = 144

    def grow(k, n, x):
        """The filled cells arrive one at a time, like a counter catching up."""
        defs.append(f'<clipPath id="bar{k}"><rect class="grow{k}" x="{x}" y="{by}" width="{n * CELL}" height="{CELL}"/></clipPath>')
        css.append(f".grow{k} {{ animation: grow{k} 1.4s steps({n}, end) {0.3 + k * 0.25:.2f}s backwards }}"
                   f"@keyframes grow{k} {{ from {{ transform: translateX(-{n * CELL}px) }} to {{ transform: translateX(0) }} }}")

    for k, (num, label, sub, ratio) in enumerate(stats):
        x = round(PAD + k * cw)
        s = str(num)
        body.append(f'<path d="{dotfont.dots(s, x, 90, 6, 5)}" fill="{TEXT}"/>')
        nx = x + dotfont.width(s, 6) + 14
        body.append(f'<text class="l" x="{nx}" y="104" fill="{INKS[0] if k < 2 else TEXT}">{label}</text>'
                    f'<text class="t" x="{nx}" y="122" fill="{SOFT}">{esc(sub)}</text>')
        for pid, col in ((f"off{k}", DIMMER), (f"on{k}", INKS[0]), (f"hot{k}", "#ffffff")):
            defs.append(f'<pattern id="{pid}" x="{x}" y="{by}" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse">'
                        f'<rect width="{CELL - 1}" height="{CELL - 1}" fill="{col}"/></pattern>')
        body.append(f'<rect x="{x}" y="{by}" width="{NC * CELL}" height="{CELL}" fill="url(#off{k})"/>')
        if ratio is not None:
            on = max(1, round(ratio * NC))
            grow(k, on, x)
            body.append(f'<g clip-path="url(#bar{k})"><rect x="{x}" y="{by}" width="{on * CELL}" height="{CELL}" fill="url(#on{k})"/>'
                        f'<rect x="{x}" y="{by}" width="{on * CELL}" height="{CELL}" fill="url(#hot{k})" mask="url(#shine)"/></g>')
        else:
            # every cell given to a project, in proportion to what landed there
            share = [n / max(total, 1) * NC for _, n in repos]
            cells = [int(v) for v in share]
            for j in sorted(range(len(repos)), key=lambda j: share[j] - cells[j], reverse=True)[:NC - sum(cells)]:
                cells[j] += 1
            rects, c = [], 0
            for j, n in enumerate(cells):
                for _ in range(n):
                    rects.append(f'<rect x="{x + c * CELL}" y="{by}" width="{CELL - 1}" height="{CELL - 1}" fill="{INKS[j % len(INKS)]}"/>')
                    c += 1
            grow(k, NC, x)
            body.append(f'<g clip-path="url(#bar{k})">{"".join(rects)}'
                        f'<rect x="{x}" y="{by}" width="{NC * CELL}" height="{CELL}" fill="url(#hot{k})" mask="url(#shine)"/></g>')

    # one dot for every merged PR, in the ink of the project it landed in
    body.append(f'<text class="t" x="{PAD}" y="188" fill="{SOFT}">every merged PR, one dot each</text>')
    pc = min(12, (W - 2 * PAD - 190) / max(total, 1))
    sx = PAD + 190
    dots, hot = [], []
    i = 0
    for j, (_, n) in enumerate(repos):
        for _ in range(n):
            x = f'x="{sx + i * pc:.1f}" y="179" width="{pc - 2:.1f}" height="{pc - 2:.1f}"'
            dots.append(f'<rect class="pr" {x} fill="{INKS[j % len(INKS)]}" style="animation-delay:{0.9 + i * 0.025:.3f}s"/>')
            hot.append(f'<rect {x}/>')
            i += 1
    body.append(f'<g>{"".join(dots)}</g>')
    body.append(f'<g mask="url(#shine)" fill="#fff" opacity=".7">{"".join(hot)}</g>')
    # the legend: which ink is which project
    lx = sx
    for j, (full, n) in enumerate(repos):
        name = full.split("/")[-1]
        step = len(f"{name} {n}") * 6.4 + 30
        if lx + step > W - PAD:
            break
        body.append(f'<rect x="{lx}" y="{H - 27}" width="{CELL - 1}" height="{CELL - 1}" fill="{INKS[j % len(INKS)]}"/>'
                    f'<text class="t" x="{lx + 11}" y="{H - 21}" fill="{TEXT}">{esc(name)} <tspan fill="{SOFT}">{n}</tspan></text>')
        lx += step

    defs.append(f"""
    <pattern id="tex" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="1.5" height="1.5" fill="{DIMMER}"/></pattern>
    <pattern id="rule" width="4" height="1" patternUnits="userSpaceOnUse"><rect width="2" height="1" fill="{DIM}"/></pattern>
    <linearGradient id="hg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".6" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <mask id="shine" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><rect class="band" x="0" y="0" width="160" height="{H}" fill="url(#hg)"/></mask>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="10"/></clipPath>""")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img"
     aria-label="open source: {d['merged']} pull requests merged upstream, of {d['opened']} opened, into {len(repos)} projects; {d['issues_closed']} of {d['issues']} issues closed">
  <title>open source: {d['merged']} pull requests merged upstream into {len(repos)} projects</title>
  <style>
    .t {{ font: 400 10.5px {MONO} }}
    .l {{ font: 700 11px {MONO}; letter-spacing: 1.6px }}
    .live {{ animation: live 1.2s cubic-bezier(.37,0,.63,1) infinite alternate }}
    @keyframes live {{ from {{ opacity: .2 }} to {{ opacity: 1 }} }}
    .band {{ animation: band 5s cubic-bezier(.45,0,.55,1) infinite }}
    @keyframes band {{ 0% {{ transform: translateX(-200px) }} 60%, 100% {{ transform: translateX({W + 40}px) }} }}
    .pr {{ animation: pop .35s ease-out backwards }}
    @keyframes pop {{ from {{ opacity: 0; transform: translateY(-6px) }} }}
    .scan {{ animation: scan 7s linear infinite }}
    @keyframes scan {{ from {{ transform: translateY(-4px) }} to {{ transform: translateY({H + 4}px) }} }}
    {chr(10).join(css)}
    @media (prefers-reduced-motion: reduce) {{
      * {{ animation: none !important }}
    }}
  </style>
  <defs>{"".join(defs)}</defs>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="{GROUND}"/>
    <rect width="{W}" height="{H}" fill="url(#tex)"/>
    {chr(10).join("    " + b for b in body)}
    <rect class="scan" x="0" y="0" width="{W}" height="1" fill="url(#rule)" opacity=".7"/>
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
