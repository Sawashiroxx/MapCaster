# ADR 0003: Ruff und mypy für Codequalität

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Anforderung: Konventionen der Sprache einhalten, Formatierung und Linting automatisch im Build prüfen.

## Entscheidung

- **Ruff** formatiert (`ruff format`) und lintet (`ruff check`). Aktive Regelgruppen stehen in `pyproject.toml`, u. a. PEP-8-Stil, Import-Sortierung, PEP-8-Benennung, Docstrings im Google-Stil, typische Bugs.
- **mypy** im Modus `strict` prüft die Typ-Hinweise in `src` und `tests`.
- Beides läuft in der CI. Ist einer davon rot, wird nicht gemergt.

## Begründung

- Ruff ersetzt mehrere Einzelwerkzeuge (Black, isort, flake8, pydocstyle) mit einer Konfiguration.
- Strikte Typen fangen viele Fehler vor dem Start ab. Das ist der Ersatz für die Prüfung, die in Java der Compiler macht.

## Folgen

- Jede Funktion braucht Typ-Hinweise, jedes öffentliche Element einen Docstring.
- Qt-Methodennamen wie `closeEvent` verstoßen gegen die PEP-8-Benennung. Sie werden einzeln mit `# noqa: N802` markiert, weil Qt den Namen vorgibt.
