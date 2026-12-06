"""Startpunkt der Anwendung ("Composition Root").

Hier - und nur hier - werden die Schichten zusammengesteckt: Pfade ermitteln,
Logging einrichten, Einstellungen laden, Fenster erzeugen und anzeigen.
"""

import argparse
import logging
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from mapcaster import __version__
from mapcaster.application.area_board import AreaBoard
from mapcaster.application.effect_board import EffectBoard
from mapcaster.application.fog_tools import FogEditor, FogTool
from mapcaster.application.initiative_board import InitiativeBoard
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.notice_memory import NoticeMemory
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableState, TableView
from mapcaster.application.template_library import TemplateLibrary
from mapcaster.application.themes import THEMES
from mapcaster.application.token_board import TokenBoard, TokenError
from mapcaster.application.travel_board import TravelBoard
from mapcaster.application.undo_log import UndoLog
from mapcaster.application.updates import ReleaseFeed, UpdateError
from mapcaster.application.wall_board import WallBoard, WallError
from mapcaster.benchmark import run_with_dialogs
from mapcaster.builder_setup import connect_builder
from mapcaster.combat_setup import connect_combat
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.wall import Wall
from mapcaster.infrastructure import windows_installer
from mapcaster.infrastructure.github_releases import GitHubReleaseFeed
from mapcaster.infrastructure.keep_awake import keep_awake
from mapcaster.initiative_setup import connect_initiative
from mapcaster.lighting_setup import connect_lighting
from mapcaster.logging_setup import configure_logging, log_unhandled_exceptions
from mapcaster.perception_setup import connect_perception
from mapcaster.persistence.app_paths import APP_NAME, AppPaths
from mapcaster.persistence.settings_repository import JsonSettingsRepository, SettingsFileError
from mapcaster.persistence.template_file import JsonTemplateRepository
from mapcaster.persistence.uvtt_file import UvttError, is_uvtt_file
from mapcaster.scene_setup import connect_scenes
from mapcaster.screen_setup import connect_screens
from mapcaster.sight_setup import connect_sight
from mapcaster.table_setup import TableController, connect_table_display
from mapcaster.token_setup import connect_tokens
from mapcaster.travel_setup import connect_travel
from mapcaster.ui.app_icon import load_app_icon
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.grid_panel import NEED_CALIBRATION_TEXT
from mapcaster.ui.qt_german import install_german_qt
from mapcaster.ui.qt_images import QtImageSizeReader, load_pixmap
from mapcaster.ui.screen_inhibitor import inhibit_screen_saver
from mapcaster.ui.single_instance import SingleInstance
from mapcaster.ui.theming import apply_theme, init_style
from mapcaster.ui.update_controller import UpdateController
from mapcaster.units_setup import connect_units
from mapcaster.uvtt_setup import open_uvtt
from mapcaster.world_setup import connect_world_builder

BROKEN_SETTINGS_TEXT = (
    "Die Einstellungen waren nicht lesbar, es gelten die Standardwerte. "
    "Bitte den Tisch neu kalibrieren. Die alte Datei bleibt im Einstellungsordner liegen."
)
BROKEN_TEMPLATES_TEXT = (
    "Deine eigenen Vorlagen waren nicht lesbar und fehlen. "
    "Die alte Datei bleibt im Einstellungsordner liegen."
)

# Passt zu packaging/arch/mapcaster.desktop.
DESKTOP_FILE_NAME = "mapcaster"

logger = logging.getLogger(__name__)


