"""Leistungstest: Wie schnell zeichnet dieser Rechner Karte, Licht und Wasser?

Start mit ``MapCaster.exe --leistungstest``. Zeichnet die Beispielkarte mit
Nebel und prototypischen Effekten (10 Lichter mit Schatten aus der echten
Sichtberechnung, animierte Wasserflecken) in den Auflösungen der
angeschlossenen Bildschirme sowie in Full-HD und 4K. Grundlage für ADR 0011:
Für Animationen sind 33 ms pro Bild (30 Bilder pro Sekunde) das Ziel.

Teil der Composition Root wie ``app.py``: braucht Qt, Beispielkarte und Wände.
"""

import logging
import math
import os
import platform
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
    QImage,
    QPainter,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import QMessageBox, QProgressDialog

from mapcaster.domain.visibility import visibility_polygon
from mapcaster.domain.wall import Wall, walls_from_tile_map
from mapcaster.persistence.tile_map_file import load_tile_map
from mapcaster.ui.sample_map import sample_map_path, sample_project_path

logger = logging.getLogger(__name__)

FRAME_BUDGET_MS = 1000 / 30
STANDARD_RESOLUTIONS: tuple[tuple[int, int], ...] = ((1920, 1080), (3840, 2160))
RUNS = 30
LIGHT_COUNT = 10
LIGHT_RADIUS = 450.0
WATER_SPOTS = 30
REPORT_NAME = "leistungstest.txt"

Resolution = tuple[int, int]
Progress = Callable[[int, int], None]


@dataclass(frozen=True, slots=True)
class Case:
    """Ein gemessener Fall.

    Attributes:
        resolution: Bildgröße in Pixeln.
        name: Was gezeichnet wurde.
        median_ms: Median der Zeit pro Bild.
        p90_ms: 90 % der Bilder waren schneller als das.
    """

    resolution: Resolution
    name: str
    median_ms: float
    p90_ms: float

    @property
    def fits_budget(self) -> bool:
        """Ob auch langsame Bilder (90 %) unter 33 ms bleiben."""
        return self.p90_ms <= FRAME_BUDGET_MS


@dataclass(frozen=True, slots=True)
class Scenery:
    """Was gezeichnet wird: Karte, Nebel, Lichter samt Schatten."""

    pixmap: QPixmap
    fog: QImage
    lights: tuple[tuple[float, float], ...]
    shadows: tuple[QPolygonF, ...]
    shadow_ms: float


def screen_resolutions() -> list[Resolution]:
    """Auflösungen der angeschlossenen Bildschirme in echten Pixeln."""
    found: list[Resolution] = []
    for screen in QGuiApplication.screens():
        size = screen.geometry().size() * screen.devicePixelRatio()
        found.append((size.width(), size.height()))
    return found


def resolutions_to_test(screens: Sequence[Resolution]) -> list[Resolution]:
    """Bildschirme zuerst, dann Full-HD und 4K; doppelte nur einmal."""
    ordered: list[Resolution] = []
    for resolution in [*screens, *STANDARD_RESOLUTIONS]:
        if resolution not in ordered:
            ordered.append(resolution)
    return ordered


