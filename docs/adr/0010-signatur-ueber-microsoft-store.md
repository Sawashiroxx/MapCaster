# ADR 0010: Signatur über den Microsoft Store

- **Status:** angenommen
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
