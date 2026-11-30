# MapCaster in den Microsoft Store bringen

Warum der Store: Nur so startet MapCaster auf Windows **ohne SmartScreen-Warnung**. Der Store signiert das Paket kostenlos selbst. Für Einzelentwickler ist die Anmeldung kostenlos (Microsoft, seit September 2025). Andere Wege (gekauftes Zertifikat, Azure Artifact Signing, SignPath) bringen entweder weiter Warnungen, stehen Einzelpersonen in Deutschland nicht offen oder verlangen eine Open-Source-Lizenz.

Die Store-Version aktualisiert der Store. Der eingebaute Updater schaltet sich dort selbst ab (*Hilfe* zeigt dann "Updates kommen über den Microsoft Store"). Die ZIP-Version von GitHub bleibt daneben bestehen und aktualisiert sich weiter selbst.

## Einmalig: Konto und App anlegen (ca. 30 Min)

1. Auf **storedeveloper.microsoft.com** mit deinem privaten Microsoft-Konto anmelden und **Individual developer** wählen. Kostenlos.
2. In **Partner Center** unter *Apps und Spiele* eine **neue App** anlegen und den Namen **MapCaster** reservieren.
3. In der App links **Product management → Product identity** öffnen. Dort stehen drei Werte:
   - `Package/Identity/Name`
   - `Package/Identity/Publisher` (beginnt mit `CN=`)
   - `Package/Properties/PublisherDisplayName`
4. Diese drei Werte in `packaging/msix/store-identity.json` eintragen (Felder `name`, `publisher`, `publisher_display_name`), als Pull Request. Oder die Werte Claude geben. Sie sind nicht geheim, sie stehen später in jedem Paket.

## Pro Version: Paket hochladen

1. Nach dem Release liegt am GitHub-Release die Datei `MapCaster-<Version>-store-upload.msix`. Die herunterladen.
2. In Partner Center eine **neue Einreichung** (Submission) starten und unter *Pakete* die `.msix` hochladen.
3. Beim ersten Mal zusätzlich ausfüllen: Preis (kostenlos), Altersfreigabe-Fragebogen, Store-Eintrag (Beschreibung, mindestens ein Screenshot).
4. Einreichen. Microsoft prüft die App, das dauert meist einige Tage.

## Wichtig

- Die `.msix` ist absichtlich **unsigniert**. Doppelklicken und installieren geht damit nicht, sie ist nur zum Hochladen gedacht.
- Solange `store-identity.json` Platzhalter enthält, lehnt Partner Center das Paket ab. Erst die echten Werte eintragen.
- Die Paketversion ist die MapCaster-Version mit angehängtem `.0` (z. B. `0.5.0.0`). Der Store verlangt eine höhere Version als die zuletzt hochgeladene.
