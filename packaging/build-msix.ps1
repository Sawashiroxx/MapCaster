# Baut das Store-Paket (MSIX) aus dem fertigen Windows-Programm.
#
# Voraussetzung:  pwsh packaging/build-windows.ps1  (dist/MapCaster/ existiert)
# Aufruf:         pwsh packaging/build-msix.ps1
# Ergebnis:       dist/MapCaster-<Version>-store-upload.msix
#
# Das Paket ist unsigniert. Das ist für den Microsoft Store richtig: Der Store
# signiert es beim Veröffentlichen selbst. Zum Installieren außerhalb des
# Stores taugt es nicht.

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Test-Path "dist/MapCaster/MapCaster.exe")) {
    throw "dist/MapCaster/MapCaster.exe fehlt. Erst packaging/build-windows.ps1 ausführen."
}

$layout = "build/msix/layout"
if (Test-Path $layout) { Remove-Item $layout -Recurse -Force }
New-Item -ItemType Directory -Path $layout | Out-Null
Copy-Item -Path "dist/MapCaster/*" -Destination $layout -Recurse

Write-Host "==> Manifest und Logos"
uv run --no-sync python packaging/msix_package.py $layout
if ($LASTEXITCODE -ne 0) { throw "Manifest konnte nicht erzeugt werden." }

$version = uv run --no-sync python -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])"

# makeappx.exe kommt mit dem Windows SDK. Neueste installierte Version nehmen.
$sdkBin = Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"
$makeappx = Get-ChildItem -Path $sdkBin -Directory |
    Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
    Sort-Object { [version]$_.Name } -Descending |
    ForEach-Object { Join-Path $_.FullName "x64\makeappx.exe" } |
    Where-Object { Test-Path $_ } |
    Select-Object -First 1
if (-not $makeappx) { throw "makeappx.exe nicht gefunden. Windows SDK installieren." }

$output = "dist/MapCaster-$version-store-upload.msix"
Write-Host "==> Packen mit $makeappx"
& $makeappx pack /o /d $layout /p $output
if ($LASTEXITCODE -ne 0) { throw "makeappx ist fehlgeschlagen (Exit-Code $LASTEXITCODE)." }

Write-Host "Fertig: $output"