def load_settings(
    repository: JsonSettingsRepository, problems: list[str] | None = None
) -> AppSettings:
    """Lädt die Einstellungen; bei einer kaputten Datei gelten die Standardwerte.

    Der Fehler wird geloggt (nicht verschluckt), das Programm startet aber
    trotzdem, damit der DM am Spieltisch nicht ohne Werkzeug dasteht. Die
    kaputte Datei wird gesichert, sonst würde das nächste Speichern sie mit
    Standardwerten überschreiben.

    Args:
        repository: Quelle der Einstellungen.
        problems: Bekommt einen Text für den DM, wenn die Datei kaputt ist.

    Returns:
        Die geladenen Einstellungen oder die Standardwerte.
    """
    try:
        return repository.load()
    except SettingsFileError:
        logger.exception("Einstellungen konnten nicht geladen werden, nutze Standardwerte.")
    if problems is not None:
        problems.append(BROKEN_SETTINGS_TEXT)
    try:
        backup = repository.back_up_broken_file()
    except OSError:
        logger.exception("Kaputte Einstellungsdatei konnte nicht gesichert werden.")
    else:
        logger.warning("Kaputte Einstellungsdatei gesichert als %s", backup)
    return AppSettings()


@dataclass
class Workspace:
    """Die Werkzeuge einer Spielsitzung, die beide Fenster gemeinsam nutzen.

    Attributes:
        fog: Bearbeitet den Nebel.
        table: Raster, Maßstab und Beamer-Ausschnitt.
        tokens: Figuren, Monster, Fallen und Rätsel auf der Karte.
        templates: Vorlagen dafür (eingebaut und eigene).
        walls: Wände der Karte.
        areas: Flächen für Zauber und das Maßband.
        initiative: Wer im Kampf dran ist.
        notices: Welche Fallen die passive Wahrnehmung schon gemeldet hat.
        travel: Wabenraster und Reiseweg, wenn eine Weltkarte auf dem Tisch liegt.
        effects: Rundenzähler (Gift, Konzentration ...) an Figuren im Kampf.
        autosave_file: Hier wird die Szene automatisch gesichert; ``None`` = aus.
    """

    fog: FogEditor = field(default_factory=FogEditor)
    table: TableView = field(default_factory=TableView)
    tokens: TokenBoard = field(default_factory=TokenBoard)
    templates: TemplateLibrary = field(default_factory=TemplateLibrary)
    walls: WallBoard = field(default_factory=WallBoard)
    areas: AreaBoard = field(default_factory=AreaBoard)
    initiative: InitiativeBoard = field(default_factory=InitiativeBoard)
    notices: NoticeMemory = field(default_factory=NoticeMemory)
    travel: TravelBoard = field(default_factory=TravelBoard)
    autosave_file: Path | None = None
    effects: EffectBoard = field(init=False)

    def __post_init__(self) -> None:
        """Rundenzähler hängen an der Initiative dieser Sitzung."""
        self.effects = EffectBoard(self.initiative)


# Exit-Codes von ``--install-update``.
EXIT_UPDATE_ERROR = 1
EXIT_NOT_INSTALLED = 2
EXIT_ALREADY_RUNNING = 3

ALREADY_RUNNING_TEXT = (
    "MapCaster läuft schon, antwortet aber nicht.\n\n"
    "Schließe das andere Fenster (notfalls im Task-Manager) und starte noch einmal."
)
UPDATE_FAILED_TEXT = (
    "Das Update konnte nicht eingespielt werden. Die bisherige Version läuft weiter.\n\n"
    "Meist hält ein anderes Programm Dateien fest, z. B. ein zweites MapCaster-Fenster, "
    "der Virenscanner oder OneDrive. Versuche es später über Hilfe → Nach Updates suchen.\n\n"
    "Protokoll: {log}"
)

# Kurz warten, damit die Fenster schon stehen, bevor im Hintergrund geprüft wird.
AUTO_UPDATE_DELAY_MS = 1500


