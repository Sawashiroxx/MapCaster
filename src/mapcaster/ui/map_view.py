"""Zeichenfläche für die Karte, genutzt im DM-Fenster und im Beamer-Fenster.

Gezeichnet wird von unten nach oben: Kartenbild, Raster, Token, Nebel.

* Beamer: Nebel deckt komplett (schwarz), Spieler sehen nur Aufgedecktes;
  Token im Nebel und versteckte Token sehen sie nicht.
  Mit Kalibrierung zeigt er im echten Maßstab einen Ausschnitt der Karte.
* DM: die ganze Karte oder vergrößert (Mausrad), Nebel halbdurchsichtig, Wände und Token über
  dem Nebel (versteckte Token gestrichelt). Mit der linken Maustaste wird
  mit einem Wand-Werkzeug eine Wand gezogen bzw. gelöscht, sonst ein Token
  gezogen oder Nebel bearbeitet; mit der rechten wird der Beamer-Ausschnitt
  verschoben, der als Rahmen eingezeichnet ist.

Wie die Karte im Fenster liegt, steckt in einer
:class:`~mapcaster.domain.view_transform.ViewTransform`. Der Painter bekommt
sie als Transformation, deshalb wird alles in Kartenpixeln gezeichnet.
"""

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QResizeEvent,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from mapcaster.domain.area import Area, AreaShape
from mapcaster.domain.battle_map import Rect
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.keystone import Keystone
from mapcaster.domain.token import Condition, Token, TokenKind
from mapcaster.domain.units import Units
from mapcaster.domain.view_transform import ViewTransform
from mapcaster.domain.wall import Wall
from mapcaster.ui.token_icons import icon_center, paint_icon
from mapcaster.ui.warp import paint_warped

BEAMER_FOG_OPACITY = 1.0
DM_FOG_OPACITY = 0.6
# Der DM soll die Karte auch bei Nacht noch erkennen.
DM_DARKNESS_OPACITY = 0.5
PREVIEW_COLOR = QColor("#d4a24c")
# Deckend, nicht halbdurchsichtig: Qt zeichnet halbdurchsichtige dünne Linien
# rund 20-mal langsamer (gemessen bei 9000-px-Karte: 38 ms statt 5,5 ms pro
# Bild). Das hätte jeden Pinselstrich spürbar ausgebremst.
GRID_COLOR = QColor(15, 15, 15)
# Auf dem Tisch ist eine 1-Pixel-Linie kaum zu sehen.
GRID_WIDTH_BEAMER = 2
GRID_WIDTH_DM = 1
VIEWPORT_COLOR = QColor("#4cc3d4")
TOKEN_OUTLINE = QColor(20, 20, 20)
TOKEN_SELECTED = QColor("#f5d76e")
TOKEN_TEXT = QColor("white")
HIDDEN_TOKEN_OPACITY = 0.45
# Falle als Fläche: durchscheinende Füllung, Schraffur alle Viertelfelder, Rand.
TRAP_FILL_ALPHA = 90
# TP-Balken unter dem Token (nur DM): Breite und Höhe relativ zum Radius.
HP_BAR_WIDTH = 1.6
HP_BAR_HEIGHT = 0.2
# Ab hier gelb bzw. rot (Anteil der höchsten TP).
HP_HEALTHY = 0.5
HP_WOUNDED = 0.25
HP_GOOD = QColor("#3fa34d")
HP_HURT = QColor("#e0a526")
HP_LOW = QColor("#d64541")
# Initiative: Ring um den, der dran ist, und Leiste am Tischrand.
# Strichbreite des Rahmens beim Einstellen des Rands (Fensterpixel).
MARGIN_FRAME_WIDTH = 3.0
TURN_COLOR = QColor("#e0a526")
ROUTE_COLOR = QColor("#a4262c")
# Linienstärke des Reisewegs als Anteil der Wabengröße.
ROUTE_LINE_SHARE = 0.16
TURN_RING = 1.2
TURN_RING_WIDTH = 0.12
INITIATIVE_BACKGROUND = QColor(10, 10, 10, 200)
INITIATIVE_TEXT = QColor("white")
INITIATIVE_CURRENT_TEXT = QColor(20, 20, 20)
INITIATIVE_FONT_SHARE = 0.035
INITIATIVE_MIN_FONT = 14.0
TRAP_HATCH_STEP = 0.25
TRAP_BORDER = 0.06
# Größe des Warnzeichens in der Mitte, in Feldern.
TRAP_MARKER_FIELDS = 0.9
CIRCLE_CORNERS = 48
WALL_COLOR = QColor("#ff4fd8")
DOOR_COLOR = QColor("#ff8c1a")
OPEN_DOOR_COLOR = QColor("#3ddc84")
SECRET_DOOR_COLOR = QColor("#b48cff")
WALL_WIDTH = 3
DOOR_WIDTH = 5
DOOR_ARC_STEPS = 12
# Türen für die Spieler (Beamer): Holztür, Dicke relativ zur Türbreite.
DOOR_WOOD = QColor("#8b5a2b")
DOOR_EDGE = QColor(30, 20, 12)
DOOR_THICKNESS = 0.16
LOCK_COLOR = QColor("#f5c542")
LOCK_SIZE = 0.38
WALL_DRAW = "draw"
WALL_ERASE = "erase"
WALL_DOOR = "door"
WALL_LOCK = "lock"
WALL_DRAW_DOOR = "draw_door"
WALL_SECRET = "secret"
WALL_ERASE_TOLERANCE = 10.0
# Kürzer gezogene Rechtecke (Fensterpixel) sind nur ein Klick.
MIN_RECT_DRAG = 3.0
# So viele Pixel am Kartenrand zeigt der Beamer nicht: Dort deckt der weich
# skalierte Nebel nicht ganz.
PLAYER_MARGIN = 1
# Beim weichen Skalieren rundet Qt volle Deckkraft stellenweise auf 254 von 255.
# Auf dem Beamer wird der Nebel deshalb zweimal gemalt, dann ist Verdecktes schwarz.
PLAYER_FOG_PASSES = 2
FULL_BRIGHTNESS = 100
# Kampf-Flächen: Farbe, Deckkraft der Füllung, Größen relativ zum Rasterfeld.
AREA_COLOR = QColor("#ff7a1a")
AREA_TEXT = QColor("white")
AREA_FILL = 0.3
AREA_LINE_WIDTH = 0.06
AREA_TEXT_SIZE = 0.4
# Abzeichen für Zustände: Größe relativ zur Figur, Winkel in Grad.
CONDITION_COLOR = QColor("#f5c542")
DEAD_COLOR = QColor("#d11f2f")
CONDITION_SIZE = 0.34
CONDITION_START = -135.0
CONDITION_STEP = 50.0
# Zoom im DM-Fenster, 1 = ganze Karte. Eine Raste am Mausrad sind 120 Einheiten.
MAX_ZOOM = 16.0
ZOOM_STEP = 1.25
WHEEL_NOTCH = 120.0