def build_scenery() -> Scenery:
    """Beispielkarte, offener Nebel, 10 Lichter mit echter Sichtberechnung."""
    pixmap = QPixmap(str(sample_map_path()))
    walls: tuple[Wall, ...] = walls_from_tile_map(load_tile_map(sample_project_path()), 100)
    fog = QImage(pixmap.width(), pixmap.height(), QImage.Format.Format_Alpha8)
    fog.fill(0)
    lights = tuple(
        (pixmap.width() * (0.15 + 0.17 * (i % 5)), pixmap.height() * (0.2 + 0.5 * (i // 5)))
        for i in range(LIGHT_COUNT)
    )
    start = time.perf_counter()
    polygons = [visibility_polygon(x, y, walls, LIGHT_RADIUS) for x, y in lights]
    shadow_ms = (time.perf_counter() - start) * 1000
    shadows = tuple(QPolygonF([QPointF(px, py) for px, py in poly]) for poly in polygons)
    return Scenery(pixmap, fog, lights, shadows, shadow_ms)


def _water(painter: QPainter, width: int, height: int, now: float) -> None:
    painter.save()
    painter.setOpacity(0.25)
    for index in range(WATER_SPOTS):
        cx = width * (0.5 + 0.04 * (index % 8))
        cy = height * (0.7 + 0.05 * (index // 8))
        gradient = QRadialGradient(QPointF(cx + 30 * math.sin(now + index), cy), 70)
        gradient.setColorAt(0, QColor(160, 220, 255))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        painter.fillRect(QRectF(cx - 50, cy - 50, 100, 100), QBrush(gradient))
    painter.restore()


def _darkness(scenery: Scenery, size: Resolution, scale: float, *, shadows: bool) -> QImage:
    darkness = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    darkness.fill(QColor(0, 0, 0, 220))
    painter = QPainter(darkness)
    painter.setTransform(QTransform(scale, 0, 0, scale, 0, 0))
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    painter.setPen(Qt.PenStyle.NoPen)
    now = time.perf_counter()
    for index, (x, y) in enumerate(scenery.lights):
        # Leichtes Flackern: Radius ändert sich jedes Bild, wie bei einer Fackel.
        radius = LIGHT_RADIUS * (1 + 0.03 * math.sin(now * 7 + index))
        gradient = QRadialGradient(QPointF(x, y), radius)
        gradient.setColorAt(0, QColor(0, 0, 0, 255))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(gradient))
        if shadows:
            painter.drawPolygon(scenery.shadows[index])
        else:
            painter.drawEllipse(QPointF(x, y), radius, radius)
    painter.end()
    return darkness


def draw_frame(
    scenery: Scenery, size: Resolution, *, lights: bool, shadows: bool, water: bool
) -> QImage:
    """Ein Beamer-Bild mit den gewählten Effekten."""
    width, height = scenery.pixmap.width(), scenery.pixmap.height()
    scale = min(size[0] / width, size[1] / height)
    image = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
    painter.setTransform(QTransform(scale, 0, 0, scale, 0, 0))
    painter.drawPixmap(QPointF(0, 0), scenery.pixmap)
    if water:
        _water(painter, width, height, time.perf_counter())
    painter.drawImage(QRectF(0, 0, width, height), scenery.fog)
    if lights:
        painter.resetTransform()
        painter.drawImage(0, 0, _darkness(scenery, size, scale, shadows=shadows))
    painter.end()
    return image


CASES: tuple[tuple[str, bool, bool, bool], ...] = (
    ("Karte + Nebel (heute)", False, False, False),
    ("+ 10 Lichter", True, False, False),
    ("+ 10 Lichter mit Schatten", True, True, False),
    ("+ Schatten + Wasser", True, True, True),
)


def run_benchmark(
    scenery: Scenery,
    resolutions: Sequence[Resolution],
    runs: int = RUNS,
    progress: Progress | None = None,
) -> list[Case]:
    """Misst jeden Fall in jeder Auflösung (je ein Aufwärmbild, dann ``runs`` Bilder)."""
    results: list[Case] = []
    total = len(resolutions) * len(CASES)
    for resolution in resolutions:
        for name, lights, shadows, water in CASES:
            draw_frame(scenery, resolution, lights=lights, shadows=shadows, water=water)
            times: list[float] = []
            for _ in range(runs):
                start = time.perf_counter()
                draw_frame(scenery, resolution, lights=lights, shadows=shadows, water=water)
                times.append((time.perf_counter() - start) * 1000)
            ordered = sorted(times)
            p90 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))]
            results.append(Case(resolution, name, statistics.median(times), p90))
            if progress is not None:
                progress(len(results), total)
    return results


def format_report(results: Sequence[Case], scenery: Scenery, screens: Sequence[Resolution]) -> str:
    """Ergebnis als Text für Datei und Meldung."""
    lines = [
        "MapCaster-Leistungstest",
        f"Rechner: {platform.platform()}, {os.cpu_count()} CPU-Kerne",
        "Bildschirme: " + (", ".join(f"{w}x{h}" for w, h in screens) or "keine erkannt"),
        f"Schatten berechnen ({LIGHT_COUNT} Lichter): {scenery.shadow_ms:.1f} ms "
        "(nur bei Bewegung nötig, nicht jedes Bild)",
        f"Ziel: höchstens {FRAME_BUDGET_MS:.0f} ms pro Bild (30 Bilder pro Sekunde)",
        "",
    ]
    for case in results:
        verdict = "ok" if case.fits_budget else "ZU LANGSAM"
        lines.append(
            f"{case.resolution[0]}x{case.resolution[1]}  {case.name:28s} "
            f"Median {case.median_ms:6.1f} ms  90 % {case.p90_ms:6.1f} ms  {verdict}"
        )
    return "\n".join(lines) + "\n"


def write_report(text: str, folder: Path) -> Path:
    """Speichert den Bericht neben der Logdatei.

    Raises:
        OSError: Wenn nicht geschrieben werden kann.
    """
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / REPORT_NAME
    path.write_text(text, encoding="utf-8")
    logger.info("Leistungstest gespeichert: %s", path)
    return path


def run_with_dialogs(log_dir: Path) -> int:
    """``--leistungstest``: messen mit Fortschrittsanzeige, Ergebnis zeigen und speichern.

    Returns:
        0, auch wenn etwas zu langsam ist (das ist ein Ergebnis, kein Fehler).
    """
    screens = screen_resolutions()
    resolutions = resolutions_to_test(screens)
    dialog = QProgressDialog("Leistungstest läuft …", "", 0, len(resolutions) * len(CASES))
    dialog.setWindowTitle("MapCaster")
    dialog.setCancelButton(None)
    dialog.setMinimumDuration(0)
    dialog.show()

    def progress(done: int, total: int) -> None:
        dialog.setMaximum(total)
        dialog.setValue(done)
        QGuiApplication.processEvents()

    scenery = build_scenery()
    report = format_report(run_benchmark(scenery, resolutions, progress=progress), scenery, screens)
    dialog.close()
    try:
        saved = f"Gespeichert in:\n{write_report(report, log_dir)}"
    except OSError as error:
        logger.exception("Leistungstest nicht gespeichert.")
        saved = f"Konnte nicht gespeichert werden: {error}"
    box = QMessageBox(QMessageBox.Icon.Information, "MapCaster-Leistungstest", saved)
    box.setDetailedText(report)
    box.exec()
    return 0
