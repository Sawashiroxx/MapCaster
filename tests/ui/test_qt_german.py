"""Qts eigene Texte (Ja/Nein, Strg) erscheinen deutsch."""

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from mapcaster.ui.qt_german import install_german_qt


def test_yes_no_and_ctrl_are_german(qtbot: QtBot, qapp: QApplication) -> None:
    translator = install_german_qt(qapp)
    assert translator is not None
    try:
        box = QMessageBox(QMessageBox.Icon.Question, "Frage", "Weiter?")
        qtbot.addWidget(box)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        texts = {button.text().replace("&", "") for button in box.buttons()}
        assert texts == {"Ja", "Nein"}
        native = QKeySequence("Ctrl+S").toString(QKeySequence.SequenceFormat.NativeText)
        assert native == "Strg+S"
    finally:
        qapp.removeTranslator(translator)
