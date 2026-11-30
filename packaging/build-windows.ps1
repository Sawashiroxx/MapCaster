# Baut MapCaster als Windows-Programm (Ordner mit MapCaster.exe).
#
# Aufruf aus dem Projektordner:   pwsh packaging/build-windows.ps1
# Ergebnis:                       dist/MapCaster/MapCaster.exe
#
# Dieselbe Datei nutzt die CI (.github/workflows/ci.yml), damit lokal und in
# der Pipeline exakt gleich gebaut wird.

$ErrorActionPreference = "Stop"

# Immer vom Projektordner aus arbeiten, egal von wo das Skript gestartet wird.
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Step([string]$Description, [scriptblock]$Command) {
    Write-Host "==> $Description"
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Fehlgeschlagen: $Description (Exit-Code $LASTEXITCODE)"
    }
}

Invoke-Step "Abhängigkeiten exakt nach uv.lock installieren (inkl. PyInstaller)" {
    uv sync --locked --group build
}

# Optionen laut PyInstaller-Doku (https://pyinstaller.org/en/stable/usage.html):
#   --onedir         ein Ordner statt einer einzelnen Datei; die Qt-Bibliotheken
#                    liegen als eigene Dateien daneben
#   --windowed       kein Konsolenfenster; Logs gehen nur in die Logdatei
#   --copy-metadata  nötig, damit die Versionsnummer im Programm ankommt
#   --specpath build die erzeugte .spec-Datei landet im (ignorierten) build-Ordner
#   --icon           Icon der .exe (Quelle: packaging/icon/mapcaster.svg)
#   --collect-data   nimmt die Paketdaten mit (Fenster-Icon in mapcaster/ui/assets)
# Absoluter Pfad: Die erzeugte .spec-Datei rechnet das Skript auf den
# build-Ordner um, übernimmt den Icon-Pfad aber unverändert. Absolut ist eindeutig.
$icon = (Resolve-Path "packaging/icon/mapcaster.ico").Path

Invoke-Step "MapCaster.exe bauen" {
    uv run pyinstaller `
        --noconfirm --clean `
        --onedir --windowed `
        --name MapCaster `
        --specpath build `
        --copy-metadata mapcaster `
        --collect-data mapcaster `
        --icon $icon `
        src/mapcaster/__main__.py
}

# Die Lizenz verlangt, dass jeder Empfänger den Lizenztext bekommt.
Copy-Item LICENSE dist/MapCaster/LICENSE.txt

Write-Host "Fertig: dist/MapCaster/MapCaster.exe"
