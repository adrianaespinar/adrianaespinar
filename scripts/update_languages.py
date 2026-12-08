#!/usr/bin/env python3
"""Actualiza en el README las barras de lenguajes de todos los repositorios
(públicos y privados) del usuario.

Variables de entorno:
  GH_TOKEN       Token personal con permiso `repo` (necesario para ver los privados).
  GH_USER        Usuario de GitHub (por defecto, el dueño del token).
  EXCLUDE_LANGS  Lenguajes a ignorar, separados por comas (por defecto: Markdown).
  TOP_N          Número máximo de lenguajes a mostrar (por defecto: 8).
  README_PATH    Ruta del README (por defecto: README.md).
"""

import json
import os
import re
import sys
import urllib.request
from collections import Counter

API = "https://api.github.com"
START = "<!--LANGS:START-->"
END = "<!--LANGS:END-->"
BAR_WIDTH = 25
FULL, EMPTY = "█", "░"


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


def render(totals: Counter, top_n: int) -> str:
    total = sum(totals.values())
    if total == 0:
        return "```text\nAún no hay datos de lenguajes.\n```"

    rows = totals.most_common(top_n)
    name_w = max(len(name) for name, _ in rows)
    lines = []
    for name, size in rows:
        pct = size / total * 100
        filled = round(pct / 100 * BAR_WIDTH)
        if filled == 0 and pct > 0:
            filled = 1  # que se vea algo aunque sea un porcentaje pequeño
        bar = FULL * filled + EMPTY * (BAR_WIDTH - filled)
        lines.append(f"{name:<{name_w}}  {bar}  {pct:5.1f} %")
    return "```text\n" + "\n".join(lines) + "\n```"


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
    path = os.environ.get("README_PATH", "README.md")

    repos = list_repos(user)
    totals = collect_bytes(repos, exclude)
    changed = update_readme(path, render(totals, top_n))
    print(f"{len(repos)} repositorios analizados. README {'actualizado' if changed else 'sin cambios'}.")


if __name__ == "__main__":
    main()
