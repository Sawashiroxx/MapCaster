# ADR 0012: Kalibrierung, Drehung und Helligkeit je Tisch-Gerät

- **Status:** angenommen (ergänzt ADR 0009)
- **Datum:** 01.12.2026

## Kontext

Der Tisch kann ein Beamer von oben oder ein fest eingebauter Fernseher sein, auch beides im Wechsel. ADR 0009 kannte nur eine Kalibrierung. Nach einem Gerätewechsel stimmte der echte Maßstab nicht mehr, ohne dass jemand es merkte.

## Entscheidung

- `settings.json` enthält `display_profiles`: je Gerät Kalibrierung, Drehung und Helligkeit (`DisplayProfile`).
- Schlüssel ist `Display.profile_key`: Hersteller, Modell und Seriennummer, dazu die Auflösung. Fehlen die Angaben, zählt der Name des Anschlusses.
- Die Kalibrierung aus der Zeit davor (`beamer_pixels_per_inch`) übernimmt das erste Gerät im Vollbild.
- Ein unbekanntes Gerät hat keinen echten Maßstab, bis es kalibriert ist. Der Wunsch "echter Maßstab" bleibt gemerkt, falls das Kabel nur kurz ab war.

## Begründung

- Windows vergibt Namen wie `DISPLAY2` je nach Anschluss neu und taugt deshalb nicht als Schlüssel.
- Die Auflösung gehört dazu: Mit anderer Auflösung oder Skalierung stimmt die Kalibrierung nicht.
- Lieber kein echter Maßstab als ein falscher: Miniaturen passten sonst nicht auf die Felder.

## Folgen

- Jedes Gerät wird einmal kalibriert, auch nach einer Änderung der Auflösung.
- Zwei baugleiche Geräte ohne Seriennummer teilen sich ein Profil.
- Ein Profil unterscheidet nicht, wie der Beamer aufgestellt ist. Wer ihn umstellt, passt die Ecken (seit 0.17.0 Teil des Profils) und die Kalibrierung neu an.
