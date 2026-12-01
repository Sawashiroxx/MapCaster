"""Erkennt, ob MapCaster als Paket aus dem Microsoft Store läuft.

Store-Pakete (MSIX) liegen schreibgeschützt in ``WindowsApps`` und werden
vom Store aktualisiert. Der eigene Updater darf dort nicht laufen.

Laut Win32-Doku zu ``GetCurrentPackageFullName`` (kernel32) liefert der
Aufruf ``APPMODEL_ERROR_NO_PACKAGE``, wenn der Prozess ohne Paket läuft.
Mit Puffergröße 0 kommt bei einem Paket ``ERROR_INSUFFICIENT_BUFFER``.
"""

import ctypes
import logging
import sys
from collections.abc import Callable

logger = logging.getLogger(__name__)

ERROR_SUCCESS = 0
ERROR_INSUFFICIENT_BUFFER = 122
APPMODEL_ERROR_NO_PACKAGE = 15700

# Ruft GetCurrentPackageFullName mit Puffergröße 0 auf und gibt den Rückgabewert zurück.
PackageQuery = Callable[[], int]


def is_packaged(query: PackageQuery | None = None) -> bool:
    """Ob der laufende Prozess zu einem MSIX-Paket gehört.

    Args:
        query: Nur für Tests; Standard ist der echte Windows-Aufruf.

    Returns:
        ``True`` bei einem Paket. Außerhalb von Windows immer ``False``.
    """
    if query is None:
        if sys.platform != "win32":
            return False
        query = _windows_query
    result = query()
    if result in (ERROR_SUCCESS, ERROR_INSUFFICIENT_BUFFER):
        return True
    if result != APPMODEL_ERROR_NO_PACKAGE:
        # Unerwartet: lieber als "kein Paket" weitermachen, aber nicht verschweigen.
        logger.warning("GetCurrentPackageFullName lieferte unerwartet %d.", result)
    return False


def _windows_query() -> int:
    kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined,unused-ignore]
    length = ctypes.c_uint32(0)
    return int(kernel32.GetCurrentPackageFullName(ctypes.byref(length), None))
