#!/usr/bin/env python3
"""Genera un gráfico SVG de barras rectangulares con los lenguajes de todos los
repositorios (públicos y privados) del usuario y actualiza el README.
"""

import html
import json
import os
import re
import sys
import urllib.request
from collections import Counter

API = "https://api.github.com"
START = "<!--LANGS:START-->"
END = "<!--LANGS:END-->"

GITHUB_COLORS = {
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "Python": "#3572A5",
    "HTML": "#e34c26",
    "CSS": "#663399",
    "Jupyter Notebook": "#DA5B0B",
    "Shell": "#89e051",
    "Bash": "#89e051",
    "C": "#555555",
    "C++": "#f34b7d",
    "C#": "#178600",
    "Java": "#b07219",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    "PHP": "#4F5D95",
    "Ruby": "#701516",
    "Swift": "#F05138",
    "Kotlin": "#A97BFF",
    "Dart": "#00B4AB",
    "Vue": "#41b883",
    "Svelte": "#ff3e00",
    "Astro": "#ff5a03",
    "Dockerfile": "#384d54",
    "SQL": "#e38c00",
    "R": "#198CE7",
    "Lua": "#000080",
    "SCSS": "#c6538c",
}
DEFAULT_COLOR = "#8b949e"


def api(path: str):
    """GET a la API de GitHub devolviendo el JSON."""
    req = urllib.request.Request(
        f"{API}{path}",
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def list_repos(user: str):
    """Repos propios (públicos y privados), sin forks ni el repo del perfil."""
    repos, page = [], 1
    while True:
        batch = api(f"/user/repos?affiliation=owner&visibility=all&per_page=100&page={page}")
        if not batch:
            break
        repos.extend(batch)
        page += 1
    return [
        r for r in repos
        if not r["fork"] and r["name"].lower() != user.lower()
    ]


def collect_bytes(repos, exclude):
    totals = Counter()
    for repo in repos:
        langs = api(f"/repos/{repo['full_name']}/languages")
        for lang, size in langs.items():
            if lang not in exclude:
                totals[lang] += size
    return totals


def render_svg(totals: Counter, top_n: int) -> str:
    total = sum(totals.values())
    rows = totals.most_common(top_n) if total > 0 else []

    width = 620
    label_x = 10
    bar_x = 165
    bar_max_w = 365
    pct_x = 545
    row_h = 30
    bar_h = 14
    top_pad = 14
    height = max(50, top_pad * 2 + len(rows) * row_h)

    css_block = """  <style>
    .label { font: 600 13px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #1f2328; }
    .pct { font: 400 13px ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, monospace; fill: #656d76; }
    .track { fill: #eaeef2; }
    @media (prefers-color-scheme: dark) {
      .label { fill: #e6edf3; }
      .pct { fill: #8b949e; }
      .track { fill: #21262d; }
    }
  </style>"""

    svg_lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Lenguajes más usados">',
        css_block,
    ]

    if not rows:
        svg_lines.append(f'  <text x="{label_x}" y="30" class="label">Aún no hay datos de lenguajes.</text>')
    else:
        for i, (name, size) in enumerate(rows):
            pct = size / total * 100
            bar_w = round(pct / 100 * bar_max_w, 1)
            if bar_w < 3 and pct > 0:
                bar_w = 3.0

            color = GITHUB_COLORS.get(name, DEFAULT_COLOR)
            y_bar = top_pad + i * row_h + (row_h - bar_h) // 2
            y_text = top_pad + i * row_h + row_h // 2 + 4
            safe_name = html.escape(name)

            svg_lines.extend([
                f'  <text x="{label_x}" y="{y_text}" class="label">{safe_name}</text>',
                f'  <rect x="{bar_x}" y="{y_bar}" width="{bar_max_w}" height="{bar_h}" class="track" />',
                f'  <rect x="{bar_x}" y="{y_bar}" width="{bar_w}" height="{bar_h}" fill="{color}" />',
                f'  <text x="{pct_x}" y="{y_text}" class="pct">{pct:5.1f} %</text>',
            ])

    svg_lines.append("</svg>\n")
    return "\n".join(svg_lines)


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
    user = os.environ.get("GH_USER") or api("/user")["login"]
    exclude = {x.strip() for x in os.environ.get("EXCLUDE_LANGS", "Markdown").split(",") if x.strip()}
    top_n = int(os.environ.get("TOP_N", "8"))
    readme_path = os.environ.get("README_PATH", "README.md")
    svg_path = os.environ.get("SVG_PATH", "assets/languages.svg")

    repos = list_repos(user)
    totals = collect_bytes(repos, exclude)

    svg_changed = write_if_changed(svg_path, render_svg(totals, top_n))
    readme_changed = update_readme(readme_path, f"![Lenguajes]({svg_path})")

    print(
        f"{len(repos)} repositorios analizados. "
        f"SVG {'actualizado' if svg_changed else 'sin cambios'}, "
        f"README {'actualizado' if readme_changed else 'sin cambios'}."
    )


if __name__ == "__main__":
    main()
