"""Bittet den Linux-Desktop, den Bildschirm nicht abzuschalten.

Die Schnittstelle ``org.freedesktop.ScreenSaver`` gibt es u. a. bei KDE Plasma
und GNOME. Sie gilt, bis sich MapCaster vom Sitzungsbus trennt, also bis zum Ende.
"""

import logging
import sys

from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

logger = logging.getLogger(__name__)

SERVICE = "org.freedesktop.ScreenSaver"
PATH = "/org/freedesktop/ScreenSaver"
REASON = "Die Battlemap liegt auf dem Spieltisch."
TIMEOUT_MS = 2000


def inhibit_screen_saver() -> bool:
    """Hält den Bildschirm unter Linux an.

    Returns:
        ``True``, wenn der Desktop es angenommen hat; auf anderen Systemen ``False``.
    """
    if not sys.platform.startswith("linux"):
        return False
    message = QDBusMessage.createMethodCall(SERVICE, PATH, SERVICE, "Inhibit")
    message.setArguments(["MapCaster", REASON])
    reply = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, TIMEOUT_MS)
    if reply.type() != QDBusMessage.MessageType.ReplyMessage:
        logger.warning("Der Desktop darf den Bildschirm abschalten: %s", reply.errorMessage())
        return False
    logger.info("Der Bildschirm bleibt an, solange MapCaster läuft.")
    return True
