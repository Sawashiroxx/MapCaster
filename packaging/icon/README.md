# Programm-Icon

| Datei | Wofür |
|---|---|
| `mapcaster.svg` | Quelle, nur diese Datei wird von Hand bearbeitet |
| `mapcaster.ico` | Icon der Windows-.exe, enthält 16, 24, 32, 48, 64, 128 und 256 px |
| `../../src/mapcaster/ui/assets/mapcaster.png` | Fenster- und Taskleisten-Icon zur Laufzeit (256 px) |

Motiv: Ein Beamer wirft von oben Licht auf den Tisch, im Lichtkegel steht ein W20 (20-seitiger Würfel) auf einer Battlemap mit Raster. Der W20 ist ein allgemeines Rollenspiel-Symbol und kein geschütztes Logo.

## Neu erzeugen nach einer Änderung an der SVG

Benötigt `rsvg-convert` (Paket `librsvg2-bin` unter Linux) und Pillow. Jede Größe wird einzeln gerendert, damit kleine Größen scharf bleiben.

```bash
for s in 16 24 32 48 64 128 256; do
  rsvg-convert -w $s -h $s packaging/icon/mapcaster.svg -o /tmp/icon-$s.png
done
python3 -c "
from PIL import Image
sizes = [16, 24, 32, 48, 64, 128, 256]
frames = [Image.open(f'/tmp/icon-{s}.png') for s in sizes]
frames[-1].save('packaging/icon/mapcaster.ico', sizes=[(s, s) for s in sizes], append_images=frames[:-1])
"
cp /tmp/icon-256.png src/mapcaster/ui/assets/mapcaster.png
```
