"""Update unter Windows einspielen, während MapCaster sich beendet.

Ein laufendes Programm kann seine eigene .exe unter Windows nicht
überschreiben. Deshalb:

1. ZIP in einen Zwischenordner entpacken und prüfen.
2. Ein kleines PowerShell-Skript starten, das wartet, bis MapCaster beendet
   ist, dann die Programmdateien austauscht und MapCaster neu startet.
3. MapCaster beendet sich.

Ausgetauscht werden nur die Dateien und Ordner, die im Update stecken
(``MapCaster.exe``, ``_internal``, ``LICENSE.txt``). Eigene Dateien im
Programmordner bleiben liegen. Scheitert der Austausch, wird der alte Stand
zurückgeholt.
"""

import logging
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

from mapcaster.application.updates import UpdateError

logger = logging.getLogger(__name__)

APP_FOLDER = "MapCaster"
EXE_NAME = "MapCaster.exe"
SCRIPT_NAME = "mapcaster-update.ps1"

# Läuft ohne Nutzereingaben. Pfade kommen als Parameter, nicht als Text im Skript.
UPDATE_SCRIPT = r"""
param(
    [int]$ProcessId,
    [string]$Source,
    [string]$Target,
    [string]$Restart = "",
    [string]$Log
)
$ErrorActionPreference = "Stop"
Start-Transcript -Path $Log -Append | Out-Null
try {
    # Warten, bis MapCaster beendet ist (höchstens 60 Sekunden).
    $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if ($process) { $process.WaitForExit(60000) | Out-Null }
    Start-Sleep -Milliseconds 500

    $items = Get-ChildItem -LiteralPath $Source -Force
    # 1. Alte Fassung zur Seite legen (.alt), damit wir zurück können.
    foreach ($item in $items) {
        $old = Join-Path $Target $item.Name
        if (Test-Path -LiteralPath $old) {
            $backup = "$old.alt"
            if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }
            Rename-Item -LiteralPath $old -NewName ("$($item.Name).alt")
        }
    }
    try {
        # 2. Neue Fassung hineinschieben.
        foreach ($item in $items) {
            Move-Item -LiteralPath $item.FullName -Destination $Target
        }
    } catch {
        # Zurückrollen: Neues weg, Altes zurück.
        foreach ($item in $items) {
            $new = Join-Path $Target $item.Name
            $backup = "$new.alt"
            if (Test-Path -LiteralPath $backup) {
                if (Test-Path -LiteralPath $new) { Remove-Item -LiteralPath $new -Recurse -Force }
                Rename-Item -LiteralPath $backup -NewName $item.Name
            }
        }
        throw
    }
    # 3. Aufräumen.
    foreach ($item in $items) {
        $backup = Join-Path $Target "$($item.Name).alt"
        if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }
    }
    Write-Output "Update erfolgreich eingespielt."
} catch {
    Write-Output "Update fehlgeschlagen: $_"
    exit 1
} finally {
    if ($Restart) { Start-Process -FilePath $Restart }
    Stop-Transcript | Out-Null
}
"""


@dataclass(frozen=True, slots=True)
class PreparedUpdate:
    """Alles, was zum Einspielen bereitliegt.

    Attributes:
        source: Entpackter neuer Programmordner.
        script: Pfad des Update-Skripts.
        log: Logdatei des Skripts.
    """

    source: Path
    script: Path
    log: Path


def installation_dir() -> Path | None:
    """Ordner der laufenden .exe, oder ``None``, wenn nicht als .exe gestartet.

    PyInstaller setzt ``sys.frozen``. Beim Start aus dem Quellcode gibt es
    nichts auszutauschen.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent


def prepare_update(zip_path: Path, work_dir: Path) -> PreparedUpdate:
    """Entpackt das Update und legt das Skript bereit.

    Args:
        zip_path: Geprüfte ZIP-Datei.
        work_dir: Leerer Arbeitsordner (z. B. im Temp-Verzeichnis).

    Returns:
        Die vorbereiteten Pfade.

    Raises:
        UpdateError: Wenn die ZIP kaputt ist, unsichere Pfade enthält oder
            keine ``MapCaster/MapCaster.exe`` drin ist.
    """
    extract_dir = work_dir / "neu"
    try:
        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.namelist():
                # Schutz vor Pfaden wie "../../Windows/..." in der ZIP.
                resolved = (extract_dir / member).resolve()
                if not resolved.is_relative_to(extract_dir.resolve()):
                    msg = f"Unsicherer Pfad in der Update-Datei: {member}"
                    raise UpdateError(msg)
            archive.extractall(extract_dir)
    except (zipfile.BadZipFile, OSError) as error:
        msg = f"Update-Datei kann nicht entpackt werden: {error}"
        raise UpdateError(msg) from error

    source = extract_dir / APP_FOLDER
    if not (source / EXE_NAME).is_file():
        msg = f"In der Update-Datei fehlt {APP_FOLDER}/{EXE_NAME}."
        raise UpdateError(msg)

    script = work_dir / SCRIPT_NAME
    script.write_text(UPDATE_SCRIPT, encoding="utf-8-sig")
    return PreparedUpdate(source=source, script=script, log=work_dir / "update.log")


def build_command(
    prepared: PreparedUpdate, target: Path, process_id: int, restart: Path | None
) -> list[str]:
    """Baut den Aufruf des Update-Skripts.

    Args:
        prepared: Ergebnis von :func:`prepare_update`.
        target: Programmordner, der aktualisiert wird.
        process_id: Prozess-ID von MapCaster, auf dessen Ende gewartet wird.
        restart: Programm, das danach gestartet wird, oder ``None``.

    Returns:
        Befehl als Liste (für ``subprocess``, ohne Shell).
    """
    command = [
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(prepared.script),
        "-ProcessId",
        str(process_id),
        "-Source",
        str(prepared.source),
        "-Target",
        str(target),
        "-Log",
        str(prepared.log),
    ]
    if restart is not None:
        command += ["-Restart", str(restart)]
    return command


def launch_detached(command: list[str]) -> None:
    """Startet das Update-Skript losgelöst, damit es MapCaster überlebt.

    Args:
        command: Ergebnis von :func:`build_command`.

    Raises:
        UpdateError: Wenn das Skript nicht gestartet werden kann.
    """
    # Diese Flags gibt es nur unter Windows. DETACHED_PROCESS: eigener Prozess
    # ohne Konsolenfenster, läuft weiter, wenn MapCaster sich beendet.
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
    )
    try:
        subprocess.Popen(command, creationflags=flags, close_fds=True)
    except OSError as error:
        msg = f"Update-Skript konnte nicht gestartet werden: {error}"
        raise UpdateError(msg) from error
    logger.info("Update-Skript gestartet, MapCaster beendet sich.")