def start_ui(
    app: QApplication,
    service: SettingsService,
    session: MapSession,
    feed: ReleaseFeed,
    workspace: Workspace | None = None,
) -> tuple[DmWindow, BeamerWindow]:
    """Wendet das Theme an, erzeugt beide Fenster, verbindet sie und zeigt sie an.

    Args:
        app: Die laufende Qt-Anwendung.
        service: Hält die aktuellen Einstellungen und speichert Änderungen.
        session: Hält die aktuelle Karte.
        feed: Quelle für Update-Infos.
        workspace: Nebel und Tischansicht (Standard: neu, mit gespeicherter Kalibrierung).

    Returns:
        DM-Fenster und Beamer-Fenster. Der Aufrufer muss die Referenzen
        halten, solange die Fenster offen sein sollen.
    """
    settings = service.current
    apply_theme(app, service.current_theme)

    dm_window = DmWindow(THEMES, settings.theme, check_for_updates=settings.check_for_updates)
    beamer_window = BeamerWindow()
    tools = workspace or Workspace(table=TableView(settings.beamer_pixels_per_inch))
    fog, table = tools.fog, tools.table

    def on_theme_selected(theme_id: str) -> None:
        # Erst speichern (Service), dann anzeigen (UI).
        apply_theme(app, service.change_theme(theme_id))

    dm_window.theme_selected.connect(on_theme_selected)
    _connect_maps(dm_window, beamer_window, session, tools)
    autosave = tools.autosave_file
    connect_builder(
        dm_window, session, tools.walls, table, None if autosave is None else autosave.parent
    )
    connect_world_builder(
        dm_window, session, table, tools.travel, None if autosave is None else autosave.parent
    )
    _connect_fog(dm_window, beamer_window, fog)
    tabletop = connect_table_display(dm_window, beamer_window, table, service)
    _connect_table(dm_window, beamer_window, table, tabletop)
    session.add_listener(lambda _map: tabletop.reset_view())
    connect_tokens(dm_window, beamer_window, tools)
    _connect_walls(dm_window, beamer_window, tools.walls, table)
    connect_sight(dm_window, tools, service)
    connect_combat(dm_window, beamer_window, session, tools, service)
    connect_initiative(dm_window, beamer_window, session, tools)
    connect_perception(dm_window, session, tools, service)
    travel = connect_travel(dm_window, beamer_window, session, tools)
    connect_units(dm_window, beamer_window, service)
    connect_lighting(dm_window, beamer_window, session, tools)
    _connect_undo(dm_window, tools)
    scenes = connect_scenes(dm_window, session, tools, service)
    # Orte auf der Weltkarte öffnen ihre Szene und kommen zurück.
    travel.set_scene_access(scenes.visit, scenes.come_back)

    # Schließt der DM sein Fenster, ist das Spiel vorbei: Beamer zu, Anwendung beenden.
    dm_window.closed.connect(beamer_window.close)
    dm_window.closed.connect(app.quit)

    connect_screens(app, dm_window, beamer_window, service, tabletop.use_display)
    _connect_updates(app, dm_window, service, feed)
    dm_window.show()
    return dm_window, beamer_window


def _connect_maps(
    dm_window: DmWindow, beamer_window: BeamerWindow, session: MapSession, tools: Workspace
) -> None:
    """Karte öffnen: Datei laden, in beiden Fenstern zeigen, Nebel und Figuren neu."""

    def on_map_file_chosen(path_text: str) -> None:
        path = Path(path_text)
        try:
            if is_uvtt_file(path):
                open_uvtt(path, session, tools)
            else:
                session.load_map(path)
        except (MapLoadError, UvttError, WallError, TokenError) as error:
            # Kein Absturz: Meldung an den DM, alte Karte bleibt.
            logger.warning("Karte nicht geladen: %s", error)
            dm_window.show_error(str(error))
        except OSError as error:
            logger.warning("Kartenbild nicht abgelegt: %s", error)
            dm_window.show_error(f"Die Karte konnte nicht vorbereitet werden: {error}")

    def on_map_loaded(battle_map: BattleMap) -> None:
        # Einmal laden, beide Fenster teilen sich das Bild.
        pixmap = load_pixmap(battle_map.source)
        dm_window.show_map(pixmap)
        beamer_window.show_map(pixmap)
        # Neue Karte = neuer, komplett verdeckter Nebel, keine Figuren.
        tools.fog.start_new_map(battle_map)
        tools.table.start_new_map(battle_map)
        tools.tokens.start_new_map(battle_map)
        tools.walls.start_new_map(battle_map)

    dm_window.map_file_chosen.connect(on_map_file_chosen)
    session.add_listener(on_map_loaded)


