#!/usr/bin/env python3
"""Generate a dark-themed GitHub profile stats SVG for the profile README.

Fetches the public profile and contributions calendar from GitHub and renders
a self-hosted SVG that matches the profile's dark cyan/violet theme.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from html import escape

W, H = 1200, 300
CELL, STEP = 14, 18
GRID_TOP = 112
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

UA = "Mozilla/5.0 (profile-stats-graph)"


def _get(url: str, accept: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


DEFAULT_PROFILE = {
    "login": "Luv7804",
    "name": "Chintan Viradiya",
    "company": "Improwised Technologies",
    "created_at": "2021-06-09T15:36:47Z",
}


def fetch_profile(username: str) -> dict:
    """Fetch public profile metadata; merge over safe defaults on failure."""
    profile = dict(DEFAULT_PROFILE)
    if username != DEFAULT_PROFILE["login"]:
        profile["login"] = username
    try:
        raw = _get(f"https://api.github.com/users/{username}", "application/vnd.github+json")
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict):
            for key, value in data.items():
                if value not in (None, ""):
                    profile[key] = value
    except Exception as exc:  # noqa: BLE001 - network/rate-limit fallback
        print(f"Warning: profile fetch failed ({exc}); using defaults", file=sys.stderr)
    return profile


def fetch_html(username: str) -> str:
    url = f"https://github.com/users/{username}/contributions"
    return _get(url, "text/html").decode("utf-8", errors="replace")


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


def build_svg(days: list[tuple[dt.date, int, int]], profile: dict, username: str) -> str:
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

    name = (profile.get("name") or username).strip()
    login = (profile.get("login") or username).strip()
    company = (profile.get("company") or "").strip().lstrip("@")
    if company.lower() == "improwised technology pvt. ltd.":
        company = "Improwised Technologies"
    joined = ""
    created = profile.get("created_at")
    if isinstance(created, str) and len(created) >= 4 and created[:4].isdigit():
        joined = created[:4]

    subtitle_parts = [f"@{login}", "DevOps / Platform Engineer"]
    if company:
        subtitle_parts.append(company)
    subtitle = " · ".join(subtitle_parts)

    stats: list[str] = [
        f'<tspan fill="#22d3ee" font-weight="700">{total:,}</tspan> contributions',
        f'<tspan fill="#a78bfa" font-weight="700">{active_days}</tspan> active days',
    ]
    if joined:
        stats.append(f'<tspan fill="#f472b6" font-weight="700">{joined}</tspan> joined')
    stats_line = "  ·  ".join(stats)

    parts: list[str] = []
    a = parts.append

    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(name)} GitHub stats: {total} contributions across {active_days} active days">')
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
    a(f'<clipPath id="card"><rect x="1" y="1" width="1198" height="{H - 2}" rx="18"/></clipPath>')
    a("</defs>")

    # card
    a(f'<rect x="1" y="1" width="1198" height="{H - 2}" rx="18" fill="{CARD_BG}" stroke="url(#border)" stroke-width="1.4"/>')
    a('<g clip-path="url(#card)">')
    a('<circle cx="1150" cy="0" r="220" fill="url(#glowViolet)"/>')
    a(f'<circle cx="80" cy="{H}" r="220" fill="url(#glowCyan)"/>')
    a("</g>")

    # header
    a('<rect x="44" y="29" width="4" height="36" rx="2" fill="url(#accent)"/>')
    a(f'<text x="60" y="47" font-family="{FONT}" font-size="23" font-weight="800" fill="#f8fafc">{escape(name)}</text>')
    a(f'<text x="60" y="68" font-family="{FONT}" font-size="12.5" fill="#94a3b8">{escape(subtitle)}</text>')
    a(f'<text x="1156" y="46" text-anchor="end" font-family="{FONT}" font-size="13.5" fill="#94a3b8">{stats_line}</text>')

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
    legend_y = 262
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
    a(f'<text x="44" y="{legend_y + 10}" font-family="{MONO}" font-size="11.5" fill="#475569">auto-updated daily · github.com/{escape(login)}</text>')

    a("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", default="Luv7804")
    parser.add_argument("--output", default="assets/contributions.svg")
    args = parser.parse_args()

    profile = fetch_profile(args.username)
    html = fetch_html(args.username)
    days = parse_days(html)
    svg = build_svg(days, profile, args.username)
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"Wrote {args.output} ({len(days)} days, {sum(c for _, _, c in days)} contributions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
