#!/usr/bin/env bash
# Baut MapCaster als Linux-Programm (Ordner, gepackt als tar.gz).
#
# Aufruf aus dem Projektordner:   bash packaging/build-linux.sh
# Ergebnis:                       dist/MapCaster-<Version>-linux-x86_64.tar.gz
#
# Optionen wie in build-windows.ps1 (dort erklärt).
set -euo pipefail
cd "$(dirname "$0")/.."

uv sync --locked --group build
version="$(uv run --no-sync python -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")"

uv run --no-sync pyinstaller \
    --noconfirm --clean \
    --onedir --windowed \
    --name MapCaster \
    --specpath build \
    --copy-metadata mapcaster \
    --collect-data mapcaster \
    src/mapcaster/__main__.py

# Die Lizenz verlangt, dass jeder Empfänger den Lizenztext bekommt.
cp LICENSE dist/MapCaster/LICENSE.txt
cp packaging/icon/mapcaster.svg packaging/arch/mapcaster.desktop dist/MapCaster/

tar -C dist -czf "dist/MapCaster-${version}-linux-x86_64.tar.gz" MapCaster
echo "Fertig: dist/MapCaster-${version}-linux-x86_64.tar.gz"
