"""Tests für die Logging-Einrichtung."""

import logging
import sys
import threading
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

from mapcaster.logging_setup import (
    LOG_BACKUP_COUNT,
    MAX_LOG_BYTES,
    configure_logging,
    log_unhandled_exceptions,
)


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    # Die Tests verändern den globalen Root-Logger; danach wieder aufräumen.
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        handler.close()
    root.handlers, root.level = saved_handlers, saved_level


def _flush_all() -> None:
    for handler in logging.getLogger().handlers:
        handler.flush()


def test_writes_to_log_file_and_respects_level(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "mapcaster.log"

    configure_logging("INFO", log_file)
    logging.getLogger("mapcaster.test").info("Hallo Tisch")
    logging.getLogger("mapcaster.test").debug("Zu leise")
    _flush_all()

    content = log_file.read_text(encoding="utf-8")
    assert "Hallo Tisch" in content
    assert "mapcaster.test" in content
    assert "Zu leise" not in content


def test_log_file_rotates_with_size_limit(tmp_path: Path) -> None:
    configure_logging("INFO", tmp_path / "mapcaster.log")

    file_handlers = [h for h in logging.getLogger().handlers if isinstance(h, RotatingFileHandler)]
    assert len(file_handlers) == 1
    assert Path(file_handlers[0].baseFilename) == tmp_path / "mapcaster.log"
    assert file_handlers[0].maxBytes == MAX_LOG_BYTES
    assert file_handlers[0].backupCount == LOG_BACKUP_COUNT


def test_without_log_file_only_console() -> None:
    configure_logging("WARNING", None)

    root = logging.getLogger()
    assert root.level == logging.WARNING
    assert len(root.handlers) == 1
    assert not isinstance(root.handlers[0], RotatingFileHandler)


def test_calling_twice_does_not_duplicate_handlers(tmp_path: Path) -> None:
    # main() richtet das Logging zweimal ein (vor und nach dem Laden der Einstellungen).
    log_file = tmp_path / "mapcaster.log"
    configure_logging("INFO", log_file)
    configure_logging("DEBUG", log_file)

    root = logging.getLogger()
    file_handlers = [h for h in root.handlers if isinstance(h, RotatingFileHandler)]
    console_handlers = [h for h in root.handlers if not isinstance(h, RotatingFileHandler)]
    assert len(file_handlers) == 1
    assert len(console_handlers) == 1
    assert Path(file_handlers[0].baseFilename) == log_file
    assert root.level == logging.DEBUG


def test_unwritable_log_file_falls_back_to_console_and_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Eine Datei, wo eigentlich der Log-Ordner hin müsste: Ordner anlegen schlägt fehl.
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")

    configure_logging("INFO", blocker / "mapcaster.log")

    handlers = logging.getLogger().handlers
    assert len(handlers) == 1
    assert not isinstance(handlers[0], RotatingFileHandler)
    # Der Fehler darf nicht verschluckt werden, er muss in der Konsole stehen.
    assert "kann nicht geöffnet werden" in capsys.readouterr().err


def test_without_console_logs_only_to_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # So sieht es in der Windows-.exe ohne Konsolenfenster aus: kein stderr.
    monkeypatch.setattr("sys.stderr", None)
    log_file = tmp_path / "mapcaster.log"

    configure_logging("INFO", log_file)
    logging.getLogger("mapcaster.test").info("ohne Konsole")
    _flush_all()

    handlers = logging.getLogger().handlers
    assert len(handlers) == 1
    assert isinstance(handlers[0], RotatingFileHandler)
    assert "ohne Konsole" in log_file.read_text(encoding="utf-8")


def test_without_console_and_without_file_does_not_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.stderr", None)

    configure_logging("INFO", None)
    logging.getLogger("mapcaster.test").error("geht ins Leere, darf aber nicht abstürzen")

    assert logging.getLogger().handlers == []


def test_unhandled_errors_are_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    log_unhandled_exceptions()

    def broken() -> None:
        raise RuntimeError("im Thread")

    sys.excepthook(ValueError, ValueError("im Fenster"), None)
    thread = threading.Thread(target=broken)
    thread.start()
    thread.join()

    assert "im Fenster" in caplog.text
    assert "im Thread" in caplog.text
