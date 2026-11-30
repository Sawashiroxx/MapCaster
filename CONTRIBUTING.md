# Mitarbeiten an MapCaster

## Branches

- `main` ist **immer lauffähig**. Direkt auf `main` wird nicht committet.
- Jede Arbeit läuft in einem eigenen Branch, z. B. `feat/fog-of-war` oder `fix/beamer-auswahl`.
- Übernahme nach `main` nur über einen **Pull Request**, wenn die CI grün ist.
- Technisch erzwungen wird das über ein GitHub-Ruleset. Die Vorlage liegt in
  [`.github/rulesets/main-schuetzen.json`](.github/rulesets/main-schuetzen.json):
  Löschen und Force-Push verboten, Pull Request Pflicht, alle 5 CI-Checks müssen grün
  und der Branch aktuell sein, offene Review-Kommentare müssen erledigt sein.
  Das Ruleset "main schützen" ist seit 30.11.2026 angelegt (*Settings → Rules → Rulesets*).
  **Achtung:** GitHub setzt es bei einem privaten Repo mit kostenlosem Konto nicht durch.
  Es greift erst, wenn das Repo öffentlich wird oder das Konto auf GitHub Pro geht.

## Commit-Messages: Conventional Commits

Format: `<typ>: <was sich ändert>`

| Typ | Wann |
|---|---|
| `feat` | neue Funktion |
| `fix` | Fehlerbehebung |
| `docs` | nur Dokumentation |
| `test` | nur Tests |
| `refactor` | Umbau ohne Verhaltensänderung |
| `chore` | Werkzeuge, Abhängigkeiten, Projektpflege |
| `ci` | Pipeline |

Beispiel: `feat: Fog of War mit Pinsel aufdecken`

## Versionierung

[Semantic Versioning](https://semver.org/lang/de/): `0.x.y` bis zum MVP, dann `1.0.0`.
Die Version steht **nur** in `pyproject.toml`. Jede Version bekommt einen Eintrag in `CHANGELOG.md`.

## Code-Regeln

- Stil nach [PEP 8](https://peps.python.org/pep-0008/), durchgesetzt von **Ruff** (Formatierung + Linting).
- **Typ-Hinweise überall**, geprüft von **mypy** im strikten Modus.
- **Docstrings im Google-Stil** für alle Module, Klassen und öffentlichen Funktionen.
- Namen im Code auf Englisch, Kommentare und Docstrings auf Deutsch.
- Schichten einhalten (siehe [docs/architecture.md](docs/architecture.md)): `domain` importiert nie `PySide6`, `ui` enthält keine Spiellogik.
- Kein `print()`, sondern `logging.getLogger(__name__)`.
- Keine verschluckten Exceptions: entweder sinnvoll behandeln **und loggen** oder weiterwerfen.
- Kein toter oder auskommentierter Code in `main`.
- Abhängigkeiten nur über `pyproject.toml` mit fester Version (`==`), dann `uv lock`.

## Vor jedem Push

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest --cov
```

## Definition of Done (pro Feature)

1. Code entspricht den Regeln (Ruff + mypy grün)
2. Review: Joshua prüft selbst anhand dieser Liste, Claude reviewt den Pull Request
3. Tests geschrieben und grün, Abdeckung der Logikschicht ≥ 80 %
4. Dokumentation aktualisiert (README, Handbuch, CHANGELOG, wo betroffen)
5. Über Pull Request in `main` übernommen
