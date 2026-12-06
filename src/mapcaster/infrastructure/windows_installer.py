"""Update unter Windows einspielen, während MapCaster sich beendet.

Ein laufendes Programm kann seine eigene .exe unter Windows nicht
überschreiben. Deshalb:

1. ZIP in einen Zwischenordner entpacken und prüfen.
2. Ein kleines PowerShell-Skript starten, das wartet, bis MapCaster beendet
   ist, dann die Programmdateien austauscht und MapCaster neu startet.
3. MapCaster beendet sich.

Ausgetauscht werden nur die Dateien und Ordner, die im Update stecken
(``MapCaster.exe``, ``_internal``, ``LICENSE.txt``). Eigene Dateien im
Programmordner bleiben liegen. Gesperrte Dateien (Virenscanner, Suchindex)
werden mehrmals versucht. Scheitert der Austausch trotzdem, wird jeder
schon gemachte Schritt zurückgenommen und die alte Fassung neu gestartet.
"""

import logging
import os
import shutil
import subprocess
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

from mapcaster.application.updates import UpdateError

logger = logging.getLogger(__name__)

APP_FOLDER = "MapCaster"
EXE_NAME = "MapCaster.exe"
SCRIPT_NAME = "mapcaster-update.ps1"
# PowerShell braucht auf ausgelasteten Rechnern (Virenscanner, Kaltstart) mal
# deutlich länger als 15 s; dann brach das Update ab, obwohl es gleich angelaufen wäre.
START_TIMEOUT_SECONDS = 45.0
WORK_DIR_PREFIX = "mapcaster-update-"
# Jüngere Arbeitsordner können noch zu einem laufenden Update gehören.
WORK_DIR_MAX_AGE_SECONDS = 24 * 60 * 60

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

# Kurz nach dem Beenden halten Virenscanner oder Suchindex oft noch Dateien
# fest. Darum jeden Schritt mehrmals versuchen (20 x 0,5 s).
function Invoke-WithRetry([scriptblock]$Action, [string]$What) {
    for ($attempt = 1; $attempt -le 20; $attempt++) {
        try { & $Action; return }
        catch {
            if ($attempt -eq 20) { throw }
            Write-Output "Versuch $attempt fehlgeschlagen ($What): $_"
            Start-Sleep -Milliseconds 500
        }
    }
}

