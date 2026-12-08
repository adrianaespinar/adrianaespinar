#!/usr/bin/env python3

import base64
import datetime
import html
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://wakatime.com/api/v1"
START = "<!--AI_HUMAN:START-->"
END = "<!--AI_HUMAN:END-->"


def waka_get(path: str, api_key: str):
    token = base64.b64encode(api_key.encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_daily_stats(api_key: str, days: int = 7):
    today = datetime.date.today()
    start_date = today - datetime.timedelta(days=days - 1)
    query = urllib.parse.urlencode({
        "start": start_date.isoformat(),
        "end": today.isoformat(),
    })
    payload = waka_get(f"/users/current/summaries?{query}", api_key)
    entries = []
    for day in payload.get("data", []):
        date_str = day.get("range", {}).get("date", "")
        try:
            dt = datetime.date.fromisoformat(date_str)
            label = f"{dt.strftime('%b')} {dt.day}"
        except ValueError:
            label = date_str

        grand = day.get("grand_total", {})
        h_add = int(grand.get("human_additions") or 0)
        h_del = int(grand.get("human_deletions") or 0)
        ai_add = int(grand.get("ai_additions") or 0)
        ai_del = int(grand.get("ai_deletions") or 0)

        entries.append({
            "label": label,
            "human_add": h_add,
            "human_del": h_del,
            "ai_add": ai_add,
            "ai_del": ai_del,
        })
    return entries


def nice_max(val: int) -> float:
    if val <= 0:
        return 1.2
    raw = val * 1.15
    exp = 10 ** math.floor(math.log10(raw))
    frac = raw / exp
    if frac <= 1.2:
        nice = 1.2
    elif frac <= 1.5:
        nice = 1.5
    elif frac <= 2:
        nice = 2.0
    elif frac <= 3:
        nice = 3.0
    elif frac <= 5:
        nice = 5.0
    elif frac <= 6:
        nice = 6.0
    else:
        nice = 10.0
    return nice * exp


def format_tick(val: float) -> str:
    if abs(val) < 1e-9:
        return "0"
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.1f}"


def render_svg(entries) -> str:
    width = 680
    height = 330
    left = 68
    right = 655
    top = 58
    bottom = 258
    mid_y = (top + bottom) / 2
    half_h = (bottom - top) / 2

    max_val = 0
    for e in entries:
        max_val = max(
            max_val,
            e["human_add"] + e["ai_add"],
            e["human_del"] + e["ai_del"],
        )
    limit = nice_max(max_val)

    css_block = """  <style>
    .title { font: 700 16px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #1f2328; }
    .axis { stroke: #d0d7de; stroke-width: 1; }
    .tick-text { font: 400 11px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #656d76; }
    .legend-text { font: 400 13px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #656d76; }
    @media (prefers-color-scheme: dark) {
      .title { fill: #e6edf3; }
      .axis { stroke: #30363d; }
      .tick-text { fill: #8b949e; }
      .legend-text { fill: #8b949e; }
    }
  </style>"""

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="AI vs Human by Day">',
        css_block,
        '  <text x="16" y="30" class="title">AI vs Human by Day</text>',
        f'  <line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" class="axis" />',
        f'  <line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" class="axis" />',
    ]

    # 6 pasos hacia arriba y 6 hacia abajo (como 0, 0.2, 0.4, 0.6, 0.8, 1, 1.2)
    steps = 6
    for s in range(-steps, steps + 1):
        val = (s / steps) * limit
        y = mid_y - (s / steps) * half_h
        lines.append(f'  <line x1="{left - 5}" y1="{y:.1f}" x2="{left}" y2="{y:.1f}" class="axis" />')
        lines.append(
            f'  <text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" class="tick-text">{format_tick(val)}</text>'
        )

    n = max(1, len(entries))
    col_w = (right - left) / n
    bar_w = min(26.0, col_w * 0.34)

    for i, e in enumerate(entries):
        cx = left + (i + 0.5) * col_w
        lines.append(f'  <line x1="{cx:.1f}" y1="{bottom}" x2="{cx:.1f}" y2="{bottom + 5}" class="axis" />')
        lines.append(
            f'  <text x="{cx:.1f}" y="{bottom + 21}" text-anchor="middle" class="tick-text">{html.escape(e["label"])}</text>'
        )

        bx = cx - bar_w / 2

        # Barras positivas (hacia arriba desde mid_y): Human Additions + AI Additions
        h_add_h = (e["human_add"] / limit) * half_h
        ai_add_h = (e["ai_add"] / limit) * half_h
        if h_add_h > 0:
            lines.append(
                f'  <rect x="{bx:.1f}" y="{mid_y - h_add_h:.1f}" width="{bar_w:.1f}" height="{h_add_h:.1f}" fill="#16a34a" />'
            )
        if ai_add_h > 0:
            lines.append(
                f'  <rect x="{bx:.1f}" y="{mid_y - h_add_h - ai_add_h:.1f}" width="{bar_w:.1f}" height="{ai_add_h:.1f}" fill="#86efac" />'
            )

        # Barras negativas (hacia abajo desde mid_y): Human Deletions + AI Deletions
        h_del_h = (e["human_del"] / limit) * half_h
        ai_del_h = (e["ai_del"] / limit) * half_h
        if h_del_h > 0:
            lines.append(
                f'  <rect x="{bx:.1f}" y="{mid_y:.1f}" width="{bar_w:.1f}" height="{h_del_h:.1f}" fill="#dc2626" />'
            )
        if ai_del_h > 0:
            lines.append(
                f'  <rect x="{bx:.1f}" y="{mid_y + h_del_h:.1f}" width="{bar_w:.1f}" height="{ai_del_h:.1f}" fill="#fca5a5" />'
            )

    # Leyenda inferior centrada
    legend_items = [
        ("#16a34a", "Human Additions"),
        ("#dc2626", "Human Deletions"),
        ("#86efac", "AI Additions"),
        ("#fca5a5", "AI Deletions"),
    ]
    lx = 104
    ly = 302
    for color, text in legend_items:
        lines.append(f'  <rect x="{lx}" y="{ly}" width="12" height="12" fill="{color}" />')
        lines.append(f'  <text x="{lx + 18}" y="{ly + 11}" class="legend-text">{text}</text>')
        lx += 18 + len(text) * 7.2 + 16

    lines.append("</svg>
")
    return "
".join(lines)


def write_if_changed(path: str, content: str) -> bool:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            if f.read() == content:
                return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return True


def update_readme(path: str, block: str) -> bool:
    with open(path, encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(content):
        sys.exit(f"No encuentro los marcadores {START} y {END} en {path}")

    new_content = pattern.sub(lambda _: f"{START}\n{block}\n{END}", content)
    if new_content == content:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_content)
    return True


def main():
    api_key = os.environ.get("WAKATIME_API_KEY")
    if not api_key:
        sys.exit("Falta la variable de entorno WAKATIME_API_KEY")

    readme_path = os.environ.get("README_PATH", "README.md")
    svg_path = os.environ.get("SVG_PATH", "assets/ai-vs-human.svg")
    days = int(os.environ.get("DAYS", "7"))

    entries = fetch_daily_stats(api_key, days=days)
    svg_changed = write_if_changed(svg_path, render_svg(entries))
    readme_changed = update_readme(readme_path, f"![AI vs Human by Day]({svg_path})")

    print(
        f"{len(entries)} días procesados. "
        f"SVG {'actualizado' if svg_changed else 'sin cambios'}, "
        f"README {'actualizado' if readme_changed else 'sin cambios'}."
    )


if __name__ == "__main__":
    main()