def _cosmetic_pen(color: QColor, width: float, style: Qt.PenStyle = Qt.PenStyle.SolidLine) -> QPen:
    """Stift mit fester Breite in Bildschirmpixeln, egal wie stark skaliert wird."""
    pen = QPen(color, width, style)
    pen.setCosmetic(True)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def token_shape(token: Token, radius: float) -> QPolygonF:
    """Umriss nach Art: Figur rund, Monster achteckig, Falle Dreieck, Rätsel Raute.

    So unterscheiden Spieler und DM die Arten auch ohne Farbe.
    """
    corners = {
        TokenKind.FIGURE: (CIRCLE_CORNERS, 0.0),
        TokenKind.MONSTER: (8, math.pi / 8),
        TokenKind.TRAP: (3, -math.pi / 2),
        TokenKind.PUZZLE: (4, -math.pi / 2),
    }[token.kind]
    count, start = corners
    return QPolygonF(
        [
            QPointF(
                token.x + radius * math.cos(start + 2 * math.pi * i / count),
                token.y + radius * math.sin(start + 2 * math.pi * i / count),
            )
            for i in range(count)
        ]
    )


def token_label(token: Token) -> str:
    """Text im Objekt: Kürzel bei Figuren und Monstern, "!" bei Fallen, "?" bei Rätseln."""
    if token.kind is TokenKind.TRAP:
        return "!"
    if token.kind is TokenKind.PUZZLE:
        return "?"
    return token.initials


def _swung_end(wall: Wall) -> QPointF:
    """Ende des Türblatts, um 90 Grad um die Angel (Anfang der Strecke) aufgeschwenkt."""
    dx, dy = wall.x1 - wall.x0, wall.y1 - wall.y0
    return QPointF(wall.x0 - dy, wall.y0 + dx)


def _paint_lock(painter: QPainter, wall: Wall) -> None:
    """Vorhängeschloss in der Türmitte: Bügel und Körper, gold mit dunklem Rand."""
    size = wall.length * LOCK_SIZE
    cx, cy = (wall.x0 + wall.x1) / 2, (wall.y0 + wall.y1) / 2
    edge = QPen(DOOR_EDGE, size * 0.12)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
    shackle = QPen(LOCK_COLOR, size * 0.16)
    painter.setPen(shackle)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(QRectF(cx - size * 0.3, cy - size * 0.62, size * 0.6, size * 0.7), 0, 180 * 16)
    painter.setPen(edge)
    painter.setBrush(QBrush(LOCK_COLOR))
    painter.drawRoundedRect(
        QRectF(cx - size / 2, cy - size * 0.25, size, size * 0.75), size * 0.12, size * 0.12
    )
    painter.restore()


def _paint_conditions(painter: QPainter, token: Token, radius: float) -> None:
    """Abzeichen rund um die Figur; "tot" ist ein Kreuz über der ganzen Figur."""
    marks = [condition for condition in token.conditions if condition is not Condition.DEAD]
    size = radius * CONDITION_SIZE
    font = QFont()
    font.setPixelSize(max(1, int(size * 1.1)))
    font.setBold(True)
    painter.setFont(font)
    for index, condition in enumerate(marks):
        angle = math.radians(CONDITION_START + index * CONDITION_STEP)
        center = QPointF(token.x + radius * math.cos(angle), token.y + radius * math.sin(angle))
        painter.setPen(QPen(TOKEN_OUTLINE, size * 0.15))
        painter.setBrush(QBrush(CONDITION_COLOR))
        painter.drawEllipse(center, size, size)
        painter.setPen(TOKEN_OUTLINE)
        box = QRectF(center.x() - size, center.y() - size, 2 * size, 2 * size)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, condition.short)
    if Condition.DEAD in token.conditions:
        painter.setPen(QPen(DEAD_COLOR, radius * 0.2))
        reach = radius * 0.7
        for side in (-1, 1):
            painter.drawLine(
                QPointF(token.x - reach, token.y - side * reach),
                QPointF(token.x + reach, token.y + side * reach),
            )


