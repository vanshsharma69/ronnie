"""Qt interaction probe. No live microphone, provider, secrets, or input automation."""

import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox
from app.main import Panel, STYLE

app = QApplication([])
app.setStyleSheet(STYLE)


def wait_for(check):
    for _ in range(200):
        if check():
            return
        QTest.qWait(20)
    raise AssertionError("UI did not reach expected state")


with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    settings = QSettings(str(root / "test.ini"), QSettings.IniFormat)
    settings.setValue("speech", False)
    settings.setValue("handsfree", False)
    ui = Panel(settings, root)
    ui.toggle()
    from PySide6.QtCore import QTimer

    def decide(yes):
        box = app.activeModalWidget()
        if isinstance(box, QMessageBox):
            box.button(QMessageBox.Yes if yes else QMessageBox.No).click()
        else:
            QTimer.singleShot(20, lambda: decide(yes))

    def synthetic(cfg, release, stop, status):
        status("Listening")
        assert release.wait(2)
        return "नमस्ते Ronnie"

    with patch("app.providers.voice.listen", side_effect=synthetic) as listen:
        QTimer.singleShot(60, lambda: decide(False))
        QTest.mouseClick(ui.talk, Qt.LeftButton)
        wait_for(lambda: not ui.busy)
        assert not ui.talk.isChecked() and not listen.called
        QTimer.singleShot(60, lambda: decide(True))
        QTest.mouseClick(ui.talk, Qt.LeftButton)
        wait_for(lambda: listen.called and ui.clock.isActive())
        assert ui.talk.isChecked() and ui.dictating and not ui.release.is_set()
        QTest.mouseClick(ui.talk, Qt.LeftButton)
        wait_for(lambda: not ui.busy)
        assert ui.entry.text() == "नमस्ते Ronnie" and not ui.history
        print("Qt denial, two taps and editable mocked transcript verified")
        assert not ui.talk.isChecked() and not ui.clock.isActive()
        QTimer.singleShot(60, lambda: decide(True))
        QTest.mouseClick(ui.talk, Qt.LeftButton)
        wait_for(lambda: listen.call_count == 2)
        ui.hide()
        assert ui.stop.is_set() and ui.release.is_set() and not ui.busy
        QTest.qWait(100)
        assert ui.entry.text() == "नमस्ते Ronnie"
        print("Closed panel cancels recording and ignores stale result")
    settings.setValue("handsfree", True)
    settings.setValue("speech", True)
    ui.toggle()
    ui.entry.clear()
    with (
        patch("app.providers.voice.listen", side_effect=["hello", "stop"]),
        patch("app.providers.voice.speak") as speak,
    ):
        QTimer.singleShot(60, lambda: decide(True))
        QTest.mouseClick(ui.talk, Qt.LeftButton)
        wait_for(lambda: not ui.busy)
        assert speak.call_count == 1 and not ui.entry.text() and "Namaste" in ui.log.toPlainText()
        print("Hands-free reply and voice stop verified")
    ui.hotkey.close()
    ui.tray.hide()
    ui.pet.close()
    ui.close()
    settings.sync()
