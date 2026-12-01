"""MapCaster nur einmal starten.

Zwei gleichzeitig laufende MapCaster überschreiben sich gegenseitig das
Auto-Speichern und sperren die Programmdateien beim Update. Deshalb hält die
erste Instanz eine Sperrdatei. Eine zweite bittet die erste über einen lokalen
Kanal, ihr Fenster nach vorn zu holen, und beendet sich.

Die Sperrdatei überlebt auch einen Absturz ohne Schaden: ``QLockFile`` erkennt
an der Prozessnummer, dass der Besitzer nicht mehr läuft.
"""

import ctypes
import hashlib
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

NOTIFY_TIMEOUT_MS = 2000
# Windows: Jeder Prozess darf danach sein Fenster nach vorn holen.
_ANY_PROCESS = -1


class SingleInstance(QObject):
    """Sperre und Kanal zwischen mehreren Starts.

    Signals:
        activated: Ein weiterer Start wurde versucht; das Fenster soll nach vorn.
    """

    activated = Signal()

    def __init__(self, lock_file: Path, parent: QObject | None = None) -> None:
        """Bereitet die Sperre vor, ohne sie zu nehmen.

        Args:
            lock_file: Sperrdatei. Ihr Pfad bestimmt auch den Namen des Kanals.
            parent: Übergeordnetes Objekt.
        """
        super().__init__(parent)
        self._path = lock_file
        self._lock = QLockFile(str(lock_file))
        # Nie nur wegen des Alters als verwaist gelten: Spielabende dauern lange.
        self._lock.setStaleLockTime(0)
        digest = hashlib.sha256(str(lock_file.absolute()).encode("utf-8")).hexdigest()
        self._channel = f"MapCaster-{digest[:16]}"
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._on_connection)

    def acquire(self) -> bool:
        """Nimmt die Sperre.

        Returns:
            ``False`` nur, wenn schon eine andere Instanz läuft. Lässt sich die
            Sperrdatei nicht anlegen, startet MapCaster trotzdem.
        """
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            logger.warning("Ordner für die Sperrdatei fehlt: %s", error)
        if self._lock.tryLock(0):
            return True
        if self._lock.error() is QLockFile.LockError.LockFailedError:
            return False
        logger.warning("Sperrdatei %s nicht nutzbar, starte ohne Sperre.", self._path)
        return True

    def listen(self) -> None:
        """Nimmt ab jetzt Meldungen weiterer Starts entgegen (braucht eine Qt-Anwendung)."""
        # Reste eines Absturzes (nur Linux) würden den Kanal sonst blockieren.
        QLocalServer.removeServer(self._channel)
        if not self._server.listen(self._channel):
            logger.warning("Kanal für weitere Starts: %s", self._server.errorString())

    def notify_running(self) -> bool:
        """Bittet die laufende Instanz, ihr Fenster nach vorn zu holen.

        Returns:
            ``True``, wenn sie erreichbar war.
        """
        if sys.platform == "win32":
            # Sonst ließe Windows nur das Symbol in der Taskleiste blinken.
            ctypes.windll.user32.AllowSetForegroundWindow(_ANY_PROCESS)
        socket = QLocalSocket()
        socket.connectToServer(self._channel)
        reached = socket.waitForConnected(NOTIFY_TIMEOUT_MS)
        if not reached:
            logger.warning("Laufende Instanz nicht erreichbar: %s", socket.errorString())
        socket.close()
        return reached

    def release(self) -> None:
        """Gibt Sperre und Kanal frei."""
        self._server.close()
        self._lock.unlock()

    def _on_connection(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.close()
            socket.deleteLater()
        logger.info("MapCaster wurde noch einmal gestartet, hole das Fenster nach vorn.")
        self.activated.emit()
