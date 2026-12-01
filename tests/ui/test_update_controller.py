"""Tests für den Update-Ablauf in der Oberfläche (ohne Netzwerk, ohne echte Installation)."""

import os
import threading
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

from mapcaster import __version__
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.updates import ReleaseInfo, UpdateError
from mapcaster.domain.version import Version
from mapcaster.infrastructure.windows_installer import PreparedUpdate
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.update_controller import InstallSteps, UpdateController

NEW = ReleaseInfo(
    version=Version(0, 2, 0),
    page_url="https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.2.0",
    notes="- Fog of War",
    download_url="https://github.com/Sawashiroxx/MapCaster/releases/download/v0.2.0/x.zip",
    download_size=123,
    sha256="c" * 64,
)


class Feed:
    def __init__(self, release: ReleaseInfo | None, *, fail: bool = False) -> None:
        self.release = release
        self.fail = fail
        self.gate: threading.Event | None = None

    def latest(self) -> ReleaseInfo:
        if self.gate is not None:
            self.gate.wait(5)
        if self.fail:
            msg = "offline"
            raise UpdateError(msg)
        return self.release or ReleaseInfo(
            version=Version(0, 1, 0),
            page_url="",
            notes="",
            download_url="",
            download_size=1,
            sha256="0" * 64,
        )


class Recorder:
    """Ersetzt Dialoge und Installationsschritte und schreibt mit, was passiert."""

    def __init__(self, tmp_path: Path, *, answer: bool = True) -> None:
        self.tmp_path = tmp_path
        self.answer = answer
        self.questions: list[str] = []
        self.infos: list[str] = []
        self.errors: list[str] = []
        self.opened: list[str] = []
        self.downloads: list[tuple[object, ...]] = []
        self.launched: list[list[str]] = []
        self.quit_calls = 0
        self.install_dir: Path | None = tmp_path / "MapCaster"
        self.download_error: str | None = None
        self.prepare_error: str | None = None
        self.launch_error: str | None = None
        self.launched_logs: list[Path] = []

    def attach(self, window: DmWindow, monkeypatch: pytest.MonkeyPatch) -> None:
        def ask(_title: str, text: str, _details: str = "") -> bool:
            self.questions.append(text)
            return self.answer

        monkeypatch.setattr(window, "ask_yes_no", ask)
        monkeypatch.setattr(window, "show_info", self.infos.append)
        monkeypatch.setattr(window, "show_error", self.errors.append)

    def download(self, url: str, target: Path, size: int, sha: str, progress: object) -> Path:
        self.downloads.append((url, target.name, size, sha))
        if self.download_error:
            raise UpdateError(self.download_error)
        assert callable(progress)
        progress(size, size)
        return target

    def prepare(self, zip_path: Path, work_dir: Path) -> PreparedUpdate:
        if self.prepare_error:
            raise UpdateError(self.prepare_error)
        return PreparedUpdate(
            source=work_dir / "neu", script=work_dir / "s.ps1", log=work_dir / "l"
        )

    def launch(self, command: list[str], log: Path) -> None:
        self.launched_logs.append(log)
        if self.launch_error:
            raise UpdateError(self.launch_error)
        self.launched.append(command)

    def steps(self) -> InstallSteps:
        return InstallSteps(
            installation_dir=lambda: self.install_dir,
            download=self.download,
            prepare=self.prepare,
            launch=self.launch,
            open_url=self.opened.append,
        )

    def quit(self) -> None:
        self.quit_calls += 1


def _setup(
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    feed: Feed,
    *,
    answer: bool = True,
) -> tuple[UpdateController, Recorder]:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    recorder = Recorder(tmp_path, answer=answer)
    recorder.attach(window, monkeypatch)
    controller = UpdateController(window, feed, "0.1.0", recorder.quit, recorder.steps())
    return controller, recorder


def _run(qtbot: QtBot, controller: UpdateController, *, manual: bool) -> None:
    with qtbot.waitSignal(controller.check_finished, timeout=5000):
        controller.check(manual=manual)


def test_manual_check_reports_up_to_date(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(None))

    _run(qtbot, controller, manual=True)

    assert rec.infos == ["Du hast die neueste Version (0.1.0)."]
    assert rec.questions == []


def test_automatic_check_stays_silent_when_up_to_date(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(None))

    _run(qtbot, controller, manual=False)

    assert rec.infos == []
    assert rec.errors == []


@pytest.mark.parametrize(("manual", "expected_errors"), [(True, ["offline"]), (False, [])])
def test_errors_are_shown_only_for_manual_check(
    qtbot: QtBot,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    manual: bool,
    expected_errors: list[str],
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(None, fail=True))

    _run(qtbot, controller, manual=manual)

    assert rec.errors == expected_errors


