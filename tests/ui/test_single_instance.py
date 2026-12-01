"""Tests für die Sperre gegen Doppelstart."""

import subprocess
import sys
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.single_instance import SingleInstance


def test_second_start_is_refused_and_activates_the_first(qtbot: QtBot, tmp_path: Path) -> None:
    lock_file = tmp_path / "cfg" / "mapcaster.lock"
    first = SingleInstance(lock_file)
    second = SingleInstance(lock_file)
    assert first.acquire()
    first.listen()

    assert not second.acquire()
    with qtbot.waitSignal(first.activated, timeout=5000):
        assert second.notify_running()

    first.release()
    assert second.acquire()
    second.release()


def test_notify_without_listener_fails(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mapcaster.ui.single_instance.NOTIFY_TIMEOUT_MS", 100)

    assert not SingleInstance(tmp_path / "mapcaster.lock").notify_running()


def test_lock_of_a_crashed_process_is_taken_over(qtbot: QtBot, tmp_path: Path) -> None:
    lock_file = tmp_path / "mapcaster.lock"
    code = (
        "import os, sys\n"
        "from pathlib import Path\n"
        "from mapcaster.ui.single_instance import SingleInstance\n"
        "instance = SingleInstance(Path(sys.argv[1]))\n"
        "assert instance.acquire()\n"
        "os._exit(0)\n"  # ohne Aufräumen, wie bei einem Absturz
    )
    subprocess.run([sys.executable, "-c", code, str(lock_file)], check=True, timeout=60)
    assert lock_file.exists()

    instance = SingleInstance(lock_file)

    assert instance.acquire()
    instance.release()


def test_unusable_lock_file_does_not_prevent_starting(qtbot: QtBot, tmp_path: Path) -> None:
    blocker = tmp_path / "datei"
    blocker.write_text("kein Ordner")

    assert SingleInstance(blocker / "mapcaster.lock").acquire()


def test_bring_to_front_restores_a_minimized_window(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    window.showMinimized()

    window.bring_to_front()

    assert not window.isMinimized()
    assert window.isVisible()
