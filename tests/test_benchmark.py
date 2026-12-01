"""Tests für den Leistungstest (``--leistungstest``)."""

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from mapcaster import app, benchmark
from mapcaster.benchmark import (
    CASES,
    FRAME_BUDGET_MS,
    LIGHT_COUNT,
    Case,
    build_scenery,
    format_report,
    resolutions_to_test,
    run_benchmark,
    run_with_dialogs,
    screen_resolutions,
    write_report,
)
from mapcaster.persistence.app_paths import AppPaths


def test_resolutions_keep_screens_first_without_duplicates() -> None:
    assert resolutions_to_test([(1920, 1080), (1366, 768)]) == [
        (1920, 1080),
        (1366, 768),
        (3840, 2160),
    ]


def test_screen_resolutions_are_physical_pixels(qapp: QApplication) -> None:
    screens = screen_resolutions()

    assert screens
    assert all(width > 0 and height > 0 for width, height in screens)


def test_scenery_uses_real_shadows(qapp: QApplication) -> None:
    scenery = build_scenery()

    assert len(scenery.lights) == LIGHT_COUNT
    assert len(scenery.shadows) == LIGHT_COUNT
    # Die Beispielkarte hat Wände: Mindestens ein Licht wirft Schatten (mehr Ecken als der Kreis).
    assert max(polygon.size() for polygon in scenery.shadows) > 64
    assert scenery.shadow_ms >= 0


def test_run_benchmark_measures_every_case(qapp: QApplication) -> None:
    seen: list[tuple[int, int]] = []

    results = run_benchmark(
        build_scenery(), [(320, 180)], runs=2, progress=lambda d, t: seen.append((d, t))
    )

    assert [case.name for case in results] == [name for name, *_ in CASES]
    assert all(case.median_ms > 0 and case.p90_ms >= 0 for case in results)
    assert seen[-1] == (len(CASES), len(CASES))


def test_report_marks_slow_cases(qapp: QApplication) -> None:
    fast = Case((1920, 1080), "Karte", 5.0, 8.0)
    slow = Case((3840, 2160), "Schatten", 40.0, FRAME_BUDGET_MS + 1)

    report = format_report([fast, slow], build_scenery(), [(1920, 1080)])

    assert "Bildschirme: 1920x1080" in report
    assert "1920x1080  Karte" in report
    assert report.splitlines()[-2].endswith(" ok")
    assert report.splitlines()[-1].endswith("ZU LANGSAM")
    assert "keine erkannt" in format_report([], build_scenery(), [])


def test_write_report(tmp_path: Path) -> None:
    path = write_report("Bericht\n", tmp_path / "logs")

    assert path.read_text(encoding="utf-8") == "Bericht\n"


def test_run_with_dialogs_saves_and_shows_report(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[str] = []
    monkeypatch.setattr(benchmark, "resolutions_to_test", lambda _screens: [(160, 90)])
    monkeypatch.setattr(benchmark, "RUNS", 1)

    def show(box: QMessageBox) -> int:
        shown.append(box.text() + box.detailedText())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", show)

    assert run_with_dialogs(tmp_path) == 0

    assert (tmp_path / "leistungstest.txt").is_file()
    assert "Gespeichert in" in shown[0]
    assert "160x90" in shown[0]


def test_run_with_dialogs_reports_write_error(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[str] = []
    blocker = tmp_path / "datei"
    blocker.write_text("kein Ordner")
    monkeypatch.setattr(benchmark, "resolutions_to_test", lambda _screens: [(160, 90)])

    def show(box: QMessageBox) -> int:
        shown.append(box.text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", show)

    assert run_with_dialogs(blocker) == 0

    assert "nicht gespeichert" in shown[0]


def test_main_with_switch_runs_benchmark_without_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qapp: QApplication
) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", log_dir=tmp_path / "logs")
    monkeypatch.setattr(AppPaths, "for_current_user", classmethod(lambda _cls: paths))
    seen: list[Path] = []

    def fake(log_dir: Path) -> int:
        seen.append(log_dir)
        return 0

    monkeypatch.setattr(app, "run_with_dialogs", fake)
    monkeypatch.setattr(app, "QApplication", lambda _argv: qapp)

    assert app.main(["--leistungstest"]) == 0
    assert seen == [tmp_path / "logs"]