def test_declined_update_downloads_nothing(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW), answer=False)

    _run(qtbot, controller, manual=False)

    assert "0.2.0" in rec.questions[0]
    assert "0.1.0" in rec.questions[0]
    assert rec.downloads == []
    assert rec.quit_calls == 0


def test_not_installed_opens_release_page(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))
    rec.install_dir = None

    _run(qtbot, controller, manual=True)

    assert rec.opened == [NEW.page_url]
    assert rec.downloads == []
    assert rec.quit_calls == 0


def test_accepted_update_downloads_installs_and_quits(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))

    _run(qtbot, controller, manual=False)

    assert rec.downloads == [(NEW.download_url, "update.zip", NEW.download_size, NEW.sha256)]
    assert len(rec.launched) == 1
    command = rec.launched[0]
    assert command[command.index("-ProcessId") + 1] == str(os.getpid())
    assert command[command.index("-Target") + 1] == str(tmp_path / "MapCaster")
    assert command[command.index("-Restart") + 1] == str(tmp_path / "MapCaster" / "MapCaster.exe")
    assert rec.quit_calls == 1
    assert rec.errors == []


def test_update_is_cancelled_when_closing_is_refused(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, recorder = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))
    window = controller.parent()
    assert isinstance(window, DmWindow)
    window.add_close_guard(lambda: False)

    _run(qtbot, controller, manual=True)

    assert recorder.launched == []
    assert recorder.quit_calls == 0
    assert "abgebrochen" in recorder.infos[-1]


def test_download_error_is_shown_and_nothing_installed(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))
    rec.download_error = "Prüfsumme stimmt nicht"

    _run(qtbot, controller, manual=False)

    assert len(rec.errors) == 1
    assert "Prüfsumme stimmt nicht" in rec.errors[0]
    assert rec.launched == []
    assert rec.quit_calls == 0


def test_install_error_is_shown_and_app_keeps_running(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))
    rec.prepare_error = "In der Update-Datei fehlt MapCaster/MapCaster.exe."

    _run(qtbot, controller, manual=False)

    assert "fehlt MapCaster/MapCaster.exe" in rec.errors[0]
    assert rec.launched == []
    assert rec.quit_calls == 0


def test_script_that_does_not_start_keeps_app_open(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Früher beendete sich MapCaster blind, auch wenn das Skript nie lief.
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, Feed(NEW))
    rec.launch_error = "Update-Skript ist nicht angelaufen (keine Logdatei)."

    _run(qtbot, controller, manual=False)

    assert "nicht angelaufen" in rec.errors[0]
    assert rec.launched_logs[0].name == "l"
    assert rec.quit_calls == 0


def test_second_check_while_running_is_ignored(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    feed = Feed(None)
    feed.gate = threading.Event()
    controller, rec = _setup(qtbot, monkeypatch, tmp_path, feed)

    with qtbot.waitSignal(controller.check_finished, timeout=5000):
        controller.check(manual=True)
        controller.check(manual=True)  # läuft schon: wird ignoriert
        feed.gate.set()

    qtbot.wait(100)
    assert len(rec.infos) == 1


def _help_action(window: DmWindow, text: str) -> QAction:
    actions = [a for a in window.findChildren(QAction) if a.text() == text]
    assert len(actions) == 1, text
    return actions[0]


def test_help_menu_signals(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID, check_for_updates=False)
    qtbot.addWidget(window)
    auto = _help_action(window, "Beim &Start nach Updates suchen")

    assert auto.isCheckable()
    assert not auto.isChecked()
    with qtbot.waitSignal(window.auto_update_toggled, timeout=1000) as blocker:
        auto.trigger()
    assert blocker.args == [True]
    with qtbot.waitSignal(window.update_check_requested, timeout=1000):
        _help_action(window, "Nach &Updates suchen …").trigger()


def test_about_shows_version_and_license(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    shown: list[str] = []
    monkeypatch.setattr(QMessageBox, "about", lambda _p, _t, text: shown.append(text))

    _help_action(window, "Ü&ber MapCaster").trigger()

    assert f"MapCaster {__version__}" in shown[0]
    assert "PolyForm Noncommercial" in shown[0]


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_closing_mapcaster_during_check_does_not_crash_thread(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    feed = Feed(None)
    feed.gate = threading.Event()
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    recorder = Recorder(tmp_path)
    recorder.attach(window, monkeypatch)
    controller = UpdateController(window, feed, "0.1.0", recorder.quit, recorder.steps())
    errors: list[BaseException] = []
    monkeypatch.setattr(threading, "excepthook", lambda args: errors.append(args.exc_value))

    controller.check(manual=True)
    # MapCaster wird geschlossen, während die Prüfung noch läuft.
    shiboken6.delete(window)
    feed.gate.set()
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and thread.daemon:
            thread.join(timeout=5)

    assert errors == []
    assert recorder.infos == []
