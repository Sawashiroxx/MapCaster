"""Tests für das Wachhalten unter Linux."""

import logging
import sys
from typing import Any

import pytest
from PySide6.QtDBus import QDBusMessage

from mapcaster.ui import screen_inhibitor
from mapcaster.ui.screen_inhibitor import inhibit_screen_saver


class _Bus:
    """Sitzungsbus, der nur antwortet."""

    def __init__(self, reply: QDBusMessage) -> None:
        self.reply = reply
        self.calls: list[QDBusMessage] = []

    def sessionBus(self) -> _Bus:  # noqa: N802 - Name von Qt
        return self

    def call(self, message: QDBusMessage, *_rest: Any) -> QDBusMessage:
        self.calls.append(message)
        return self.reply


def _install(monkeypatch: pytest.MonkeyPatch, bus: _Bus) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(screen_inhibitor, "QDBusConnection", bus)


def test_asks_the_desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    question = QDBusMessage.createMethodCall("a.b", "/a", "a.b", "c")
    bus = _Bus(question.createReply())
    _install(monkeypatch, bus)

    assert inhibit_screen_saver()
    (message,) = bus.calls
    assert message.member() == "Inhibit"
    assert message.service() == "org.freedesktop.ScreenSaver"
    assert message.arguments()[0] == "MapCaster"


def test_refusal_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _install(monkeypatch, _Bus(QDBusMessage.createError("a.b.Nein", "gibt es nicht")))

    with caplog.at_level(logging.WARNING):
        assert not inhibit_screen_saver()
    assert "gibt es nicht" in caplog.text


def test_other_systems_do_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")

    assert not inhibit_screen_saver()