def _connect_fog(dm_window: DmWindow, beamer_window: BeamerWindow, fog: FogEditor) -> None:
    """Nebel-Werkzeuge im DM-Fenster mit dem Editor und beiden Ansichten verbinden."""

    def on_fog_changed(layer: FogLayer) -> None:
        # Ein Bild für beide Ansichten; der DM sieht es halbdurchsichtig.
        image = fog_to_image(layer)
        dm_window.map_view.set_fog(image, layer.cell_size)
        beamer_window.map_view.set_fog(image, layer.cell_size)

    def on_tool_selected(tool_value: str) -> None:
        fog.tool = FogTool(tool_value)

    def on_brush_radius(radius: int) -> None:
        fog.brush_radius = radius
        dm_window.map_view.set_brush_radius(fog.brush_radius)

    fog.add_listener(on_fog_changed)
    dm_window.map_view.brush_started.connect(fog.begin_stroke)
    dm_window.map_view.brush_point.connect(fog.brush_at)
    dm_window.map_view.rect_finished.connect(fog.apply_rect)
    dm_window.fog_tool_selected.connect(on_tool_selected)
    dm_window.brush_radius_changed.connect(on_brush_radius)
    dm_window.reveal_all_requested.connect(fog.reveal_all)
    dm_window.hide_all_requested.connect(fog.hide_all)
    dm_window.map_view.set_brush_radius(fog.brush_radius)


def _connect_walls(
    dm_window: DmWindow, beamer_window: BeamerWindow, board: WallBoard, table: TableView
) -> None:
    """Wände nachzeichnen und löschen, Türen öffnen/schließen/verschließen.

    Wandlinien sieht nur der DM; Türen sehen auch die Spieler.
    """
    panel = dm_window.wall_panel

    def refresh(walls: tuple[Wall, ...]) -> None:
        shown = walls if panel.visible_action.isChecked() else ()
        dm_window.map_view.set_walls(shown)
        # Spieler sehen nur Türen (zu, offen, verschlossen), keine Wandlinien
        # und keine Geheimtüren.
        beamer_window.map_view.set_walls(
            tuple(wall for wall in walls if wall.door and not wall.secret)
        )
        panel.show_count(len(walls), can_undo=board.can_undo)

    def on_drawn(x0: float, y0: float, x1: float, y1: float) -> None:
        grid = table.state.grid if table.state.show_grid else None
        try:
            board.draw(x0, y0, x1, y1, grid)
        except WallError as error:
            dm_window.show_error(str(error))

    def on_door_drawn(x0: float, y0: float, x1: float, y1: float, tolerance: float) -> None:
        grid = table.state.grid if table.state.show_grid else None
        try:
            board.draw_door((x0, y0, x1, y1), grid, tolerance)
        except WallError as error:
            dm_window.show_error(str(error))

    board.add_listener(refresh)
    panel.visibility_toggled.connect(lambda _visible: refresh(board.walls))
    panel.clear_requested.connect(board.clear)
    dm_window.map_view.wall_drawn.connect(on_drawn)
    dm_window.map_view.wall_erase_at.connect(board.erase_near)
    dm_window.map_view.door_toggle_at.connect(board.toggle_door_near)
    dm_window.map_view.lock_toggle_at.connect(board.toggle_lock_near)
    dm_window.map_view.secret_toggle_at.connect(board.toggle_secret_near)
    dm_window.map_view.door_drawn.connect(on_door_drawn)


def _connect_undo(dm_window: DmWindow, tools: Workspace) -> None:
    """Strg+Z: immer die letzte Aktion, egal in welchem Werkzeug."""
    log = UndoLog(tools.fog, tools.tokens, tools.walls, tools.areas)
    dm_window.undo_requested.connect(log.undo)
    dm_window.wall_panel.undo_requested.connect(lambda: log.undo_in(tools.walls))
    dm_window.combat_panel.remove_last_requested.connect(lambda: log.undo_in(tools.areas))


