"""Tests für das Wachhalten der Bildschirme."""

import ctypes
import logging
import sys
from types import SimpleNamespace

import pytest

from mapcaster.infrastructure import keep_awake as module


def _fake_windows(monkeypatch: pytest.MonkeyPatch, answer: int) -> list[int]:
    calls: list[int] = []

    def call(flags: ctypes.c_uint) -> int:
        calls.append(flags.value)
        return answer

    windll = SimpleNamespace(kernel32=SimpleNamespace(SetThreadExecutionState=call))
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "windll", windll, raising=False)
    return calls


def test_keeps_system_and_displays_awake(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _fake_windows(monkeypatch, 0x80000000)

    assert module.keep_awake()
    assert calls == [0x80000003]


def test_refusal_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _fake_windows(monkeypatch, 0)

    with caplog.at_level(logging.WARNING):
        assert not module.keep_awake()
    assert "abschalten" in caplog.text


def test_other_systems_do_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert not module.keep_awake()
