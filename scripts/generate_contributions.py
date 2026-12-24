#!/usr/bin/env python3
"""Generate a dark-themed GitHub contributions SVG for the profile README.

Fetches the public contributions calendar from GitHub and renders a
self-hosted SVG that matches the profile's dark cyan/violet theme.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import urllib.request
from html import escape

W, H = 1200, 272
CELL, STEP = 14, 18
GRID_TOP = 88
CARD_BG = "#0b1120"

LEVEL_COLORS = [
    "#121c30",  # 0
    "#164e63",  # 1
    "#0e7490",  # 2
    "#06b6d4",  # 3
    "#67e8f9",  # 4
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FONT = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','Fira Code','SFMono-Regular',Consolas,monospace"

TD_RE = re.compile(r"<td\b[^>]*>")
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
TOOLTIP_RE = re.compile(
    r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>'
)


def fetch_html(username: str) -> str:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (profile-contributions-graph)",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_days(html: str) -> list[tuple[dt.date, int, int]]:
    counts: dict[str, int] = {}
    for cell_id, tip in TOOLTIP_RE.findall(html):
        text = " ".join(tip.split())
        m = re.match(r"(\d[\d,]*)\s+contributions?", text)
        counts[cell_id] = int(m.group(1).replace(",", "")) if m else 0

    days: dict[dt.date, tuple[int, int]] = {}
    for tag in TD_RE.findall(html):
        attrs = dict(ATTR_RE.findall(tag))
        date_str = attrs.get("data-date")
        level_str = attrs.get("data-level")
        if not date_str or level_str is None:
            continue
        try:
            day = dt.date.fromisoformat(date_str)
            level = max(0, min(4, int(level_str)))
        except ValueError:
            continue
        cell_id = attrs.get("id", "")
        days[day] = (level, counts.get(cell_id, 0))

    if not days:
        raise SystemExit("No contribution cells found in GitHub response")

    return [(d, lvl, cnt) for d, (lvl, cnt) in sorted(days.items())]


def month_label_positions(days: list[tuple[dt.date, int, int]], grid_x: int, weeks: int):
    """Return (x, label) for each month present, placed at its first week column."""
    first_col_for_month: dict[tuple[int, int], int] = {}
    start = days[0][0]
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    for day, _, _ in days:
        key = (day.year, day.month)
        col = (day - start).days // 7
        if key not in first_col_for_month or col < first_col_for_month[key]:
            first_col_for_month[key] = col

    out: list[tuple[int, str]] = []
    for (year, month), col in sorted(first_col_for_month.items()):
        x = grid_x + col * STEP
        if x + 28 > grid_x + weeks * STEP - 4:
            continue
        if out and x - out[-1][0] < 34:
            # Labels collide: drop the earlier (usually partial) month label.
            out[-1] = (x, MONTHS[month - 1])
        else:
            out.append((x, MONTHS[month - 1]))
    return out


def build_svg(days: list[tuple[dt.date, int, int]]) -> str:
    start = days[0][0]
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    end = days[-1][0]
    weeks = ((end - start).days // 7) + 1

    grid_w = weeks * STEP - (STEP - CELL)
    label_area = 34
    x0 = (W - (label_area + grid_w)) / 2
    grid_x = int(round(x0 + label_area))

    total = sum(c for _, _, c in days)
    active_days = sum(1 for _, _, c in days if c > 0)

    parts: list[str] = []
    a = parts.append

    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub contributions in the last year: {total} contributions across {active_days} active days">')
    a("<defs>")
    a('<linearGradient id="accent" x1="0" y1="0" x2="1" y2="1">'
      '<stop offset="0%" stop-color="#22d3ee"/>'
      '<stop offset="55%" stop-color="#a78bfa"/>'
      '<stop offset="100%" stop-color="#f472b6"/>'
      "</linearGradient>")
    a('<linearGradient id="border" x1="0" y1="0" x2="1" y2="1">'
      '<stop offset="0%" stop-color="#22d3ee" stop-opacity="0.5"/>'
      '<stop offset="55%" stop-color="#a78bfa" stop-opacity="0.32"/>'
      '<stop offset="100%" stop-color="#f472b6" stop-opacity="0.4"/>'
      "</linearGradient>")
    a('<radialGradient id="glowCyan" cx="50%" cy="50%" r="50%">'
      '<stop offset="0%" stop-color="#22d3ee" stop-opacity="0.16"/>'
      '<stop offset="100%" stop-color="#22d3ee" stop-opacity="0"/>'
      "</radialGradient>")
    a('<radialGradient id="glowViolet" cx="50%" cy="50%" r="50%">'
      '<stop offset="0%" stop-color="#a78bfa" stop-opacity="0.16"/>'
      '<stop offset="100%" stop-color="#a78bfa" stop-opacity="0"/>'
      "</radialGradient>")
    a('<clipPath id="card"><rect x="1" y="1" width="1198" height="270" rx="18"/></clipPath>')
    a("</defs>")

    # card
    a(f'<rect x="1" y="1" width="1198" height="270" rx="18" fill="{CARD_BG}" stroke="url(#border)" stroke-width="1.4"/>')
    a('<g clip-path="url(#card)">')
    a('<circle cx="1150" cy="0" r="220" fill="url(#glowViolet)"/>')
    a('<circle cx="80" cy="272" r="220" fill="url(#glowCyan)"/>')
    a("</g>")

    # header
    a('<rect x="44" y="31" width="4" height="24" rx="2" fill="url(#accent)"/>')
    a(f'<text x="60" y="50" font-family="{FONT}" font-size="20" font-weight="700" fill="#f1f5f9">Contributions in the last year</text>')
    a(f'<text x="1156" y="49" text-anchor="end" font-family="{FONT}" font-size="13.5" fill="#94a3b8">'
      f'<tspan fill="#22d3ee" font-weight="700">{total:,}</tspan> contributions'
      f'  ·  <tspan fill="#a78bfa" font-weight="700">{active_days}</tspan> active days</text>')

    # month labels
    for x, label in month_label_positions(days, grid_x, weeks):
        a(f'<text x="{x}" y="{GRID_TOP - 12}" font-family="{FONT}" font-size="11.5" fill="#64748b">{escape(label)}</text>')

    # weekday labels
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = GRID_TOP + row * STEP + 11
        a(f'<text x="{grid_x - 10}" y="{y}" text-anchor="end" font-family="{FONT}" font-size="11.5" fill="#64748b">{label}</text>')

    # cells
    a('<g shape-rendering="geometricPrecision">')
    for day, level, count in days:
        col = (day - start).days // 7
        row = (day.weekday() + 1) % 7  # Sunday = 0
        x = grid_x + col * STEP
        y = GRID_TOP + row * STEP
        a(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3.5" fill="{LEVEL_COLORS[level]}">'
          f"<title>{day.isoformat()}: {count} contribution{'s' if count != 1 else ''}</title></rect>")
    a("</g>")

    # legend (bottom right)
    legend_y = 238
    cell_s, step_s = 12, 16
    more_w = 30
    less_w = 26
    total_legend_w = less_w + 8 + 5 * step_s - 4 + 8 + more_w
    lx = 1156 - total_legend_w
    a(f'<text x="{lx}" y="{legend_y + 10}" font-family="{FONT}" font-size="11.5" fill="#64748b">Less</text>')
    cx = lx + less_w + 8
    for i, color in enumerate(LEVEL_COLORS):
        a(f'<rect x="{cx + i * step_s}" y="{legend_y}" width="{cell_s}" height="{cell_s}" rx="3" fill="{color}"/>')
    a(f'<text x="{cx + 5 * step_s + 4}" y="{legend_y + 10}" font-family="{FONT}" font-size="11.5" fill="#64748b">More</text>')

    # footer note
    a(f'<text x="44" y="{legend_y + 10}" font-family="{MONO}" font-size="11.5" fill="#475569">auto-updated daily · github.com/Luv7804</text>')

    a("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", default="Luv7804")
    parser.add_argument("--output", default="assets/contributions.svg")
    args = parser.parse_args()

    html = fetch_html(args.username)
    days = parse_days(html)
    svg = build_svg(days)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"Wrote {args.output} ({len(days)} days, {sum(c for _, _, c in days)} contributions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
