# 0013: Linux-Programm mit PyInstaller, Paket für Arch

- Status: angenommen
- Datum: 2026-12-01

## Kontext

MapCaster soll auch auf CachyOS laufen (Arch-Abkömmling). ADR 0005 hatte das Linux-Paket offengelassen.

## Entscheidung

- Das Linux-Programm baut PyInstaller auf Ubuntu (`packaging/build-linux.sh`), mit denselben festen Versionen wie unter Windows.
- Das Arch-Paket (`packaging/arch/PKGBUILD`) packt dieses Programm nach `/opt/mapcaster`.
- CI und Release bauen es in einem Arch-Container, installieren es dort und starten es unter X11 und Wayland.

## Begründung

- Die Qt-Pakete von Arch sind rollend. Mit ihnen liefe MapCaster auf Versionen, die nie getestet wurden.
- Bibliotheken, die zu den Grafiktreibern passen müssen (`libstdc++`, `libwayland` u. a.), nimmt das Paket vom System. Die mitgebauten sind älter als die Treiber von Arch.

## Folgen

- Das Paket ist nicht signiert. Geladen wird es über HTTPS von GitHub.
- Kein Selbst-Update unter Linux: Dateien unter `/opt` gehören `pacman`.
- Eine eigene Paketquelle (`pacman -Syu`) und das AUR sind möglich, aber noch nicht eingerichtet.
