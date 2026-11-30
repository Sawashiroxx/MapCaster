# ADR 0002: uv für Pakete, Python-Versionen und Lockfile

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Anforderung: Abhängigkeiten nur über ein Build-Tool und mit festen Versionen. Außerdem soll auf Linux und Windows dieselbe Umgebung entstehen.

## Entscheidung

[uv](https://docs.astral.sh/uv/) (Version 0.13.x) verwaltet

- die Abhängigkeiten in `pyproject.toml` (direkte Abhängigkeiten mit `==` gepinnt),
- die exakten Versionen *aller* Pakete inkl. Unterabhängigkeiten in `uv.lock` (wird committet),
- die Python-Version (`.python-version`, `requires-python`),
- das Bauen des Pakets über das Build-Backend `uv_build`.

## Begründung

- Ein Werkzeug statt pip + venv + pip-tools.
- `uv sync --locked` bricht ab, wenn `uv.lock` nicht zu `pyproject.toml` passt. Die CI baut dadurch garantiert mit den committeten Versionen.
- Die offizielle uv-Doku beschreibt die Nutzung in GitHub Actions über `astral-sh/setup-uv`.

## Folgen

- Entwickler brauchen uv. Installation laut uv-Doku: https://docs.astral.sh/uv/getting-started/installation/
- Neue Abhängigkeit: in `pyproject.toml` eintragen, dann `uv lock`, beides committen.
