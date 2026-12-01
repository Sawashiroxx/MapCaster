"""Tests für das Einspielen von Updates.

Der Austausch per PowerShell läuft echt nur unter Windows (in der CI auf
windows-latest), auf anderen Systemen wird dieser Test übersprungen.
"""

import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import pytest

from mapcaster.application.updates import UpdateError
from mapcaster.infrastructure import windows_installer
from mapcaster.infrastructure.windows_installer import (
    build_command,
    installation_dir,
    launch_detached,
    prepare_update,
    remove_old_work_dirs,
)


def _make_zip(path: Path, files: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return path


VALID = {
    "MapCaster/MapCaster.exe": "neue exe",
    "MapCaster/_internal/lib.dll": "neue lib",
    "MapCaster/LICENSE.txt": "Lizenz",
}


def test_prepare_extracts_and_writes_script(tmp_path: Path) -> None:
    zip_path = _make_zip(tmp_path / "u.zip", VALID)
    work = tmp_path / "work"
    work.mkdir()

    prepared = prepare_update(zip_path, work)

    assert (prepared.source / "MapCaster.exe").read_text() == "neue exe"
    assert (prepared.source / "_internal" / "lib.dll").is_file()
    assert "param(" in prepared.script.read_text(encoding="utf-8-sig")


def test_prepare_rejects_zip_without_exe(tmp_path: Path) -> None:
    zip_path = _make_zip(tmp_path / "u.zip", {"MapCaster/LICENSE.txt": "x"})

    with pytest.raises(UpdateError, match=r"MapCaster\.exe"):
        prepare_update(zip_path, tmp_path)


def test_prepare_rejects_paths_outside_target(tmp_path: Path) -> None:
    zip_path = _make_zip(tmp_path / "u.zip", {**VALID, "../../boese.txt": "x"})
    work = tmp_path / "work"
    work.mkdir()

    with pytest.raises(UpdateError, match="Unsicherer Pfad"):
        prepare_update(zip_path, work)

    assert not (tmp_path.parent / "boese.txt").exists()


def test_prepare_rejects_broken_zip(tmp_path: Path) -> None:
    broken = tmp_path / "u.zip"
    broken.write_bytes(b"kein zip")

    with pytest.raises(UpdateError, match="entpackt"):
        prepare_update(broken, tmp_path)


def test_build_command_passes_paths_as_parameters(tmp_path: Path) -> None:
    prepared = windows_installer.PreparedUpdate(
        source=tmp_path / "neu", script=tmp_path / "s.ps1", log=tmp_path / "l.log"
    )

    without = build_command(prepared, target=tmp_path / "app", process_id=42, restart=None)
    with_restart = build_command(
        prepared, target=tmp_path / "app", process_id=42, restart=tmp_path / "app" / "x.exe"
    )

    assert without[:3] == ["powershell.exe", "-NoProfile", "-NonInteractive"]
    assert without[without.index("-ProcessId") + 1] == "42"
    assert without[without.index("-Target") + 1] == str(tmp_path / "app")
    assert "-Restart" not in without
    assert with_restart[-2:] == ["-Restart", str(tmp_path / "app" / "x.exe")]


def test_installation_dir_is_none_when_not_frozen() -> None:
    # Die Tests laufen aus dem Quellcode, nicht als .exe.
    assert installation_dir() is None


class FakeProcess:
    """Steht für den PowerShell-Prozess; legt die Logdatei an wie das Skript."""

    def __init__(self, log: Path | None, exit_code: int | None = None) -> None:
        self.log = log
        self.exit_code = exit_code
        self.killed = False

    def poll(self) -> int | None:
        if self.log is not None:
            self.log.write_text("Transcript gestartet")
        return self.exit_code

    def kill(self) -> None:
        self.killed = True


def _fake_popen(
    monkeypatch: pytest.MonkeyPatch, process: FakeProcess, calls: list[dict[str, object]]
) -> None:
    def popen(command: list[str], **kwargs: object) -> FakeProcess:
        assert "shell" not in kwargs
        calls.append({"command": command, **kwargs})
        return process

    monkeypatch.setattr("subprocess.Popen", popen)


def test_launch_returns_once_script_has_written_its_log(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[dict[str, object]] = []
    _fake_popen(monkeypatch, FakeProcess(tmp_path / "update.log"), calls)

    launch_detached(["powershell.exe", "-File", "x.ps1"], tmp_path / "update.log")

    assert calls[0]["command"] == ["powershell.exe", "-File", "x.ps1"]
    # Fensterprogramm ohne Ein-/Ausgabe: alles explizit auf DEVNULL.
    assert calls[0]["stdin"] == subprocess.DEVNULL
    assert calls[0]["stdout"] == subprocess.DEVNULL
    assert calls[0]["stderr"] == subprocess.DEVNULL


def test_launch_reports_script_that_exits_immediately(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _fake_popen(monkeypatch, FakeProcess(None, exit_code=1), [])

    with pytest.raises(UpdateError, match=r"sofort beendet \(Code 1\)"):
        launch_detached(["powershell.exe"], tmp_path / "update.log")


def test_launch_kills_script_that_never_starts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    process = FakeProcess(None)
    _fake_popen(monkeypatch, process, [])

    with pytest.raises(UpdateError, match="nicht angelaufen"):
        launch_detached(["powershell.exe"], tmp_path / "update.log", timeout=0.3)

    assert process.killed


def test_launch_error_becomes_update_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise OSError("nicht gefunden")

    monkeypatch.setattr("subprocess.Popen", broken)

    with pytest.raises(UpdateError, match=r"nicht gestartet.*nicht gefunden"):
        launch_detached(["powershell.exe"], tmp_path / "update.log")


def test_launch_retries_without_breakaway_when_job_forbids_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Unter Linux gibt es die Windows-Flags nicht, darum hier nachgebildet.
    monkeypatch.setattr("subprocess.CREATE_NO_WINDOW", 0x1, raising=False)
    monkeypatch.setattr("subprocess.CREATE_NEW_PROCESS_GROUP", 0x2, raising=False)
    monkeypatch.setattr("subprocess.CREATE_BREAKAWAY_FROM_JOB", 0x4, raising=False)
    flags_seen: list[object] = []
    process = FakeProcess(tmp_path / "update.log")

    def popen(_command: list[str], **kwargs: object) -> FakeProcess:
        flags_seen.append(kwargs["creationflags"])
        if len(flags_seen) == 1:
            raise PermissionError("Zugriff verweigert")
        return process

    monkeypatch.setattr("subprocess.Popen", popen)

    launch_detached(["powershell.exe"], tmp_path / "update.log")

    assert flags_seen == [0x7, 0x3]


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell-Austausch nur unter Windows")
def test_powershell_script_replaces_files_and_keeps_user_files(tmp_path: Path) -> None:
    target = tmp_path / "MapCaster"
    (target / "_internal").mkdir(parents=True)
    (target / "MapCaster.exe").write_text("alte exe")
    (target / "_internal" / "alt.dll").write_text("alt")
    (target / "LICENSE.txt").write_text("alt")
    (target / "meine-karte.png").write_text("gehört dem Nutzer")

    work = tmp_path / "work"
    work.mkdir()
    prepared = prepare_update(_make_zip(tmp_path / "u.zip", VALID), work)
    # Prozess-ID, die es nicht gibt: das Skript darf nicht warten oder scheitern.
    command = build_command(prepared, target=target, process_id=999_999, restart=None)

    result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)

    assert result.returncode == 0, prepared.log.read_text(encoding="utf-8", errors="replace")
    assert (target / "MapCaster.exe").read_text() == "neue exe"
    assert (target / "_internal" / "lib.dll").is_file()
    assert not (target / "_internal" / "alt.dll").exists()
    assert (target / "meine-karte.png").read_text() == "gehört dem Nutzer"
    assert not list(target.glob("*.alt"))


def test_installation_dir_is_exe_folder_when_frozen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exe = tmp_path / "MapCaster" / "MapCaster.exe"
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(exe))

    assert installation_dir() == exe.parent.resolve()


def _old_installation(tmp_path: Path) -> Path:
    target = tmp_path / "MapCaster"
    (target / "_internal").mkdir(parents=True)
    (target / "MapCaster.exe").write_text("alte exe")
    (target / "_internal" / "alt.dll").write_text("alt")
    (target / "LICENSE.txt").write_text("alt")
    # Neustart-Ersatz: schreibt eine Markierung statt MapCaster zu starten.
    (target / "neustart.cmd").write_text('@echo neu gestartet %*> "%~dp0neustart.txt"\r\n')
    return target


def _run_update(tmp_path: Path, target: Path) -> tuple[subprocess.CompletedProcess[str], Path]:
    work = tmp_path / "work"
    work.mkdir()
    prepared = prepare_update(_make_zip(tmp_path / "u.zip", VALID), work)
    command = build_command(
        prepared, target=target, process_id=999_999, restart=target / "neustart.cmd"
    )
    result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    return result, prepared.log


def _wait_for_restart(target: Path) -> bool:
    for _ in range(50):
        if (target / "neustart.txt").exists():
            return True
        time.sleep(0.2)
    return False


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell-Austausch nur unter Windows")
def test_update_waits_for_briefly_locked_files(tmp_path: Path) -> None:
    # Wie ein Virenscanner, der kurz nach dem Beenden eine DLL festhält:
    # Solange die Datei offen ist, lässt sich _internal nicht umbenennen.
    target = _old_installation(tmp_path)
    handle = (target / "_internal" / "alt.dll").open("rb")
    timer = threading.Timer(3.0, handle.close)
    timer.start()
    try:
        result, log = _run_update(tmp_path, target)
    finally:
        timer.join()

    assert result.returncode == 0, log.read_text(encoding="utf-8", errors="replace")
    assert (target / "MapCaster.exe").read_text() == "neue exe"
    assert (target / "_internal" / "lib.dll").is_file()
    assert not list(target.glob("*.alt"))
    assert "Versuch 1 fehlgeschlagen" in log.read_text(encoding="utf-8", errors="replace")
    assert _wait_for_restart(target)


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell-Austausch nur unter Windows")
def test_update_rolls_back_completely_and_restarts_old_version(tmp_path: Path) -> None:
    # Dauerhaft gesperrt: Das Update muss scheitern und genau den alten Stand
    # zurücklassen. Früher blieb hier MapCaster.exe.alt liegen und die .exe fehlte.
    target = _old_installation(tmp_path)
    with (target / "_internal" / "alt.dll").open("rb"):
        result, log = _run_update(tmp_path, target)

    text = log.read_text(encoding="utf-8", errors="replace")
    assert result.returncode == 1, text
    assert (target / "MapCaster.exe").read_text() == "alte exe"
    assert (target / "_internal" / "alt.dll").read_text() == "alt"
    assert (target / "LICENSE.txt").read_text() == "alt"
    assert not list(target.glob("*.alt"))
    assert "Update fehlgeschlagen" in text
    assert _wait_for_restart(target)
    # Die alte Fassung erfährt beim Neustart, dass das Update gescheitert ist.
    restarted = (target / "neustart.txt").read_text()
    assert "--update-failed" in restarted
    assert log.name in restarted


@pytest.mark.skipif(sys.platform != "win32", reason="Startverhalten nur unter Windows")
def test_script_started_from_windowed_app_survives_its_exit(tmp_path: Path) -> None:
    # Nachbau der echten Lage: MapCaster ist ein Fensterprogramm ohne Konsole
    # (pythonw.exe statt MapCaster.exe), startet das Skript und beendet sich
    # sofort. Das Skript muss trotzdem laufen und das Update einspielen.
    target = _old_installation(tmp_path)
    work = tmp_path / "work"
    work.mkdir()
    prepared = prepare_update(_make_zip(tmp_path / "u.zip", VALID), work)
    command = build_command(
        prepared, target=target, process_id=999_999, restart=target / "neustart.cmd"
    )
    starter = tmp_path / "starter.py"
    starter.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from mapcaster.infrastructure.windows_installer import launch_detached\n"
        "launch_detached(json.loads(sys.argv[1]), Path(sys.argv[2]))\n",
        encoding="utf-8",
    )
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    subprocess.run(
        [str(pythonw), str(starter), json.dumps(command), str(prepared.log)],
        timeout=60,
        check=True,
    )

    assert _wait_for_restart(target), (
        prepared.log.read_text(encoding="utf-8", errors="replace")
        if prepared.log.exists()
        else "keine update.log: Skript ist nie gelaufen"
    )
    assert (target / "MapCaster.exe").read_text() == "neue exe"


def test_old_work_dirs_are_removed_but_recent_and_foreign_ones_stay(tmp_path: Path) -> None:
    old, recent, foreign = (
        tmp_path / name for name in ("mapcaster-update-alt", "mapcaster-update-neu", "anderes")
    )
    for folder in (old, recent, foreign):
        folder.mkdir()
        (folder / "update.zip").write_text("x")
    two_days_ago = time.time() - 2 * 24 * 60 * 60
    for folder in (old, foreign):
        os.utime(folder, (two_days_ago, two_days_ago))

    assert remove_old_work_dirs(tmp_path) == 1

    assert not old.exists()
    assert recent.is_dir()
    assert foreign.is_dir()
