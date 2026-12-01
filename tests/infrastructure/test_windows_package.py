"""Tests für die Erkennung des Store-Pakets."""

import ctypes
import logging
import sys
from typing import Any

import pytest

from mapcaster.infrastructure import windows_package
from mapcaster.infrastructure.windows_package import (
    APPMODEL_ERROR_NO_PACKAGE,
    ERROR_INSUFFICIENT_BUFFER,
    is_packaged,
)


@pytest.mark.parametrize(("result", "expected"), [(ERROR_INSUFFICIENT_BUFFER, True), (0, True)])
def test_package_is_detected(result: int, expected: bool) -> None:
    assert is_packaged(lambda: result) is expected


def test_no_package() -> None:
    assert is_packaged(lambda: APPMODEL_ERROR_NO_PACKAGE) is False


def test_unexpected_result_counts_as_no_package_and_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        assert is_packaged(lambda: 87) is False

    assert "87" in caplog.text


def test_outside_windows_never_packaged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert is_packaged() is False


def test_windows_query_calls_kernel32_with_empty_buffer(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, Any]] = []

    class FakeKernel:
        def GetCurrentPackageFullName(self, length: Any, buffer: Any) -> int:  # noqa: N802
            calls.append((length, buffer))
            return APPMODEL_ERROR_NO_PACKAGE

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "WinDLL", lambda name: FakeKernel(), raising=False)

    assert is_packaged() is False
    assert len(calls) == 1
    assert calls[0][1] is None


@pytest.mark.skipif(sys.platform != "win32", reason="echter Aufruf nur unter Windows")
def test_real_windows_call_from_tests_is_not_packaged() -> None:
    # pytest läuft nie als MSIX-Paket.
    assert windows_package.is_packaged() is False
