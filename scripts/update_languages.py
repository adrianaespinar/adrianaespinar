#!/usr/bin/env python3
"""Genera un gráfico SVG de barras rectangulares con los lenguajes de todos los
repositorios (públicos y privados) del usuario y actualiza el README.

Variables de entorno:
  GH_TOKEN       Token personal con permiso `repo` (necesario para ver los privados).
  GH_USER        Usuario de GitHub (por defecto, el dueño del token).
  EXCLUDE_LANGS  Lenguajes a ignorar, separados por comas (por defecto: Markdown).
  TOP_N          Número máximo de lenguajes a mostrar (por defecto: 8).
  README_PATH    Ruta del README (por defecto: README.md).
  SVG_PATH       Ruta de salida del SVG (por defecto: assets/languages.svg).
"""

import html
import json
import os
import re
import sys
import urllib.request
from collections import Counter

API = "[https://api.github.com](https://api.github.com)"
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

    svg_lines = [
        f'<svg xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Lenguajes más usados">',
        "  <style>",
        "    .label { font: 600 13px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #1f2328; }",
        "    .pct { font: 400 13px ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, monospace; fill: #656d76; }",
        "    .track { fill: #eaeef2; }",
        "    @media (prefers-color-scheme: dark) {",
        "      .label { fill: #e6edf3; }",
        "      .pct { fill: #
