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
    rows = totals.most_common