def _connect_table(
    dm_window: DmWindow, beamer_window: BeamerWindow, table: TableView, tabletop: TableController
) -> None:
    """Raster, echter Maßstab, Ausschnitt verschieben und Beamer-Kalibrierung."""
    panel = dm_window.grid_panel

    def on_table_changed(state: TableState) -> None:
        panel.show_state(
            state.grid.cell_px,
            state.grid.offset_x,
            state.grid.offset_y,
            visible=state.show_grid,
            true_scale=state.true_scale,
        )
        grid = state.grid if state.show_grid else None
        dm_window.map_view.set_grid(grid)
        beamer_window.map_view.set_grid(grid)
        beamer_window.map_view.set_fixed_scale(state.beamer_scale, state.center)
        dm_window.table_panel.show_scale_hint(state.beamer_scale is None)
        # Der Rahmen im DM-Fenster zeigt, was der Beamer gerade zeigt.
        tabletop.refresh_outline()

    def on_pan(dx: float, dy: float) -> None:
        # Verschieben ergibt nur Sinn, wenn der Beamer einen Ausschnitt zeigt.
        if table.state.beamer_scale is not None:
            table.move_center(dx, dy)

    def on_calibrate() -> None:
        line_px = beamer_window.show_calibration()
        try:
            measured_cm = dm_window.ask_calibration_cm()
        finally:
            beamer_window.hide_calibration()
        if measured_cm is None:
            return
        try:
            value = table.calibrate(line_px, measured_cm)
        except ValueError as error:
            logger.warning("Kalibrierung verworfen: %s", error)
            dm_window.show_error(str(error))
            return
        tabletop.save_calibration(value)
        panel.set_calibration(value)
        dm_window.show_info(
            f"Kalibriert: 1 Feld = {value:.1f} Beamerpixel.\n"
            'Mit "Echter Maßstab" ist jetzt ein Rasterfeld '
            f"{dm_window.units.field_on_table} groß."
        )

    table.add_listener(on_table_changed)
    panel.grid_visibility_toggled.connect(table.set_show_grid)
    panel.grid_changed.connect(table.set_grid)
    panel.true_scale_toggled.connect(table.set_true_scale)
    panel.calibrate_requested.connect(on_calibrate)

    def offer_calibration() -> None:
        # M ohne Kalibrierung: fragen statt still nichts tun.
        if dm_window.ask_yes_no("Echter Maßstab", NEED_CALIBRATION_TEXT):
            on_calibrate()

    panel.calibration_needed.connect(offer_calibration)
    panel.set_calibration(table.state.pixels_per_inch)
    dm_window.map_view.pan_dragged.connect(on_pan)


def _connect_updates(
    app: QApplication, dm_window: DmWindow, service: SettingsService, feed: ReleaseFeed
) -> None:
    """Updates: Menü "Hilfe" und (falls eingeschaltet) automatisch nach dem Start."""
    # Der Controller hängt am DM-Fenster und lebt so lange wie dieses.
    updates = UpdateController(dm_window, feed, __version__, quit_app=app.quit)
    dm_window.update_check_requested.connect(lambda: updates.check(manual=True))
    dm_window.auto_update_toggled.connect(service.set_check_for_updates)
    if service.current.check_for_updates:
        QTimer.singleShot(AUTO_UPDATE_DELAY_MS, lambda: updates.check(manual=False))


def _parse_args(argv: list[str]) -> argparse.Namespace:
    # add_help=False: Als Fensterprogramm gibt es keine Konsole für --help.
    # parse_known_args: Qt-eigene Schalter (z. B. -platform) bleiben erlaubt.
    parser = argparse.ArgumentParser(prog="MapCaster", add_help=False)
    parser.add_argument("--install-update", type=Path, metavar="ZIP")
    parser.add_argument("--update-failed", type=Path, metavar="LOG")
    parser.add_argument("--leistungstest", action="store_true")
    args, _qt_args = parser.parse_known_args(argv)
    return args


