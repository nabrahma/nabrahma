#!/usr/bin/env python3
"""
Generate assets/oss.svg from live GitHub data.

Runs in GitHub Actions on a schedule. Because the SVG is committed to this
repo and served from raw.githubusercontent.com, it can never fail to render
the way a third-party stats service can.

The card is a slim neon LED panel that sits under the street scene
(assets/street.webp): the numbers in dot lettering, and one dot for every
merged pull request, coloured by the project it landed in. Standard library
only (with dotfont.py beside it), so the workflow installs nothing.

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
    A slim neon LED panel that sits under the street scene: the three numbers
    in dot lettering, and one dot for every merged PR, coloured by project.
    """
    W, H, PAD = 990, 132, 26
    repos = d["repos"]
    total = sum(k for _, k in repos)
    stamp = datetime.now(timezone.utc).strftime("%d %b %Y")
    GROUND, LED_OFF, NUM, LABEL, SOFT = "#0b0912", "#191428", "#ffe1f3", "#ff4fb4", "#8f84b0"
    css, defs, body = [], [], []

    # the panel: dark, a faint grid of unlit LEDs, a neon edge along the top
    defs.append(f'<pattern id="led" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{LED_OFF}"/></pattern>'
                f'<linearGradient id="edge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{LABEL}" stop-opacity="0"/>'
                f'<stop offset=".3" stop-color="{LABEL}"/><stop offset=".7" stop-color="#7a3cff"/><stop offset="1" stop-color="#7a3cff" stop-opacity="0"/></linearGradient>'
                f'<clipPath id="card"><rect width="{W}" height="{H}" rx="10"/></clipPath>')
    body.append(f'<rect width="{W}" height="{H}" fill="{GROUND}"/><rect width="{W}" height="{H}" fill="url(#led)"/>'
                f'<rect width="{W}" height="2" fill="url(#edge)"/>')

    # three numbers
    stats = [(d["merged"], "PRS MERGED", f'of {d["opened"]} opened'),
             (d["issues_closed"], "ISSUES CLOSED", f'of {d["issues"]} filed'),
             (len(repos), "PROJECTS", "merged into")]
    cw = 236
    for k, (num, label, sub) in enumerate(stats):
        x = PAD + k * cw
        s = str(num)
        body.append(f'<path d="{dotfont.dots(s, x, 20, 5, 4)}" fill="{NUM}"/>')
        nx = x + dotfont.width(s, 5) + 12
        body.append(f'<text class="l" x="{nx}" y="34" fill="{LABEL}">{label}</text>'
                    f'<text class="t" x="{nx}" y="50" fill="{SOFT}">{esc(sub)}</text>')
    body.append(f'<rect class="live" x="{W - PAD - 128}" y="24" width="6" height="6" fill="{LABEL}"/>'
                f'<text class="t" x="{W - PAD}" y="31" text-anchor="end" fill="{SOFT}">updated {esc(stamp)}</text>'
                f'<text class="t" x="{W - PAD}" y="49" text-anchor="end" fill="{SOFT}">live from GitHub</text>')

    # one dot for every merged PR, in the ink of the project it landed in
    body.append(f'<rect x="{PAD}" y="70" width="{W - 2 * PAD}" height="1" fill="{LED_OFF}"/>')
    body.append(f'<text class="t" x="{PAD}" y="95" fill="{SOFT}">every merged PR, one dot each</text>')
    sx = PAD + 196
    pc = min(11, (W - PAD - sx) / max(total, 1))
    dots, i = [], 0
    for j, (_, n) in enumerate(repos):
        for _ in range(n):
            dots.append(f'<rect class="pr" x="{sx + i * pc:.1f}" y="86" width="{pc - 3:.1f}" height="{pc - 3:.1f}" '
                        f'fill="{INKS[j % len(INKS)]}" style="animation-delay:{0.4 + i * 0.025:.3f}s"/>')
            i += 1
    body.append("".join(dots))
    lx = sx
    for j, (full, n) in enumerate(repos):
        name = full.split("/")[-1]
        step = len(f"{name} {n}") * 6.3 + 28
        if lx + step > W - PAD:
            break
        body.append(f'<rect x="{lx}" y="{H - 23}" width="6" height="6" fill="{INKS[j % len(INKS)]}"/>'
                    f'<text class="t" x="{lx + 11}" y="{H - 17}" fill="{NUM}">{esc(name)} <tspan fill="{SOFT}">{n}</tspan></text>')
        lx += step

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img"
     aria-label="open source: {d['merged']} pull requests merged of {d['opened']} opened, {d['issues_closed']} of {d['issues']} issues closed, into {len(repos)} projects">
  <title>open source: {d['merged']} pull requests merged into {len(repos)} projects</title>
  <style>
    .t {{ font: 400 10.5px {MONO} }}
    .l {{ font: 700 11px {MONO}; letter-spacing: 1.6px }}
    .live {{ animation: live 1.2s cubic-bezier(.37,0,.63,1) infinite alternate }}
    @keyframes live {{ from {{ opacity: .2 }} to {{ opacity: 1 }} }}
    .pr {{ animation: pop .35s ease-out backwards }}
    @keyframes pop {{ from {{ opacity: 0; transform: translateY(-5px) }} }}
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
