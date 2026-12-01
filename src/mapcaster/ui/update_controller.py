"""Steuert den Update-Ablauf in der Oberfläche.

Ablauf:

1. Im Hintergrund nach einer neueren Version fragen (blockiert die UI nicht).
2. Gibt es eine, fragt MapCaster den Nutzer, ob er aktualisieren will.
3. Ja → herunterladen (mit Fortschrittsanzeige), Prüfsumme kontrollieren,
   Update-Skript starten und MapCaster beenden. Das Skript tauscht die
   Dateien und startet MapCaster neu.

Läuft MapCaster nicht als .exe (Entwicklung), wird nur die Release-Seite
geöffnet. Netzwerk und Installation stecken in der Infrastrukturschicht und
werden hier nur aufgerufen.
"""

import logging
import os
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal, SignalInstance
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QProgressDialog

from mapcaster.application.updates import ReleaseFeed, ReleaseInfo, UpdateError, find_update
from mapcaster.infrastructure import windows_installer
from mapcaster.infrastructure.update_download import download_verified
from mapcaster.ui.dm_window import DmWindow

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class InstallSteps:
    """Die einzelnen Installationsschritte, in Tests austauschbar."""

    installation_dir: Callable[[], Path | None] = windows_installer.installation_dir
    download: Callable[..., Path] = download_verified
    prepare: Callable[[Path, Path], windows_installer.PreparedUpdate] = (
        windows_installer.prepare_update
    )
    launch: Callable[[list[str], Path], None] = windows_installer.launch_detached
    open_url: Callable[[str], object] = field(
        default=lambda url: QDesktopServices.openUrl(QUrl(url))
    )


