name: Actualizar AI vs Human

on:
  schedule:
    - cron: "0 */4 * * *"
  workflow_dispatch:
  push:
    paths:
      - "scripts/update_ai_human.py"
      - ".github/workflows/update-ai-human.yml"

permissions:
  contents: write

concurrency:
  group: update-ai-human
  cancel-in-progress: true

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Generar gráfico AI vs Human y actualizar README
        run: python scripts/update_ai_human.py
        env:
          WAKATIME_API_KEY: ${{ secrets.WAKATIME }}
          SVG_PATH: "assets/ai-vs-human.svg"
          DAYS: "7"

      - name: Commit si hay cambios
        run: |
          git add README.md assets/ai-vs-human.svg
          if git diff --cached --quiet; then
            echo "Sin cambios"
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "chore: actualizar gráfica AI vs Human"
          git push
