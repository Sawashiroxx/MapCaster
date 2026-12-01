"""Verhindert, dass Windows den Tisch mitten im Spiel abschaltet.

Beim Spielen fasst der DM den Laptop oft lange nicht an. Ohne diesen Hinweis
schaltet Windows dann nach der eingestellten Zeit alle Bildschirme aus.
"""

import ctypes
import logging
import sys

logger = logging.getLogger(__name__)

# Siehe SetThreadExecutionState in der Windows-Dokumentation.
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


def keep_awake() -> bool:
    """Hält Rechner und Bildschirme wach, bis MapCaster endet.

    Muss im Hauptthread laufen: Windows merkt es sich für diesen Thread und
    vergisst es von selbst, wenn er endet.

    Returns:
        ``True``, wenn Windows es angenommen hat; auf anderen Systemen ``False``.
    """
    if sys.platform != "win32":
        return False
    wanted = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
    accepted: bool = ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(wanted)) != 0
    if not accepted:
        logger.warning("Windows darf die Bildschirme weiterhin abschalten.")
    return accepted