class UpdateController(QObject):
    """Verbindet Update-Suche, Nutzerdialoge und Installation.

    Signals:
        check_finished: Eine Prüfung ist fertig (für Tests und Statusanzeigen).
    """

    check_finished = Signal()
    _found = Signal(object, bool)
    _up_to_date = Signal(bool)
    _failed = Signal(str, bool)
    _progress = Signal(int, int)
    _downloaded = Signal(object, object)
    _download_failed = Signal(str)

    def __init__(
        self,
        window: DmWindow,
        feed: ReleaseFeed,
        current_version: str,
        quit_app: Callable[[], None],
        steps: InstallSteps | None = None,
    ) -> None:
        """Bereitet den Ablauf vor.

        Args:
            window: DM-Fenster für Dialoge.
            feed: Quelle der Release-Infos.
            current_version: Laufende Version.
            quit_app: Beendet MapCaster nach dem Start des Update-Skripts.
            steps: Installationsschritte (Standard: echte Windows-Umsetzung).
        """
        super().__init__(window)
        self._window = window
        self._feed = feed
        self._current = current_version
        self._quit_app = quit_app
        self._steps = steps or InstallSteps()
        self._busy = False
        self._progress_dialog: QProgressDialog | None = None

        # Signale aus Hintergrund-Threads landen so sicher im UI-Thread.
        self._found.connect(self._on_found, Qt.ConnectionType.QueuedConnection)
        self._up_to_date.connect(self._on_up_to_date, Qt.ConnectionType.QueuedConnection)
        self._failed.connect(self._on_failed, Qt.ConnectionType.QueuedConnection)
        self._progress.connect(self._on_progress, Qt.ConnectionType.QueuedConnection)
        self._downloaded.connect(self._on_downloaded, Qt.ConnectionType.QueuedConnection)
        self._download_failed.connect(self._on_download_failed, Qt.ConnectionType.QueuedConnection)

    def check(self, *, manual: bool) -> None:
        """Startet eine Update-Prüfung im Hintergrund.

        Args:
            manual: ``True``, wenn der Nutzer sie im Menü ausgelöst hat. Dann
                gibt es auch bei "aktuell" und bei Fehlern eine Meldung; beim
                automatischen Start bleibt es still.
        """
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._check_worker, args=(manual,), daemon=True).start()

    def _emit(self, signal: SignalInstance, *args: object) -> None:
        """Sendet ein Signal aus dem Hintergrund-Thread.

        Wurde MapCaster inzwischen geschlossen, gibt es den Empfänger nicht
        mehr. Dann ist das Ergebnis egal: kurz loggen, Thread endet normal.
        """
        try:
            signal.emit(*args)
        except RuntimeError:
            logger.info("Update-Ergebnis verworfen, MapCaster wurde schon geschlossen.")

    def _check_worker(self, manual: bool) -> None:
        try:
            release = find_update(self._feed, self._current)
        except UpdateError as error:
            self._emit(self._failed, str(error), manual)
            return
        if release is None:
            self._emit(self._up_to_date, manual)
        else:
            self._emit(self._found, release, manual)

    def _finish(self) -> None:
        self._busy = False
        self.check_finished.emit()

    def _on_failed(self, message: str, manual: bool) -> None:
        logger.warning("Update-Prüfung fehlgeschlagen: %s", message)
        if manual:
            self._window.show_error(message)
        self._finish()

    def _on_up_to_date(self, manual: bool) -> None:
        if manual:
            self._window.show_info(f"Du hast die neueste Version ({self._current}).")
        self._finish()

    def _on_found(self, release: ReleaseInfo, _manual: bool) -> None:
        wants_update = self._window.ask_yes_no(
            "Update verfügbar",
            f"MapCaster {release.version} ist verfügbar (du hast {self._current}).\n\n"
            "Jetzt herunterladen und installieren? MapCaster startet danach neu.",
            release.notes,
        )
        if not wants_update:
            logger.info("Update %s abgelehnt.", release.version)
            self._finish()
            return

        target = self._steps.installation_dir()
        if target is None:
            # Linux-Paket oder Start aus dem Quellcode: nicht selbst austauschen.
            self._window.show_info(
                "Hier kann sich MapCaster nicht selbst aktualisieren. "
                "Die Download-Seite wird im Browser geöffnet."
            )
            self._steps.open_url(release.page_url)
            self._finish()
            return

        self._start_download(release, target)

    def _start_download(self, release: ReleaseInfo, target: Path) -> None:
        dialog = QProgressDialog(
            f"MapCaster {release.version} wird heruntergeladen …", "", 0, 100, self._window
        )
        dialog.setWindowTitle("Update")
        dialog.setCancelButton(None)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setValue(0)
        self._progress_dialog = dialog

        work_dir = Path(tempfile.mkdtemp(prefix=windows_installer.WORK_DIR_PREFIX))
        threading.Thread(
            target=self._download_worker, args=(release, target, work_dir), daemon=True
        ).start()

    def _download_worker(self, release: ReleaseInfo, target: Path, work_dir: Path) -> None:
        try:
            zip_path = self._steps.download(
                release.download_url,
                work_dir / "update.zip",
                release.download_size,
                release.sha256,
                lambda done, total: self._emit(self._progress, done, total),
            )
        except UpdateError as error:
            self._emit(self._download_failed, str(error))
            return
        self._emit(self._downloaded, (zip_path, work_dir), target)

    def _on_progress(self, done: int, total: int) -> None:
        if self._progress_dialog is not None and total > 0:
            self._progress_dialog.setValue(int(done * 100 / total))

    def _close_progress(self) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.close()
            self._progress_dialog = None

    def _on_download_failed(self, message: str) -> None:
        self._close_progress()
        logger.error("Update-Download fehlgeschlagen: %s", message)
        self._window.show_error(f"Das Update konnte nicht geladen werden.\n\n{message}")
        self._finish()

    def _on_downloaded(self, paths: tuple[Path, Path], target: Path) -> None:
        self._close_progress()
        zip_path, work_dir = paths
        # Vor dem Skriptstart fragen: Danach muss MapCaster sich sicher beenden.
        if not self._window.may_close():
            logger.info("Update abgebrochen, MapCaster bleibt offen.")
            self._window.show_info("Das Update wurde abgebrochen.")
            self._finish()
            return
        try:
            prepared = self._steps.prepare(zip_path, work_dir)
            command = windows_installer.build_command(
                prepared,
                target=target,
                process_id=os.getpid(),
                restart=target / windows_installer.EXE_NAME,
            )
            self._steps.launch(command, prepared.log)
        except UpdateError as error:
            logger.exception("Update konnte nicht installiert werden.")
            self._window.show_error(f"Das Update konnte nicht installiert werden.\n\n{error}")
            self._finish()
            return
        self._finish()
        # Das Skript wartet auf unser Ende und tauscht dann die Dateien.
        self._quit_app()
