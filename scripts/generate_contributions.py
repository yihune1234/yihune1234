#!/usr/bin/env python3
"""Generate animated, self-hosted contribution visuals from real GitHub data.

Produces:
  - snake.svg   : an animated "contribution snake" that slithers across the
                  contribution grid (flowing glow + gentle sway), colored by
                  real activity.
  - graph.svg   : an animated GitHub-style contribution heatmap (squares pop in
                  staggered + a repeating glow sweep), from real data.

Data source: the GitHub contribution calendar
(https://github.com/users/<user>/contributions). An authenticated request is
required to obtain the calendar for a user, so a token (GITHUB_TOKEN) is used.

Run:
  python3 scripts/generate_contributions.py                 # fetch live (needs token)
  python3 scripts/generate_contributions.py --file in.html  # parse a saved contributions page
"""
import argparse
import html
import os
import re
import sys
import urllib.request
from datetime import date

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "yihune1234")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

# Dark theme, cyan/green contribution palette.
BG = "#0d1117"
LEVEL_COLORS = {0: "#161b22", 1: "#0e4429", 2: "#006d32", 3: "#26a641", 4: "#39d353"}
CYAN = "#38bdf8"
DIM = "#6e7681"


def fetch_contributions(user: str) -> str:
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={
            "User-Agent": "Mozilla/5.0",
            "Authorization": f"token {TOKEN}",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "ignore")


def parse_contributions(html_text: str):
    """Return list of (date, level) parsed from the contribution calendar."""
    pairs = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html_text)
    if not pairs:
        pairs = [(d, l) for l, d in re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html_text)]
    out = []
    for d, l in pairs:
        out.append((date.fromisoformat(d), int(l)))
    if not out:
        sys.exit("ERROR: could not parse contribution calendar. Token may be invalid/missing.")
    return out


def build_grid(data):
    """Return (cols, weekday_of_first) where cols[c][r] = level (or None)."""
    days = sorted(d for d, _ in data)
    first = days[0]
    datamap = {d: l for d, l in data}
    n_cols = (days[-1] - first).days // 7 + 1
    cols = []
    for c in range(n_cols):
        week_start = first + __import__("datetime").timedelta(days=c * 7)
        col = []
        for r in range(7):
            d = week_start + __import__("datetime").timedelta(days=r)
            col.append(datamap.get(d))
        cols.append(col)
    return cols, first


# --------------------------------------------------------------------------- #
# Animated contribution snake
# --------------------------------------------------------------------------- #
def render_snake(cols) -> str:
    left, top, cell, step = 30, 46, 11, 14
    n_cols = len(cols)
    width = left + (n_cols - 1) * step + cell + 24
    height = top + 6 * step + cell + 34

    # Build the slithering path: column by column, reversing rows each column.
    pts = []
    for c in range(n_cols):
        rows = list(range(7)) if c % 2 == 0 else list(range(6, -1, -1))
        for r in rows:
            x = left + c * step + cell / 2
            y = top + r * step + cell / 2
            pts.append((x, y))
    d = "M " + " ".join(f"{x:.1f} {y:.1f}" for x, y in pts)

    # Activity dots along the path (bright where active).
    dots = []
    for c in range(n_cols):
        for r in range(7):
            lvl = cols[c][r]
            if lvl is None or lvl == 0:
                continue
            x = left + c * step + cell / 2
            y = top + r * step + cell / 2
            rad = 2.2 + lvl * 0.9
            col = LEVEL_COLORS[lvl]
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" fill="{col}"/>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Animated contribution snake">
  <defs>
    <linearGradient id="body" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#1e3a5f"/>
      <stop offset="50%" stop-color="#22a7d8"/>
      <stop offset="100%" stop-color="#38bdf8"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3.5"/>
    </filter>
  </defs>
  <rect width="{width}" height="{height}" fill="{BG}"/>
  <text x="{left}" y="24" fill="#e6f1ff" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="15" font-weight="700">🐍 Real contribution snake</text>
  <text x="{left}" y="{height - 8}" fill="{DIM}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="11">generated daily from your real GitHub contribution calendar · animated</text>
  <g>
    <!-- gentle sway -->
    <animateTransform attributeName="transform" type="translate" values="0 0; 0 -2.5; 0 0" dur="3.2s" repeatCount="indefinite"/>
    <!-- snake body -->
    <path id="snakepath" d="{d}" fill="none" stroke="url(#body)" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" opacity="0.92"/>
    {''.join(dots)}
    <!-- flowing glow that travels along the snake -->
    <g filter="url(#soft)">
      <circle r="16" fill="url(#glow)">
        <animateMotion dur="7s" repeatCount="indefinite" rotate="auto">
          <mpath href="#snakepath"/>
        </animateMotion>
      </circle>
    </g>
  </g>
</svg>'''
    return svg


# --------------------------------------------------------------------------- #
# Animated contribution graph (heatmap)
# --------------------------------------------------------------------------- #
def render_graph(cols) -> str:
    left, top, cell, step = 30, 40, 11, 14
    n_cols = len(cols)
    width = left + n_cols * step + 16
    height = top + 7 * step + 30

    rects = []
    for c in range(n_cols):
        for r in range(7):
            lvl = cols[c][r]
            col = LEVEL_COLORS.get(lvl or 0, LEVEL_COLORS[0])
            x = left + c * step
            y = top + r * step
            # staggered fade-in per column
            begin = f"{c * 0.03:.2f}s"
            rects.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{col}">'
                f'<animate attributeName="opacity" from="0" to="1" begin="{begin}" dur="0.35s" fill="freeze"/>'
                f'</rect>'
            )

    sweep_dur = max(3.5, n_cols * 0.06)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Animated contribution graph">
  <defs>
    <linearGradient id="sweep" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.35"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0.35"/>
    </linearGradient>
    <filter id="gsoft" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="4"/>
    </filter>
  </defs>
  <rect width="{width}" height="{height}" fill="{BG}"/>
  <text x="{left}" y="24" fill="#e6f1ff" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="15" font-weight="700">📊 Real contribution graph</text>
  <text x="{left}" y="{height - 8}" fill="{DIM}" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="11">last year · animated from real data</text>
  <g>
    {''.join(rects)}
    <!-- repeating glow sweep -->
    <g filter="url(#gsoft)">
      <rect x="-{step}" y="{top - 6}" width="{step}" height="{7 * step + 12}" fill="url(#sweep)">
        <animate attributeName="x" from="-{step}" to="{left + n_cols * step}" dur="{sweep_dur:.1f}s" repeatCount="indefinite"/>
      </rect>
    </g>
  </g>
</svg>'''
    return svg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="parse a saved contributions HTML file instead of fetching")
    ap.add_argument("--user", default=USER)
    ap.add_argument("--out-dir", default=".")
    args = ap.parse_args()

    if args.file:
        html_text = open(args.file, encoding="utf-8").read()
    else:
        html_text = fetch_contributions(args.user)

    data = parse_contributions(html_text)
    cols, first = build_grid(data)
    active = sum(1 for d, l in data if l > 0)
    print(f"Parsed {len(data)} days, {active} active, {len(cols)} week-columns (from {first}).")

    snake = render_snake(cols)
    graph = render_graph(cols)

    with open(os.path.join(args.out_dir, "snake.svg"), "w", encoding="utf-8") as f:
        f.write(snake)
    with open(os.path.join(args.out_dir, "graph.svg"), "w", encoding="utf-8") as f:
        f.write(graph)
    print("Wrote snake.svg and graph.svg.")


if __name__ == "__main__":
    main()