def install_update_from_file(zip_path: Path) -> int:
    """Spielt ein Update aus einer ZIP ein, ohne Fenster (``--install-update``).

    Returns:
        0 = Update-Skript läuft, MapCaster beendet sich; 1 = Update-Fehler;
        2 = nicht als MapCaster.exe unter Windows gestartet. Läuft MapCaster noch,
        beendet sich schon :func:`main` mit 3.
    """
    target = windows_installer.installation_dir()
    if target is None:
        logger.error("--install-update geht nur mit MapCaster.exe unter Windows.")
        return EXIT_NOT_INSTALLED
    work_dir = Path(tempfile.mkdtemp(prefix=windows_installer.WORK_DIR_PREFIX))
    try:
        windows_installer.install_from_zip(zip_path, work_dir, target)
    except UpdateError:
        logger.exception("Update aus %s fehlgeschlagen.", zip_path)
        return EXIT_UPDATE_ERROR
    logger.info("Update aus %s gestartet, Protokoll: %s", zip_path, work_dir)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Startet MapCaster.

    Args:
        argv: Kommandozeile ohne Programmnamen; Standard ist ``sys.argv[1:]``.

    Returns:
        Exit-Code der Qt-Ereignisschleife (0 = normal beendet).
    """
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    paths = AppPaths.for_current_user()
    # Zuerst mit Standardstufe loggen, damit auch Fehler beim Laden der
    # Einstellungen schon in der Logdatei landen.
    configure_logging(AppSettings().log_level, paths.log_file)
    log_unhandled_exceptions()

    repository = JsonSettingsRepository(paths.settings_file)
    problems: list[str] = []
    settings = load_settings(repository, problems)
    configure_logging(settings.log_level, paths.log_file)
    logger.info("MapCaster %s startet. Einstellungen: %s", __version__, paths.settings_file)
    instance = SingleInstance(paths.lock_file)
    if args.install_update is not None:
        if not instance.acquire():
            logger.error("MapCaster läuft noch, Update nicht möglich.")
            return EXIT_ALREADY_RUNNING
        return install_update_from_file(args.install_update)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    # Wayland ordnet Fenster darüber dem Startmenü-Eintrag (und Icon) zu.
    app.setDesktopFileName(DESKTOP_FILE_NAME)
    # Gilt für alle Fenster, die kein eigenes Icon setzen.
    app.setWindowIcon(load_app_icon())
    # "Ja"/"Nein" und "Strg+S" statt "Yes"/"No" und "Ctrl+S".
    install_german_qt(app)
    init_style(app)
    if args.leistungstest:
        return run_with_dialogs(paths.log_dir)

    if not instance.acquire():
        logger.info("MapCaster läuft schon, dieser Start wird beendet.")
        if not instance.notify_running():
            QMessageBox.warning(None, APP_NAME, ALREADY_RUNNING_TEXT)
        return 0
    instance.listen()
    if windows_installer.installation_dir() is not None:
        windows_installer.remove_old_work_dirs(Path(tempfile.gettempdir()))
    if args.update_failed is not None:
        logger.error("Letztes Update fehlgeschlagen, Protokoll: %s", args.update_failed)
        QMessageBox.warning(None, APP_NAME, UPDATE_FAILED_TEXT.format(log=args.update_failed))

    templates = TemplateLibrary(JsonTemplateRepository(paths.templates_file))
    if templates.unreadable:
        problems.append(BROKEN_TEMPLATES_TEXT)
    if problems:
        QMessageBox.warning(None, APP_NAME, "\n\n".join(problems))

    # Referenzen halten, sonst räumt Python die Fenster sofort wieder weg.
    dm_window, _beamer_window = start_ui(
        app,
        SettingsService(settings, repository),
        MapSession(QtImageSizeReader()),
        GitHubReleaseFeed(),
        Workspace(
            table=TableView(settings.beamer_pixels_per_inch),
            templates=templates,
            autosave_file=paths.autosave_file,
        ),
    )
    instance.activated.connect(dm_window.bring_to_front)
    # Jedes fragt nur auf seinem System.
    keep_awake()
    inhibit_screen_saver()
    exit_code = app.exec()
    instance.release()
    logger.info("MapCaster beendet (Exit-Code %d).", exit_code)
    return exit_code
