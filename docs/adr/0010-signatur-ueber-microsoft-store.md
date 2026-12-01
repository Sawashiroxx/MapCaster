# ADR 0010: Signatur über den Microsoft Store

- **Status:** verworfen (01.12.2026)
- **Datum:** 30.11.2026

## Kontext

Windows zeigt beim ersten Start der heruntergeladenen, unsignierten `MapCaster.exe` eine SmartScreen-Warnung. Gewünscht ist ein Start ohne Warnung.

## Geprüfte Wege (Stand 30.11.2026)

| Weg | Ergebnis |
|---|---|
| Eigenes OV- oder EV-Zertifikat | Kostet jährlich. Seit 2024 behandelt Microsoft EV und OV gleich: Neue Dateien zeigen trotzdem eine Warnung, bis sie genug Downloads haben (Reputation hängt am Datei-Hash). |
| Azure Artifact Signing (früher Trusted Signing) | Für Einzelentwickler nur in USA und Kanada. |
| SignPath Foundation (kostenlos für Open Source) | Verlangt eine OSI-Lizenz. PolyForm Noncommercial (ADR 0007) ist bewusst keine. |
| Selbst signiert | Hilft nicht, Windows vertraut dem Zertifikat nicht. |
| **Microsoft Store (MSIX)** | Kostenlos für Einzelentwickler, der Store signiert selbst, laut Microsoft ohne SmartScreen-Warnung. |

## Entscheidung

- MapCaster wird zusätzlich als MSIX-Paket für den Microsoft Store gebaut (`packaging/build-msix.ps1`, Manifest nach der Microsoft-Doku zum manuellen Verpacken von Desktop-Apps).
- Das Paket ist unsigniert, der Store signiert es beim Veröffentlichen.
- Im Paket erkennt MapCaster sich über `GetCurrentPackageFullName` als Store-Version und lässt den eigenen Updater (ADR 0008) weg.
- Die ZIP-Version auf GitHub bleibt bestehen.

## Folgen

- Joshua braucht ein kostenloses Store-Konto und reicht jede Version in Partner Center ein. Microsoft prüft jede Einreichung, das dauert.
- Die Paket-Identität (Name, Herausgeber) kommt aus Partner Center und steht in `packaging/msix/store-identity.json`.
- Die CI installiert das Paket bei jedem Pull Request ohne Signatur testweise und prüft den Start.

## Nachtrag 01.12.2026: verworfen

Für das Store-Konto verlangt Microsoft eine Identitätsprüfung mit Ausweis. Das möchte Joshua nicht. Der Store-Teil (MSIX-Paket, Erkennung der Store-Version, CI-Schritte, Anleitung) wurde mit Version 0.5.2 wieder entfernt, damit kein ungenutzter Code im Projekt bleibt.

Folge: MapCaster bleibt unsigniert. Beim ersten Start einer heruntergeladenen ZIP fragt Windows nach. Abhilfe für den eigenen Rechner: in den Eigenschaften der ZIP vor dem Entpacken "Zulassen" anhaken. Updates, die MapCaster selbst lädt, tragen keine "aus dem Internet"-Markierung und lösen die Warnung normalerweise nicht aus.
