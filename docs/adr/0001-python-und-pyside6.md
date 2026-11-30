# ADR 0001: Python + PySide6 statt Java + JavaFX

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Der erste Plan sah Java 25 + JavaFX vor. Joshua will persönlich auf Python umsteigen. Gebraucht wird:

- Desktop-GUI für Windows und Linux aus einer Codebasis
- mehrere Fenster auf mehreren Bildschirmen (DM-Fenster + Beamer im Vollbild)
- später perspektivische Entzerrung für die 4-Ecken-Kalibrierung
- eine Lizenz, die zur MIT-Lizenz des Projekts passt

## Entscheidung

**Python ≥ 3.14** mit **PySide6** (offizielle Python-Anbindung von Qt, "Qt for Python").
Genutzt wird das Paket `PySide6-Essentials` (enthält QtCore, QtGui, QtWidgets) statt des vollen `PySide6`, solange keine Zusatzmodule gebraucht werden.

## Begründung

- Qt kennt mehrere Bildschirme (`QGuiApplication.screens()`, `QWidget.setScreen`).
- Qt bringt perspektivische Transformationen mit (`QTransform.quadToQuad`), passend für die spätere Kalibrierung. Wird beim Kalibrier-Feature an der Doku geprüft.
- **Lizenz:** PySide6 steht laut PyPI unter `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0`. Unter LGPL darf das Projekt MIT bleiben. **PyQt6** (Alternative) ist GPL oder kommerziell und hätte das Projekt an die GPL gebunden.
- Zum Stand 30.11.2026 aktuell: PySide6 6.12.0, Wheels für Windows x64 und Linux x86_64, `requires_python <3.16, >=3.10` (Quelle: PyPI).

## Folgen

- Ein Python-Programm braucht für Endnutzer ein Paketierungswerkzeug (z. B. PyInstaller), damit niemand Python installieren muss. Das kommt mit einem eigenen ADR, sobald ausgeliefert wird. Dabei sind die LGPL-Pflichten für die mitgelieferten Qt-Bibliotheken zu prüfen.
- Die Projektanforderungen (Java, Gradle, JUnit, Checkstyle …) gelten sinngemäß mit den Python-Werkzeugen aus ADR 0002 und 0003.