class MapView(QWidget):
    """Kartenbild mit Raster und Nebel.

    Signals:
        brush_started: Ein Pinselstrich beginnt (für Rückgängig: ein Strich = ein Schritt).
        brush_point: Pinsel an Kartenpunkt (x, y) anwenden.
        rect_finished: Rechteck mit den Kartenecken (x0, y0, x1, y1) anwenden.
        pan_dragged: Mit der rechten Maustaste um (dx, dy) Kartenpixel gezogen.
        resized: Die Größe hat sich geändert (der sichtbare Ausschnitt also auch).
        token_pressed: Token (Nummer) angeklickt; -1 = Klick daneben.
        token_dragged: Token (Nummer) wird nach (x, y) gezogen (Kartenpixel).
        token_dropped: Token (Nummer) bei (x, y) losgelassen.
        wall_drawn: Wand von (x0, y0) nach (x1, y1) gezogen (Werkzeug "Wand ziehen").
        wall_erase_at: Wand nahe (x, y) löschen; dazu die Toleranz in Kartenpixeln.
        door_toggle_at: Tür nahe (x, y) öffnen/schließen; dazu die Toleranz.
        lock_toggle_at: Tür nahe (x, y) ver-/aufschließen; dazu die Toleranz.
        secret_toggle_at: Tür nahe (x, y) geheim/normal; dazu die Toleranz.
        door_drawn: Tür von (x0, y0) nach (x1, y1) gezogen; dazu die Toleranz.
        area_dragged: Kampf-Fläche wird von (x0, y0) nach (x1, y1) gezogen.
        area_drawn: Kampf-Fläche fertig gezogen.
        area_cancelled: Ziehen der Kampf-Fläche abgebrochen.
    """

    brush_started = Signal()
    brush_point = Signal(float, float)
    rect_finished = Signal(float, float, float, float)
    pan_dragged = Signal(float, float)
    resized = Signal()
    token_pressed = Signal(int)
    token_dragged = Signal(int, float, float)
    token_dropped = Signal(int, float, float)
    wall_drawn = Signal(float, float, float, float)
    wall_erase_at = Signal(float, float, float)
    door_toggle_at = Signal(float, float, float)
    lock_toggle_at = Signal(float, float, float)
    secret_toggle_at = Signal(float, float, float)
    door_drawn = Signal(float, float, float, float, float)
    area_dragged = Signal(float, float, float, float)
    area_drawn = Signal(float, float, float, float)
    area_cancelled = Signal()
    route_clicked = Signal(float, float)
    display_changed = Signal()

    def __init__(  # noqa: PLR0915 - hält den ganzen Anzeigezustand
        self, parent: QWidget | None = None, *, interactive: bool = False
    ) -> None:
        """Startet ohne Bild, eingepasst und ohne Raster.

        Args:
            parent: Übergeordnetes Widget.
            interactive: ``True`` im DM-Fenster: Maus bearbeitet den Nebel,
                Nebel wird halbdurchsichtig gezeigt.
        """
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._fog: QImage | None = None
        self._fog_cell_size = 1
        self._darkness: QImage | None = None
        self._map_size: tuple[int, int] = (0, 0)
        self._interactive = interactive
        self._fog_opacity = DM_FOG_OPACITY if interactive else BEAMER_FOG_OPACITY
        self._grid_width = GRID_WIDTH_DM if interactive else GRID_WIDTH_BEAMER
        self._grid: GridSpec | None = None
        self._fixed_scale: float | None = None
        self._center: tuple[float, float] = (0.0, 0.0)
        self._viewport: Rect | None = None
        # Nur Tisch: ganze Karte trotz Maßstab, Drehung (Grad), Helligkeit (Prozent).
        self._overview = False
        self._rotation = 0
        # Rand je Seite (oben, rechts, unten, links) in Fensterpixeln: bleibt schwarz.
        self._margins: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._margin_frame = False
        self._brightness = 100
        self._keystone = Keystone()
        self._tokens: tuple[Token, ...] = ()
        self._token_grid = GridSpec(100.0)
        self._area_grid = GridSpec(100.0)
        self._selected_token: int | None = None
        # Initiative: wer dran ist (Ring) und die Leiste am Tischrand (nur Beamer).
        self._turn_token: int | None = None
        self._initiative_names: tuple[str, ...] = ()
        self._initiative_round = 1
        self._initiative_highlight = True
        self._dragged_token: int | None = None
        # Abstand vom Mauszeiger zur Token-Mitte: Das Token springt beim Anfassen nicht.
        self._drag_offset = (0.0, 0.0)
        self._token_press: QPointF | None = None
        self._token_moved = False
        self._brushing = False
        self._walls: tuple[Wall, ...] = ()
        self._wall_tool: str | None = None
        self._wall_start: QPointF | None = None
        self._area_tool = False
        self._route_tool = False
        # Reiseweg: Wabenmitten in Kartenpixeln und Beschriftung am Ziel.
        self._route: tuple[tuple[float, float], ...] = ()
        self._route_label = ""
        self._route_width = 1.0
        self._area_start: QPointF | None = None
        self._areas: tuple[Area, ...] = ()
        self._units = Units.METRIC
        self._brush_mode = True
        # Pinsel und Rechteck abgeschaltet: nur Figuren ziehen.
        self._fog_locked = False
        self._brush_radius = 0.0
        self._mouse: QPointF | None = None
        self._drag_start: QPointF | None = None
        self._pan_last: QPointF | None = None
        # Zoom und Kartenpunkt in der Fenstermitte (nur DM-Fenster).
        self._zoom = 1.0
        self._zoom_center = (0.0, 0.0)
        self._view_pan_last: QPointF | None = None
        self.setMouseTracking(interactive)

    @property
    def has_map(self) -> bool:
        """Ob gerade ein Bild angezeigt wird."""
        return self._pixmap is not None

    @property
    def has_fog(self) -> bool:
        """Ob gerade Nebel angezeigt wird."""
        return self._fog is not None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        """Setzt das Kartenbild; vorheriger Nebel gehört zur alten Karte und fällt weg.

        Args:
            pixmap: Das Kartenbild.
        """
        self._pixmap = pixmap
        self._map_size = (pixmap.width(), pixmap.height())
        self._zoom = 1.0
        self._view_pan_last = None
        self._fog = None
        self._darkness = None
        self.update()

    def set_fog(self, image: QImage, cell_size: int) -> None:
        """Setzt das Nebelbild (siehe :func:`mapcaster.ui.fog_image.fog_to_image`).

        Args:
            image: Alpha-Bild, eine Zelle pro Pixel.
            cell_size: Kartenpixel pro Zelle.
        """
        self._fog = image
        self._fog_cell_size = cell_size
        self.update()

    def set_darkness(self, image: QImage | None) -> None:
        """Dunkelheit mit Lichtschein (siehe ``light_image``) oder ``None`` für taghell."""
        self._darkness = image
        self.update()

    def set_grid(self, grid: GridSpec | None) -> None:
        """Raster einblenden (``GridSpec``) oder ausblenden (``None``)."""
        self._grid = grid
        self.update()

    def set_tokens(
        self, tokens: tuple[Token, ...], grid: GridSpec, selected: int | None = None
    ) -> None:
        """Token anzeigen. ``grid`` bestimmt ihre Größe (1 Feld = Rasterfeld)."""
        self._tokens = tokens
        self._token_grid = grid
        self._selected_token = selected
        self.update()

    @property
    def turn_token(self) -> int | None:
        """Token mit Ring (dran in der Initiative) oder ``None``."""
        return self._turn_token

    @property
    def initiative_bar(self) -> tuple[tuple[str, ...], int, bool]:
        """Was die Leiste zeigt: Namen, Runde, ob der erste hervorgehoben ist."""
        return self._initiative_names, self._initiative_round, self._initiative_highlight

    def set_turn(self, token_id: int | None) -> None:
        """Hebt das Token hervor, das in der Initiative dran ist (``None`` = keins)."""
        self._turn_token = token_id
        self.update()

    def set_initiative(
        self, names: tuple[str, ...], round_number: int, *, highlight: bool = True
    ) -> None:
        """Leiste am Tischrand: Namen ab dem, der dran ist; leer = keine Leiste.

        Args:
            names: Namen in Zugreihenfolge, wer dran ist zuerst.
            round_number: Kampfrunde.
            highlight: Den ersten Namen als "dran" hervorheben.
        """
        self._initiative_names = names
        self._initiative_round = round_number
        self._initiative_highlight = highlight
        self.update()

    def set_walls(self, walls: tuple[Wall, ...]) -> None:
        """Wände anzeigen (nur im DM-Fenster sinnvoll; leer = ausgeblendet)."""
        self._walls = walls
        self.update()

    def set_wall_tool(self, tool: str | None) -> None:
        """Wand-Werkzeug (eine der ``WALL_``-Konstanten wie :data:`WALL_DRAW`) oder ``None``."""
        self._wall_tool = tool
        self._wall_start = None
        self.update()

    def set_area_tool(self, enabled: bool) -> None:
        """Linke Maustaste zieht Kampf-Flächen (``True``) oder nicht."""
        self._area_tool = enabled
        self._cancel_area()
        self.update()

    def set_route_tool(self, enabled: bool) -> None:
        """Linke Maustaste zeichnet den Reiseweg ein (``True``) oder nicht."""
        self._route_tool = enabled
        self.update()

    def set_route(
        self, points: tuple[tuple[float, float], ...], label: str, width: float = 1.0
    ) -> None:
        """Reiseweg als Wabenmitten (Kartenpixel); ``label`` steht am Ziel, z. B. "3 Tage"."""
        self._route = points
        self._route_label = label
        self._route_width = width
        self.update()

    @property
    def route(self) -> tuple[tuple[float, float], ...]:
        """Der eingezeichnete Reiseweg (Kartenpixel)."""
        return self._route

    def set_areas(self, areas: tuple[Area, ...], grid: GridSpec) -> None:
        """Kampf-Flächen anzeigen; ``grid`` bestimmt ihre Größe."""
        self._areas = areas
        self._area_grid = grid
        self.update()

    def set_units(self, units: Units) -> None:
        """Maßeinheiten für die Beschriftung der Kampf-Flächen."""
        self._units = units
        self.update()

    def _cancel_area(self) -> None:
        if self._area_start is not None:
            self._area_start = None
            self.area_cancelled.emit()

    def token_at(self, x: float, y: float) -> int | None:
        """Nummer des obersten Tokens am Kartenpunkt oder ``None``.

        Fallen liegen unten: Eine Figur in einer Falle bleibt greifbar.
        """
        for token in reversed(_traps_first(self._tokens)):
            if token.contains(x, y, self._token_grid):
                return token.token_id
        return None

    def set_fixed_scale(self, scale: float | None, center: tuple[float, float]) -> None:
        """Fester Maßstab um einen Kartenpunkt oder ``None`` für "ganze Karte einpassen".

        Args:
            scale: Fensterpixel pro Kartenpixel oder ``None``.
            center: Kartenpunkt in der Fenstermitte (nur mit festem Maßstab).
        """
        self._fixed_scale = scale
        self._center = center
        self.update()

    def set_overview(self, enabled: bool) -> None:
        """Zeigt die ganze Karte, auch wenn ein Maßstab eingestellt ist."""
        self._overview = enabled
        self.update()

    def set_rotation(self, degrees: int) -> None:
        """Dreht das Bild im Uhrzeigersinn (0, 90, 180 oder 270 Grad). Nur für den Tisch."""
        self._rotation = degrees
        self.update()
        self.display_changed.emit()

    def set_margins(self, top: int, right: int, bottom: int, left: int) -> None:
        """Rand je Seite in Fensterpixeln; dort bleibt der Tisch schwarz. Nur für den Tisch.

        Das Bild wird nicht gestaucht, nur beschnitten: Die Kalibrierung bleibt gültig.
        """
        self._margins = (max(0, top), max(0, right), max(0, bottom), max(0, left))
        self.update()
        self.resized.emit()
        self.display_changed.emit()

    def copy_display_from(self, other: MapView) -> None:
        """Übernimmt Drehung, Rand(-rahmen), Entzerrung und Helligkeit (z. B. fürs Handout)."""
        self._margin_frame = other._margin_frame
        self._rotation = other._rotation
        self._margins = other._margins
        self._keystone = other._keystone
        self._brightness = other._brightness
        self.update()

    def show_margin_frame(self, visible: bool) -> None:
        """Weißer Rahmen an der Innenkante des Rands (nur beim Einstellen)."""
        self._margin_frame = visible
        self.update()
        self.display_changed.emit()

    def _paint_margin_frame(self, painter: QPainter) -> None:
        if not self._margin_frame:
            return
        left, top, width, height = self._inner()
        painter.resetTransform()
        painter.setOpacity(1.0)
        painter.setClipping(False)
        painter.setPen(QPen(QColor("white"), MARGIN_FRAME_WIDTH))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        half = MARGIN_FRAME_WIDTH / 2
        painter.drawRect(QRectF(left + half, top + half, width - 2 * half, height - 2 * half))

    @property
    def margins(self) -> tuple[int, int, int, int]:
        """Rand oben, rechts, unten, links in Fensterpixeln."""
        return self._margins

    def _inner(self) -> tuple[int, int, int, int]:
        """Fläche innerhalb des Rands: links, oben, Breite, Höhe (mindestens 1 Pixel)."""
        top, right, bottom, left = self._margins
        width = max(1, self.width() - left - right)
        height = max(1, self.height() - top - bottom)
        return min(left, self.width() - 1), min(top, self.height() - 1), width, height

    def set_brightness(self, percent: int) -> None:
        """Dunkelt das Bild ab (100 = volle Helligkeit)."""
        self._brightness = percent
        self.update()
        self.display_changed.emit()

    def set_keystone(self, keystone: Keystone) -> None:
        """Entzerrt das fertige Bild. Nur für den Tisch."""
        self._keystone = keystone
        self.update()
        self.display_changed.emit()

    def section_area(self) -> Rect | None:
        """Ausschnitt der Karte im eingestellten Maßstab, auch während des Überblicks.

        ``None``, wenn ohne Maßstab die ganze Karte gezeigt wird.
        """
        if self._pixmap is None or self._fixed_scale is None:
            return None
        area = self._area()
        return ViewTransform.centered(self._fixed_scale, *self._center, area).visible_map_area(area)

    def _area(self) -> Rect:
        """Zeichenfläche aus Sicht der Karte; bei 90 und 270 Grad sind die Seiten getauscht."""
        _left, _top, width, height = self._inner()
        if self._rotation in (90, 270):
            return Rect(0, 0, height, width)
        return Rect(0, 0, width, height)

    def _rotation_transform(self) -> QTransform:
        """Von der (ungedrehten) Zeichenfläche auf das Widget."""
        left, top, width, height = self._inner()
        shift_x, shift_y = {
            0: (0, 0),
            90: (width, 0),
            180: (width, height),
            270: (0, height),
        }[self._rotation]
        return QTransform().translate(left + shift_x, top + shift_y).rotate(self._rotation)

    def set_viewport_outline(self, area: Rect | None) -> None:
        """Rahmen für den Beamer-Ausschnitt (in Kartenpixeln) oder ``None`` für keinen."""
        self._viewport = area
        self.update()

    @property
    def viewport_outline(self) -> Rect | None:
        """Der eingezeichnete Beamer-Ausschnitt (Kartenpixel) oder ``None``."""
        return self._viewport

    def set_brush_mode(self, *, brush: bool) -> None:
        """Pinsel (``True``) oder Rechteck (``False``) für die Maus."""
        self._brush_mode = brush
        self._drag_start = None
        self.update()

    def set_fog_locked(self, locked: bool) -> None:
        """Ob die linke Taste den Nebel in Ruhe lässt und nur Figuren zieht."""
        self._fog_locked = locked
        self._brushing = False
        self._drag_start = None
        self.update()

    def set_brush_radius(self, radius: float) -> None:
        """Pinselradius in Kartenpixeln (für die Vorschau unter der Maus)."""
        self._brush_radius = radius
        self.update()

    def view_transform(self) -> ViewTransform | None:
        """Wie die Karte gerade im Widget liegt.

        Returns:
            Die Abbildung oder ``None`` ohne Bild bzw. ohne Fläche.
        """
        if self._pixmap is None or self.width() <= 0 or self.height() <= 0:
            return None
        area = self._area()
        if self._fixed_scale is not None and not self._overview:
            return ViewTransform.centered(self._fixed_scale, *self._center, area)
        if self._zoom > 1:
            return ViewTransform.zoomed(*self._map_size, area, self._zoom, self._zoom_center)
        return ViewTransform.fit(*self._map_size, area)

    def map_rect(self) -> Rect | None:
        """Wo die ganze Karte gerade im Widget liegt (in Widget-Pixeln)."""
        transform = self.view_transform()
        if transform is None:
            return None
        return transform.map_rect_to_view(Rect(0, 0, *self._map_size))

    def visible_map_area(self) -> Rect | None:
        """Welcher Teil der Karte (in Kartenpixeln) gerade im Widget zu sehen ist."""
        transform = self.view_transform()
        if transform is None:
            return None
        return transform.visible_map_area(self._area())

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Name von Qt
        """Meldet die neue Größe weiter."""
        super().resizeEvent(event)
        self.resized.emit()

    # --- Zoom (nur DM) -------------------------------------------------------

    @property
    def zoom(self) -> float:
        """Vergrößerung gegenüber der ganz sichtbaren Karte (1 = ganze Karte)."""
        return self._zoom

    def zoom_in(self) -> None:
        """Eine Stufe größer, um die Fenstermitte."""
        self._zoom_at(QPointF(self.width() / 2, self.height() / 2), ZOOM_STEP)

    def zoom_out(self) -> None:
        """Eine Stufe kleiner, um die Fenstermitte."""
        self._zoom_at(QPointF(self.width() / 2, self.height() / 2), 1 / ZOOM_STEP)

    def reset_zoom(self) -> None:
        """Zeigt wieder die ganze Karte."""
        if not self._is_dragging:
            self._zoom = 1.0
            self.update()

    @property
    def _is_dragging(self) -> bool:
        """Ob gerade etwas gezogen wird; dann darf sich die Ansicht nicht ändern."""
        started = (
            self._drag_start,
            self._wall_start,
            self._area_start,
            self._dragged_token,
            self._view_pan_last,
        )
        return self._brushing or any(value is not None for value in started)

    def _zoom_at(self, point: QPointF, factor: float) -> None:
        """Zoomt so, dass der Kartenpunkt unter ``point`` möglichst dort bleibt."""
        transform = self.view_transform()
        if transform is None or not self._interactive or self._is_dragging:
            return
        zoom = min(MAX_ZOOM, max(1.0, self._zoom * factor))
        map_x, map_y = transform.to_map(point.x(), point.y())
        scale = transform.scale * zoom / self._zoom
        self._zoom = zoom
        self._set_zoom_center(
            map_x + (self.width() / 2 - point.x()) / scale,
            map_y + (self.height() / 2 - point.y()) / scale,
        )

    def _set_zoom_center(self, x: float, y: float) -> None:
        self._zoom_center = (x, y)
        transform = self.view_transform()
        if transform is not None:
            # Den wirklich gezeigten Punkt merken: Am Rand wurde evtl. begrenzt.
            self._zoom_center = transform.to_map(self.width() / 2, self.height() / 2)
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Name von Qt
        """Mausrad: um die Maus herum vergrößern oder verkleinern."""
        if not self._interactive or event.buttons() != Qt.MouseButton.NoButton:
            super().wheelEvent(event)
            return
        self._zoom_at(event.position(), ZOOM_STEP ** (event.angleDelta().y() / WHEEL_NOTCH))
        event.accept()

    def _pan_view(self, point: QPointF) -> None:
        transform, last = self.view_transform(), self._view_pan_last
        self._view_pan_last = point
        if transform is None or last is None:
            return
        self._set_zoom_center(
            self._zoom_center[0] - (point.x() - last.x()) / transform.scale,
            self._zoom_center[1] - (point.y() - last.y()) / transform.scale,
        )

    # --- Maus (nur DM) -----------------------------------------------------

    def _to_map(self, point: QPointF) -> tuple[float, float] | None:
        transform = self.view_transform()
        if transform is None:
            return None
        return transform.to_map(point.x(), point.y())

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Links: Pinselstrich oder Rechteck beginnen. Rechts: Ausschnitt verschieben."""
        if not self._interactive:
            super().mousePressEvent(event)
            return
        position = event.position()
        # Die gerade gedrückte Taste zählt noch nicht zu den vorher gehaltenen.
        self._forget_lost_drags(event.buttons() & ~event.button())
        if self._starts_view_pan(event):
            self._view_pan_last = position
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._pan_last = position
            return
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        mapped = self._to_map(position)
        if self._press_tool(position, mapped):
            return
        hit = None if mapped is None else self.token_at(*mapped)
        self.token_pressed.emit(-1 if hit is None else hit)
        if hit is not None and mapped is not None:
            # Ein Token wird gezogen, der Nebel bleibt unberührt.
            self._grab_token(hit, position, mapped)
            return
        if self._brush_mode:
            self._brushing = True
            self.brush_started.emit()
            self._emit_brush(position)
        elif not self._fog_locked:
            self._drag_start = position
        self._mouse = position
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Malt weiter, zieht das Rechteck auf oder verschiebt den Ausschnitt."""
        if not self._interactive:
            super().mouseMoveEvent(event)
            return
        position = event.position()
        self._forget_lost_drags(event.buttons())
        if self._view_pan_last is not None:
            self._pan_view(position)
            return
        if self._pan_last is not None and event.buttons() & Qt.MouseButton.RightButton:
            self._emit_pan(position)
        if self._wall_start is not None or self._area_start is not None:
            self._drag_tool(position)
            return
        if self._dragged_token is not None:
            self._token_moved = self._token_moved or position != self._token_press
            target = self._token_target(position)
            if self._token_moved and target is not None:
                self.token_dragged.emit(self._dragged_token, *target)
            return
        self._mouse = position
        if self._brush_mode and event.buttons() & Qt.MouseButton.LeftButton:
            self._emit_brush(position)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Beendet das Verschieben bzw. schließt ein aufgezogenes Rechteck ab."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._brushing = False
        if self._view_pan_last is not None:
            if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
                self._view_pan_last = None
            return
        if self._interactive and event.button() == Qt.MouseButton.RightButton:
            self._pan_last = None
            return
        if event.button() == Qt.MouseButton.LeftButton and self._finish_tool(event.position()):
            return
        if self._dragged_token is not None and event.button() == Qt.MouseButton.LeftButton:
            token_id, self._dragged_token = self._dragged_token, None
            target = self._token_target(event.position())
            # Ein Klick ohne Ziehen wählt nur aus.
            moved = self._token_moved or event.position() != self._token_press
            if moved and target is not None:
                self.token_dropped.emit(token_id, *target)
            return
        if (
            not self._interactive
            or event.button() != Qt.MouseButton.LeftButton
            or self._drag_start is None
        ):
            super().mouseReleaseEvent(event)
            return
        dragged = event.position() - self._drag_start
        is_click = max(abs(dragged.x()), abs(dragged.y())) < MIN_RECT_DRAG
        start = self._to_map(self._drag_start)
        end = self._to_map(event.position())
        self._drag_start = None
        if not is_click and start is not None and end is not None:
            self.rect_finished.emit(start[0], start[1], end[0], end[1])
        self.update()

    def _forget_lost_drags(self, held: Qt.MouseButton) -> None:
        """Beendet, was ohne gehaltene Taste noch als "wird gezogen" gilt.

        Das Loslassen kommt nicht an, wenn z. B. ein Dialog dazwischenkommt.
        Ohne das hier klebte die Figur an der Maus oder der Pinsel bliebe tot.
        """
        if not held & (Qt.MouseButton.MiddleButton | Qt.MouseButton.RightButton):
            self._view_pan_last = None
        if not held & Qt.MouseButton.LeftButton:
            self._dragged_token = None
            self._drag_start = None
            self._wall_start = None
            self._cancel_area()
            self._brushing = False

    def _starts_view_pan(self, event: QMouseEvent) -> bool:
        """Mittlere Maustaste oder Strg + rechts (Touchpad) verschiebt die gezoomte Ansicht."""
        if self._view_pan_last is not None:
            # Beim Verschieben der Ansicht nichts anderes anfangen.
            return True
        if self._is_dragging or event.buttons() & Qt.MouseButton.LeftButton:
            return False
        control = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        return event.button() == Qt.MouseButton.MiddleButton or (
            control and event.button() == Qt.MouseButton.RightButton
        )

    def _grab_token(self, token_id: int, position: QPointF, mapped: tuple[float, float]) -> None:
        token = next(t for t in self._tokens if t.token_id == token_id)
        self._dragged_token = token_id
        self._drag_offset = (token.x - mapped[0], token.y - mapped[1])
        self._token_press = position
        self._token_moved = False

    def _token_target(self, position: QPointF) -> tuple[float, float] | None:
        """Wohin die Mitte des gezogenen Tokens gehört, oder ``None`` ohne Karte."""
        mapped = self._to_map(position)
        if mapped is None:
            return None
        return mapped[0] + self._drag_offset[0], mapped[1] + self._drag_offset[1]

    def _press_tool(self, position: QPointF, mapped: tuple[float, float] | None) -> bool:
        """Wand- oder Kampf-Werkzeug, falls eins aktiv ist."""
        if self._wall_tool is not None:
            self._press_wall_tool(position, mapped)
            return True
        if self._route_tool:
            if mapped is not None:
                self.route_clicked.emit(*mapped)
            return True
        if self._area_tool and mapped is not None:
            self._area_start = position
        return self._area_tool

    def _drag_tool(self, position: QPointF) -> None:
        self._mouse = position
        ends = None if self._area_start is None else self._map_ends(self._area_start, position)
        if ends is not None:
            self.area_dragged.emit(*ends)
        self.update()

    def _finish_tool(self, position: QPointF) -> bool:
        """Schließt eine gezogene Wand oder Fläche ab, falls es eine gibt."""
        if self._wall_start is not None:
            self._finish_wall(self._wall_start, position)
            return True
        if self._area_start is None:
            return False
        ends = self._map_ends(self._area_start, position)
        self._area_start = None
        if ends is not None:
            self.area_drawn.emit(*ends)
        return True

    def _map_ends(self, start: QPointF, end: QPointF) -> tuple[float, float, float, float] | None:
        transform = self.view_transform()
        if transform is None:
            return None
        return (
            *transform.to_map(start.x(), start.y()),
            *transform.to_map(end.x(), end.y()),
        )

    def _finish_wall(self, start_point: QPointF, end_point: QPointF) -> None:
        """Wand oder Tür fertig gezogen."""
        transform = self.view_transform()
        self._wall_start = None
        self.update()
        ends = self._map_ends(start_point, end_point)
        if transform is None or ends is None:
            return
        if self._wall_tool == WALL_DRAW_DOOR:
            self.door_drawn.emit(*ends, WALL_ERASE_TOLERANCE / transform.scale)
        else:
            self.wall_drawn.emit(*ends)

    def _press_wall_tool(self, position: QPointF, mapped: tuple[float, float] | None) -> None:
        transform = self.view_transform()
        if mapped is None or transform is None:
            return
        # Etwa 10 Bildschirmpixel Spielraum, egal wie stark die Karte verkleinert ist.
        tolerance = WALL_ERASE_TOLERANCE / transform.scale
        if self._wall_tool == WALL_ERASE:
            self.wall_erase_at.emit(mapped[0], mapped[1], tolerance)
        elif self._wall_tool == WALL_DOOR:
            self.door_toggle_at.emit(mapped[0], mapped[1], tolerance)
        elif self._wall_tool == WALL_LOCK:
            self.lock_toggle_at.emit(mapped[0], mapped[1], tolerance)
        elif self._wall_tool == WALL_SECRET:
            self.secret_toggle_at.emit(mapped[0], mapped[1], tolerance)
        else:
            self._wall_start = position
            self._mouse = position

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Name von Qt
        """Blendet die Pinselvorschau aus, wenn die Maus das Fenster verlässt."""
        self._mouse = None
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def _emit_brush(self, point: QPointF) -> None:
        mapped = self._to_map(point)
        if mapped is not None:
            self.brush_point.emit(mapped[0], mapped[1])

    def _emit_pan(self, point: QPointF) -> None:
        transform = self.view_transform()
        last = self._pan_last
        self._pan_last = point
        if transform is None or last is None:
            return
        self.pan_dragged.emit(
            (point.x() - last.x()) / transform.scale,
            (point.y() - last.y()) / transform.scale,
        )

    # --- Zeichnen ------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet Karte, Raster, Nebel und (im DM-Fenster) Ausschnitt und Vorschau."""
        transform = self.view_transform()
        if transform is not None and self._pixmap is not None:
            pixmap = self._pixmap
            paint_warped(
                self, self._keystone, lambda painter: self._paint(painter, transform, pixmap)
            )
        elif self._margin_frame:
            # Noch keine Karte: den Rahmen trotzdem zeigen, sonst ließe sich nichts einstellen.
            paint_warped(self, self._keystone, self._paint_margin_frame)

    def _paint(self, painter: QPainter, transform: ViewTransform, pixmap: QPixmap) -> None:
        if self._interactive or self._rotation in (0, 180):
            self._paint_surface(painter, transform, pixmap, self._rotation_transform())
        else:
            self._paint_turned(painter, transform, pixmap)
        painter.resetTransform()
        self._paint_dimming(painter)
        self._paint_margin_frame(painter)

    def _paint_turned(self, painter: QPainter, transform: ViewTransform, pixmap: QPixmap) -> None:
        """Tisch bei 90 und 270 Grad: erst ungedreht in ein Bild, dann pixelgenau drehen.

        Gedreht gezeichnet lagen die Ränder bei Windows-Skalierung (z. B. 150 %)
        zwischen zwei Bildschirmpixeln. Dort deckte der Nebel die Karte nicht
        ganz ab, und am Kartenrand schien ein feiner Streifen durch.
        """
        ratio = painter.device().devicePixelRatioF()
        area = self._area()
        image = QImage(
            math.ceil(area.width * ratio),
            math.ceil(area.height * ratio),
            QImage.Format.Format_RGB32,
        )
        image.setDevicePixelRatio(ratio)
        image.fill(QColor("black"))
        surface = QPainter(image)
        self._paint_surface(surface, transform, pixmap, QTransform())
        surface.end()
        # Vielfache von 90 Grad dreht Qt Pixel für Pixel, ohne neu abzutasten.
        turned = image.transformed(QTransform().rotate(self._rotation))
        turned.setDevicePixelRatio(ratio)
        painter.resetTransform()
        left, top, _width, _height = self._inner()
        painter.drawImage(QPointF(left, top), turned)

    def _paint_surface(
        self, painter: QPainter, transform: ViewTransform, pixmap: QPixmap, rotation: QTransform
    ) -> None:
        """Karte, Nebel, Figuren und Leisten auf die Fläche (gedreht um ``rotation``)."""
        # Glatte Skalierung: Karte wird nicht pixelig, Nebelkanten werden weich.
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
        painter.setTransform(rotation)
        if not self._interactive:
            painter.setClipRect(self._player_clip(transform))
        # Erst die Karte auf die Fläche, dann die Fläche aufs Fenster drehen.
        painter.setTransform(
            QTransform(
                transform.scale, 0, 0, transform.scale, transform.offset_x, transform.offset_y
            )
            * rotation
        )
        map_width, map_height = self._map_size
        painter.drawPixmap(QPointF(0, 0), pixmap)
        if self._grid is not None:
            self._paint_grid(painter, self._grid)
        if not self._interactive:
            # Beamer: Türen und Token unter den Nebel, damit Spieler im Dunkeln nichts sehen.
            self._paint_player_doors(painter)
            # Unter dem Nebel: Wohin der Weg ins Unbekannte führt, sehen die Spieler nicht.
            self._paint_route(painter)
            self._paint_tokens(painter)
            self._paint_darkness(painter, 1.0)
            # Über der Dunkelheit, sonst wären sie bei Nacht nicht zu sehen.
            self._paint_areas(painter)
        else:
            self._paint_darkness(painter, DM_DARKNESS_OPACITY)
        if self._fog is not None:
            painter.setOpacity(self._fog_opacity)
            # Die letzte Zellreihe/-spalte kann über die Karte hinausragen
            # (aufgerundet). Deshalb genau den Teil nehmen, der die Karte abdeckt.
            source = QRectF(0, 0, map_width / self._fog_cell_size, map_height / self._fog_cell_size)
            for _ in range(1 if self._interactive else PLAYER_FOG_PASSES):
                painter.drawImage(QRectF(0, 0, map_width, map_height), self._fog, source)
            painter.setOpacity(1.0)
        if self._interactive:
            self._paint_walls(painter)
            self._paint_areas(painter)
            self._paint_route(painter)
            self._paint_tokens(painter)
        painter.setTransform(rotation)

        if self._interactive or self._overview:
            self._paint_viewport(painter, transform)
        if self._interactive:
            self._paint_preview(painter, transform)
        else:
            self._paint_initiative(painter)

    def _paint_route(self, painter: QPainter) -> None:
        """Reiseweg: gepunktete Linie, Kreis am Start, Punkt und Tage am Ziel."""
        if not self._route:
            return
        width = self._route_width
        painter.save()
        pen = QPen(ROUTE_COLOR, width * ROUTE_LINE_SHARE)
        pen.setStyle(Qt.PenStyle.DotLine)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        points = [QPointF(x, y) for x, y in self._route]
        painter.drawPolyline(points)
        painter.setPen(QPen(ROUTE_COLOR, width * ROUTE_LINE_SHARE / 2))
        painter.drawEllipse(points[0], width * 0.3, width * 0.3)
        painter.setBrush(ROUTE_COLOR)
        painter.drawEllipse(points[-1], width * 0.22, width * 0.22)
        if self._route_label:
            font = QFont()
            font.setBold(True)
            font.setPixelSize(max(8, round(width * 0.45)))
            path = QPainterPath()
            path.addText(points[-1] + QPointF(width * 0.35, -width * 0.3), font, self._route_label)
            painter.setPen(QPen(QColor(255, 255, 255, 220), max(2.0, width * 0.12)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ROUTE_COLOR)
            painter.drawPath(path)
        painter.restore()

    def _paint_darkness(self, painter: QPainter, opacity: float) -> None:
        if self._darkness is not None:
            painter.setOpacity(opacity)
            painter.drawImage(QRectF(0, 0, *self._map_size), self._darkness)
            painter.setOpacity(1.0)

    def _paint_initiative(self, painter: QPainter) -> None:
        """Leiste oben am Tisch: Runde, dann wer dran ist (hervorgehoben), dann die Übrigen."""
        if not self._initiative_names:
            return
        area = self._area()
        size = max(INITIATIVE_MIN_FONT, area.height * INITIATIVE_FONT_SHARE)
        pad = size * 0.4
        painter.save()
        painter.setClipping(False)
        painter.setOpacity(1.0)
        font = QFont()
        font.setPixelSize(round(size))
        font.setBold(True)
        painter.setFont(font)
        metrics = QFontMetricsF(font)
        height = size + 2 * pad
        painter.fillRect(QRectF(0, 0, area.width, height), INITIATIVE_BACKGROUND)
        x = pad
        labels = (f"Runde {self._initiative_round}", *self._initiative_names)
        for index, text in enumerate(labels):
            width = metrics.horizontalAdvance(text) + 2 * pad
            if x + width > area.width:
                break
            box = QRectF(x, pad / 2, width, height - pad)
            if index == 1 and self._initiative_highlight:
                painter.fillRect(box, TURN_COLOR)
                painter.setPen(INITIATIVE_CURRENT_TEXT)
            else:
                painter.setPen(INITIATIVE_TEXT)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            x += width + pad
        painter.restore()

    def _paint_dimming(self, painter: QPainter) -> None:
        if self._brightness < FULL_BRIGHTNESS:
            painter.setOpacity(1 - self._brightness / FULL_BRIGHTNESS)
            painter.fillRect(self.rect(), QColor("black"))

    def _player_clip(self, transform: ViewTransform) -> QRect:
        """Nur ganze Pixel innerhalb der Karte, damit Spieler nichts Verdecktes sehen.

        Figuren und Türen am Kartenrand ragen über den Nebel hinaus. Und wo die
        Karte mitten in einem Pixel endet, deckt der Nebel diesen nicht ganz ab.
        """
        area = transform.map_rect_to_view(Rect(0, 0, *self._map_size))
        left, top = math.ceil(area.x) + PLAYER_MARGIN, math.ceil(area.y) + PLAYER_MARGIN
        right = math.floor(area.x + area.width) - PLAYER_MARGIN
        bottom = math.floor(area.y + area.height) - PLAYER_MARGIN
        inside = QRect(left, top, max(0, right - left), max(0, bottom - top))
        area = self._area()
        return inside.intersected(QRect(0, 0, int(area.width), int(area.height)))

    def _paint_grid(self, painter: QPainter, grid: GridSpec) -> None:
        map_width, map_height = self._map_size
        pen = QPen(GRID_COLOR, self._grid_width)
        # Kosmetischer Stift: Linienbreite in Fensterpixeln, egal wie stark skaliert wird.
        pen.setCosmetic(True)
        painter.setPen(pen)
        for x in grid.vertical_lines(map_width):
            painter.drawLine(QPointF(x, 0), QPointF(x, map_height))
        for y in grid.horizontal_lines(map_height):
            painter.drawLine(QPointF(0, y), QPointF(map_width, y))

    def _paint_walls(self, painter: QPainter) -> None:
        wall_pen = _cosmetic_pen(WALL_COLOR, WALL_WIDTH)
        closed_pen = _cosmetic_pen(DOOR_COLOR, DOOR_WIDTH)
        secret_pen = _cosmetic_pen(SECRET_DOOR_COLOR, DOOR_WIDTH, Qt.PenStyle.DashLine)
        for wall in self._walls:
            if wall.door and wall.open:
                self._paint_open_door(painter, wall)
                continue
            door_pen = secret_pen if wall.secret else closed_pen
            painter.setPen(door_pen if wall.door else wall_pen)
            painter.drawLine(QPointF(wall.x0, wall.y0), QPointF(wall.x1, wall.y1))
            if wall.locked:
                _paint_lock(painter, wall)

    def _paint_player_doors(self, painter: QPainter) -> None:
        """Türen für die Spieler: Holzbalken, offen aufgeschwenkt, verschlossen mit Schloss."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
        for wall in self._walls:
            if not wall.door:
                continue
            thickness = wall.length * DOOR_THICKNESS
            if wall.open:
                end = _swung_end(wall)
                start = QPointF(wall.x0, wall.y0)
            else:
                start, end = QPointF(wall.x0, wall.y0), QPointF(wall.x1, wall.y1)
            for color, width in ((DOOR_EDGE, thickness * 1.4), (DOOR_WOOD, thickness)):
                pen = QPen(color, width)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawLine(start, end)
            if wall.locked:
                _paint_lock(painter, wall)

    @staticmethod
    def _paint_open_door(painter: QPainter, wall: Wall) -> None:
        """Offene Tür wie im Bauplan: aufgeschwenktes Türblatt plus Bogen, in Grün.

        Die Angel sitzt am Anfang der Strecke, das Blatt steht im rechten Winkel ab.
        """
        dx, dy = wall.x1 - wall.x0, wall.y1 - wall.y0
        hinge = QPointF(wall.x0, wall.y0)
        painter.setPen(_cosmetic_pen(OPEN_DOOR_COLOR, 1, Qt.PenStyle.DotLine))
        painter.drawLine(hinge, QPointF(wall.x1, wall.y1))
        swing = [
            QPointF(
                wall.x0 + dx * math.cos(step) - dy * math.sin(step),
                wall.y0 + dy * math.cos(step) + dx * math.sin(step),
            )
            for step in (math.pi / 2 * i / DOOR_ARC_STEPS for i in range(DOOR_ARC_STEPS + 1))
        ]
        painter.drawPolyline(swing)
        painter.setPen(_cosmetic_pen(OPEN_DOOR_COLOR, DOOR_WIDTH))
        painter.drawLine(hinge, swing[-1])

    def _paint_tokens(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
        for token in _traps_first(self._tokens):
            if token.hidden and not self._interactive:
                continue
            radius = token.radius(self._token_grid)
            selected = self._interactive and token.token_id == self._selected_token
            painter.setOpacity(HIDDEN_TOKEN_OPACITY if token.hidden else 1.0)
            # Fallen belegen ihre Felder ganz; das Zeichen in der Mitte bleibt ein Feld groß.
            area = radius
            if token.kind is TokenKind.TRAP:
                _paint_trap_area(
                    painter, token, radius, self._token_grid.cell_px, selected=selected
                )
                radius = min(radius, self._token_grid.cell_px * TRAP_MARKER_FIELDS / 2)
            outline = QPen(TOKEN_SELECTED if selected else TOKEN_OUTLINE)
            outline.setWidthF(max(1.0, radius * (0.16 if selected else 0.08)))
            if token.hidden:
                outline.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(outline)
            painter.setBrush(QBrush(QColor(token.color)))
            painter.drawPolygon(token_shape(token, radius))
            font = QFont()
            font.setPixelSize(max(1, int(radius * 0.8)))
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(TOKEN_TEXT)
            box = QRectF(token.x - radius, token.y - radius, 2 * radius, 2 * radius)
            if token.icon:
                paint_icon(painter, token.icon, icon_center(token, radius), radius, TOKEN_TEXT)
            else:
                painter.drawText(box, Qt.AlignmentFlag.AlignCenter, token_label(token))
            if token.token_id == self._turn_token:
                ring = QPen(TURN_COLOR, max(1.0, area * TURN_RING_WIDTH))
                painter.setPen(ring)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(token.x, token.y), area * TURN_RING, area * TURN_RING)
            if self._interactive and token.hp_max:
                # Nur am Laptop: Spieler sehen nie, wie es um ein Monster steht.
                _paint_hp_bar(painter, token, area)
            _paint_conditions(painter, token, area)
        painter.setOpacity(1.0)

    def _paint_areas(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
        cell = self._area_grid.cell_px
        for area in self._areas:
            points = [QPointF(x, y) for x, y in area.outline(self._area_grid)]
            if not points:
                continue
            painter.setPen(QPen(AREA_COLOR, cell * AREA_LINE_WIDTH))
            if area.shape is AreaShape.MEASURE:
                painter.drawLine(points[0], points[1])
            else:
                fill = QColor(AREA_COLOR)
                fill.setAlphaF(AREA_FILL)
                painter.setBrush(QBrush(fill))
                painter.drawPolygon(QPolygonF(points))
            self._paint_area_text(painter, area)

    def _paint_area_text(self, painter: QPainter, area: Area) -> None:
        """Größe mit dunklem Rand, damit sie auf jeder Karte lesbar ist."""
        cell = self._area_grid.cell_px
        font = QFont()
        font.setPixelSize(max(1, int(cell * AREA_TEXT_SIZE)))
        font.setBold(True)
        path = QPainterPath()
        path.addText(
            area.x1 + cell / 4, area.y1 - cell / 4, font, area.text(self._area_grid, self._units)
        )
        painter.setBrush(QBrush(AREA_TEXT))
        painter.strokePath(path, QPen(TOKEN_OUTLINE, cell * AREA_TEXT_SIZE / 6))
        painter.fillPath(path, QBrush(AREA_TEXT))

    def _paint_viewport(self, painter: QPainter, transform: ViewTransform) -> None:
        if self._viewport is None:
            return
        area = transform.map_rect_to_view(self._viewport)
        painter.setPen(QPen(VIEWPORT_COLOR, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(area.x, area.y, area.width, area.height))

    def _paint_preview(self, painter: QPainter, transform: ViewTransform) -> None:
        pen = QPen(PREVIEW_COLOR, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self._wall_start is not None and self._mouse is not None:
            color = DOOR_COLOR if self._wall_tool == WALL_DRAW_DOOR else WALL_COLOR
            painter.setPen(QPen(color, WALL_WIDTH, Qt.PenStyle.DashLine))
            painter.drawLine(self._wall_start, self._mouse)
        elif self._wall_tool is not None or self._area_tool:
            return
        elif self._drag_start is not None and self._mouse is not None:
            painter.drawRect(QRectF(self._drag_start, self._mouse).normalized())
        elif self._brush_mode and self._mouse is not None:
            radius = self._brush_radius * transform.scale
            painter.drawEllipse(self._mouse, radius, radius)


def _paint_trap_area(
    painter: QPainter, token: Token, half: float, cell: float, *, selected: bool
) -> None:
    """Die Felder einer Falle: durchscheinend gefüllt, schraffiert, mit Rand.

    So sehen die Spieler nach dem Entdecken, welche Felder gefährlich sind,
    nicht nur, dass dort irgendwo etwas ist.
    """
    # Breite nach der Größe, Länge eigens: z. B. 2 x 4 Felder für einen Gang.
    half_y = token.area_length * cell / 2
    rect = QRectF(token.x - half, token.y - half_y, 2 * half, 2 * half_y)
    color = QColor(token.color)
    fill = QColor(color)
    fill.setAlpha(TRAP_FILL_ALPHA)
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRect(rect)
    painter.setClipRect(rect, Qt.ClipOperation.IntersectClip)
    painter.setPen(QPen(color.darker(150), max(1.0, cell * TRAP_HATCH_STEP * 0.2)))
    step = max(1.0, cell * TRAP_HATCH_STEP)
    reach = 2 * max(half, half_y)
    offset = -reach
    while offset < reach:
        painter.drawLine(
            QPointF(rect.left() + offset, rect.bottom()),
            QPointF(rect.left() + offset + rect.height(), rect.top()),
        )
        offset += step
    painter.restore()
    border = QPen(TOKEN_SELECTED if selected else color, max(1.0, cell * TRAP_BORDER))
    if token.hidden:
        border.setStyle(Qt.PenStyle.DashLine)
    painter.setPen(border)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(rect)


def _traps_first(tokens: tuple[Token, ...]) -> list[Token]:
    """Zeichenreihenfolge: Fallen ganz unten, sonst wie gesetzt."""
    return sorted(tokens, key=lambda token: token.kind is not TokenKind.TRAP)


def _paint_hp_bar(painter: QPainter, token: Token, radius: float) -> None:
    """Balken unter dem Token: grün, ab der Hälfte gelb, ab einem Viertel rot."""
    share = token.hp / token.hp_max
    color = HP_GOOD if share > HP_HEALTHY else HP_HURT if share > HP_WOUNDED else HP_LOW
    width, height = radius * HP_BAR_WIDTH, max(2.0, radius * HP_BAR_HEIGHT)
    rect = QRectF(token.x - width / 2, token.y + radius * 1.05, width, height)
    painter.save()
    painter.setPen(QPen(QColor(15, 15, 15), max(1.0, height * 0.15)))
    painter.setBrush(QColor(15, 15, 15, 200))
    painter.drawRect(rect)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawRect(QRectF(rect.left(), rect.top(), width * share, height))
    painter.restore()
