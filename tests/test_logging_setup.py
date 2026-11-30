"""Tests für die Logging-Einrichtung."""

import logging
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

from mapcaster.logging_setup import configure_logging


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    # Die Tests verändern den globalen Root-Logger; danach wieder aufräumen.
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        handler.close()
    root.handlers, root.level = saved_handlers, saved_level


def test_writes_to_log_file(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "mapcaster.log"

    configure_logging("INFO", log_file)
    logging.getLogger("mapcaster.test").info("Hallo Tisch")
    for handler in logging.getLogger().handlers:
        handler.flush()

    assert "Hallo Tisch" in log_file.read_text(encoding="utf-8")


def test_sets_level() -> None:
    configure_logging("WARNING", None)

    assert logging.getLogger().level == logging.WARNING
    assert not any(isinstance(h, RotatingFileHandler) for h in logging.getLogger().handlers)


def test_unwritable_log_file_falls_back_to_console(tmp_path: Path) -> None:
    # Eine Datei, wo eigentlich der Log-Ordner hin müsste: Ordner anlegen schlägt fehl.
    blocker = tmp_path / "blocker"
    blocker.write_text("", encoding="utf-8")

    configure_logging("INFO", blocker / "mapcaster.log")

    handlers = logging.getLogger().handlers
    assert len(handlers) == 1
    assert not isinstance(handlers[0], RotatingFileHandler)
