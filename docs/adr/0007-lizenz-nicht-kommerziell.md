# ADR 0007: Lizenz PolyForm Noncommercial statt MIT

- **Status:** angenommen (ersetzt die MIT-Lizenz beim Anlegen des Repos)
- **Datum:** 30.11.2026

## Kontext

Das Repo soll öffentlich werden, damit die Update-Funktion die Releases ohne Zugangsschlüssel abrufen kann. Joshua will nicht, dass andere mit MapCaster Geld verdienen, ohne dass er beteiligt ist. Die MIT-Lizenz erlaubt ausdrücklich kommerzielle Nutzung und Verkauf, passt also nicht.

## Entscheidung

**PolyForm Noncommercial License 1.0.0** (SPDX: `PolyForm-Noncommercial-1.0.0`), Text unverändert aus der SPDX-Lizenzliste, oben ergänzt um die `Required Notice` mit Joshuas Namen und eine kurze deutsche Zusammenfassung.

## Begründung

- Erlaubt Nutzen, Ändern und Weitergeben für nicht-kommerzielle Zwecke, z. B. private Spielrunden, Hobby, Lernen.
- Kommerzielle Nutzung ist von der Lizenz nicht gedeckt. Dafür braucht es eine eigene Vereinbarung mit Joshua, er kann also selbst Lizenzen verkaufen.
- Verbreitet und von SPDX geführt, also eindeutig benennbar.
- GPLv3 wurde verworfen: Sie erlaubt Verkauf, verlangt nur offengelegten Code.

## Folgen

- MapCaster ist damit **kein Open Source** im Sinne der OSI, sondern "source-available".
- Qt/PySide6 bleibt LGPL-3.0. Deren Bedingungen gelten weiter für die mitgelieferten Qt-Dateien (Programmordner mit getrennten Bibliotheken, ADR 0005).
- Bevor fremder Code (Pull Requests von anderen) aufgenommen wird, muss geklärt sein, dass Joshua ihn unter dieser Lizenz und auch kommerziell weiterlizenzieren darf.
- Hinweis: Das ist eine technische Auswahl, keine Rechtsberatung.