$renamed = @()   # alte Teile, die schon als .alt zur Seite gelegt wurden
$placed = @()    # neue Teile, die schon im Programmordner liegen
$exitCode = 0
try {
    # Warten, bis MapCaster beendet ist (höchstens 60 Sekunden).
    $process = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
    if ($process -and -not $process.WaitForExit(60000)) {
        # Läuft noch: nichts austauschen und nicht ein zweites Mal starten.
        $Restart = ""
        throw "MapCaster wurde nicht beendet."
    }
    Start-Sleep -Milliseconds 500

    $items = Get-ChildItem -LiteralPath $Source -Force
    # 1. Alte Fassung zur Seite legen (.alt), damit wir zurück können.
    foreach ($item in $items) {
        $old = Join-Path $Target $item.Name
        if (Test-Path -LiteralPath $old) {
            $backup = "$old.alt"
            Invoke-WithRetry -What "alte Sicherung $($item.Name).alt entfernen" -Action {
                if (Test-Path -LiteralPath $backup) {
                    Remove-Item -LiteralPath $backup -Recurse -Force
                }
            }
            Invoke-WithRetry -What "$($item.Name) zur Seite legen" -Action {
                Rename-Item -LiteralPath $old -NewName ("$($item.Name).alt")
            }
            $renamed += $item.Name
        }
    }
    # 2. Neue Fassung hineinschieben.
    foreach ($item in $items) {
        Invoke-WithRetry -What "$($item.Name) einsetzen" -Action {
            Move-Item -LiteralPath $item.FullName -Destination $Target
        }
        $placed += $item.Name
    }
    # 3. Aufräumen. Bleibt eine .alt-Sicherung liegen, schadet das nicht.
    foreach ($name in $renamed) {
        $backup = Join-Path $Target "$name.alt"
        try { Remove-Item -LiteralPath $backup -Recurse -Force }
        catch { Write-Output "Sicherung $name.alt bleibt liegen: $_" }
    }
    Write-Output "Update erfolgreich eingespielt."
} catch {
    Write-Output "Update fehlgeschlagen: $_"
    $exitCode = 1
    # Zurückrollen: alles Neue weg, alles Alte zurück, in jedem Schritt.
    foreach ($name in $placed) {
        $new = Join-Path $Target $name
        try {
            Invoke-WithRetry -What "$name entfernen" -Action {
                if (Test-Path -LiteralPath $new) { Remove-Item -LiteralPath $new -Recurse -Force }
            }
        } catch { Write-Output "Zurückrollen: $name ließ sich nicht entfernen: $_" }
    }
    foreach ($name in $renamed) {
        $backup = Join-Path $Target "$name.alt"
        try {
            Invoke-WithRetry -What "$name zurückholen" -Action {
                Rename-Item -LiteralPath $backup -NewName $name
            }
        } catch { Write-Output "Zurückrollen: $name.alt ließ sich nicht zurückholen: $_" }
    }
} finally {
    # Neu starten, was jetzt da ist: die neue Fassung oder die zurückgeholte alte.
    if ($Restart) {
        if (Test-Path -LiteralPath $Restart) {
            try {
                if ($exitCode -eq 0) { Start-Process -FilePath $Restart }
                else {
                    # MapCaster meldet den Fehler nach dem Neustart.
                    Start-Process -FilePath $Restart -ArgumentList '--update-failed', "`"$Log`""
                }
            }
            catch { Write-Output "Neustart fehlgeschlagen: $_" }
        } else {
            Write-Output "Neustart nicht möglich, $Restart fehlt."
        }
    }
    Stop-Transcript | Out-Null
}
exit $exitCode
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


def remove_old_work_dirs(temp_dir: Path, max_age: float = WORK_DIR_MAX_AGE_SECONDS) -> int:
    """Löscht Arbeitsordner früherer Updates (je rund 45 bis 150 MB).

    Args:
        temp_dir: Ordner, in dem die Arbeitsordner liegen.
        max_age: Nur ältere Ordner löschen (Sekunden).

    Returns:
        Anzahl gelöschter Ordner.
    """
    removed = 0
    for path in temp_dir.glob(f"{WORK_DIR_PREFIX}*"):
        try:
            if path.is_dir() and time.time() - path.stat().st_mtime > max_age:
                shutil.rmtree(path)
                removed += 1
        except OSError as error:
            logger.warning("Alter Update-Ordner bleibt liegen: %s", error)
    if removed:
        logger.info("%d alte Update-Ordner gelöscht.", removed)
    return removed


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


def launch_detached(command: list[str], log: Path, timeout: float = START_TIMEOUT_SECONDS) -> None:
    """Startet das Update-Skript losgelöst und prüft, dass es wirklich läuft.

    Das Skript legt als Erstes seine Logdatei an. Erst wenn sie da ist, darf
    MapCaster sich beenden. Vorher hat MapCaster sich blind beendet, und wenn
    das Skript nicht anlief, passierte einfach nichts.

    Args:
        command: Ergebnis von :func:`build_command`.
        log: Logdatei, die das Skript beim Start anlegt.
        timeout: So lange wird höchstens auf die Logdatei gewartet (Sekunden).

    Raises:
        UpdateError: Wenn das Skript nicht startet, sofort abbricht oder
            innerhalb von ``timeout`` keine Logdatei anlegt.
    """
    process = _start_process(command)
    deadline = time.monotonic() + timeout
    while not log.exists():
        exit_code = process.poll()
        if exit_code is not None:
            msg = f"Update-Skript hat sich sofort beendet (Code {exit_code})."
            raise UpdateError(msg)
        if time.monotonic() > deadline:
            process.kill()
            msg = "Update-Skript ist nicht angelaufen (keine Logdatei)."
            raise UpdateError(msg)
        time.sleep(0.1)
    logger.info("Update-Skript läuft, MapCaster beendet sich.")


def _start_process(command: list[str]) -> subprocess.Popen[bytes]:
    """Startet PowerShell unsichtbar und unabhängig von MapCaster.

    - ``CREATE_NO_WINDOW``: PowerShell bekommt eine eigene, versteckte Konsole.
      Ohne Konsole (``DETACHED_PROCESS``) lief das Skript aus der .exe heraus
      nicht an.
    - ``CREATE_BREAKAWAY_FROM_JOB``: Läuft MapCaster in einem Windows-Job, der
      beim Beenden alle Kindprozesse mitnimmt, löst sich das Skript davon. Lässt
      der Job das nicht zu, wird ohne diese Option gestartet.
    - Ein-/Ausgabe auf ``DEVNULL``: MapCaster hat als Fensterprogramm keine.
    """
    base = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
    )
    breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    attempts = [base | breakaway, base] if breakaway else [base]
    last_error = OSError("kein Startversuch")
    for flags in attempts:
        try:
            return _popen(command, flags)
        except OSError as error:
            logger.warning("Start mit Flags %#x abgelehnt: %s", flags, error)
            last_error = error
    msg = f"Update-Skript konnte nicht gestartet werden: {last_error}"
    raise UpdateError(msg) from last_error


def _popen(command: list[str], flags: int) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        command,
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )


def install_from_zip(zip_path: Path, work_dir: Path, target: Path) -> None:
    """Spielt ein Update aus einer vorhandenen ZIP ein (ohne Download).

    Für ``MapCaster.exe --install-update <zip>``: offline aktualisieren und
    in der CI die echte .exe ein Update auf sich selbst einspielen lassen.

    Args:
        zip_path: ZIP aus einem MapCaster-Release.
        work_dir: Leerer Arbeitsordner.
        target: Programmordner, der aktualisiert wird.

    Raises:
        UpdateError: Wenn die ZIP ungültig ist oder das Skript nicht anläuft.
    """
    prepared = prepare_update(zip_path, work_dir)
    command = build_command(
        prepared, target=target, process_id=os.getpid(), restart=target / EXE_NAME
    )
    launch_detached(command, prepared.log)
