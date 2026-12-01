#!/usr/bin/env bash
# Baut das Arch-Paket in einem Arch-Container, installiert und startet es.
#
# Aufruf (macht die CI), nach packaging/build-linux.sh:
#   docker run --rm -v "$PWD:/work" archlinux:base-devel \
#     bash /work/packaging/arch/build-in-container.sh
# Ergebnis: dist/mapcaster-<Version>-1-x86_64.pkg.tar.zst
set -euo pipefail

pacman -Syu --noconfirm --needed ttf-dejavu xorg-server-xvfb xorg-xauth weston dbus

# makepkg läuft nicht als root.
useradd -m builder
install -d -o builder /build
install -o builder /work/packaging/arch/PKGBUILD /work/dist/MapCaster-*-linux-x86_64.tar.gz /build/
cd /build
# Abhängigkeiten prüft gleich pacman -U, deshalb hier ohne.
su builder -c "makepkg --nodeps --noconfirm"
pacman -U --noconfirm ./mapcaster-*.pkg.tar.zst
desktop="/usr/share/applications/mapcaster.desktop"
[ -f "$desktop" ] || { echo "Startmenü-Eintrag fehlt."; exit 1; }

# Startet MapCaster, wartet und prüft, ob es noch läuft und ins Log geschrieben hat.
try_start() {
  local name="$1"
  shift
  echo "== Probestart: $name"
  local log="/home/builder/.local/state/MapCaster/log/mapcaster.log"
  rm -rf /home/builder/.local/state/MapCaster /home/builder/.config/MapCaster
  local code=0
  su builder -c "export XDG_RUNTIME_DIR=/tmp/run-builder; mkdir -p -m 700 \$XDG_RUNTIME_DIR; $*" \
    >"/tmp/start-$name.txt" 2>&1 || code=$?
  cat "/tmp/start-$name.txt" /tmp/xvfb-builder.txt /tmp/weston.txt 2>/dev/null || true
  cat "$log" || { echo "Keine Logdatei."; return 1; }
  # 124: timeout hat das laufende Programm beendet, so soll es sein.
  [ "$code" -eq 124 ] || { echo "MapCaster endete selbst (Code $code)."; return 1; }
  grep -q "startet" "$log" || { echo "Start fehlt im Log."; return 1; }
  grep -q "Beamer-Fenster auf" "$log" || { echo "Kein Fenster im Log."; return 1; }
  if grep -q -E "ERROR|CRITICAL|Traceback" "$log"; then echo "Fehler im Log."; return 1; fi
}

try_start x11 "QT_QPA_PLATFORM=xcb xvfb-run -a -e /tmp/xvfb-builder.txt timeout 15 mapcaster"
# Einfache Anführungszeichen: Die Variablen gehören der Shell von "builder".
# shellcheck disable=SC2016
try_start wayland 'weston --backend=headless --socket=wl-test --idle-time=0 >/tmp/weston.txt 2>&1 & w=$!;
  sleep 3; WAYLAND_DISPLAY=wl-test QT_QPA_PLATFORM=wayland timeout 15 mapcaster; c=$?; kill $w; exit $c'

install -m644 ./mapcaster-*.pkg.tar.zst /work/dist/
echo "Fertig."
