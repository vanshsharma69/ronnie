"""Wrap the original PNG in a Windows icon container for PyInstaller."""

from PySide6.QtGui import QImage
from pathlib import Path

from PySide6.QtCore import Qt

source = QImage("assets/character/ronnie.png")

target = Path("assets/character/ronnie.ico")
if not source.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(
    str(target), "ICO"
):
    raise RuntimeError("ICO writer unavailable")
