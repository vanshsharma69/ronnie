"""Run python -m tests.memory_ui. Uses isolated settings and fictional records."""

import time
import tempfile
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialogButtonBox, QPlainTextEdit
from PySide6.QtTest import QTest
from app.main import Panel, QApplication, QSettings, STYLE
from tests.test_memory import Records


def wait_for(ok):
    for _ in range(200):
        QTest.qWait(15)
        if ok():
            return
    raise AssertionError("Timed out")


def run(folder):
    app = QApplication([])
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    settings = QSettings(str(folder / "probe.ini"), QSettings.IniFormat)
    for k, v in dict(
        provider="Offline", speech=False, memory=True, mute=True, commandKey="Off", liveKey="Off"
    ).items():
        settings.setValue(k, v)
    settings.setValue("permission/Memory", "Always")
    t = time.perf_counter()
    ui = Panel(settings, folder)
    ui.cloud = Records()
    ui.toggle()
    QTest.qWait(100)
    print("Panel including 100ms settle", round(time.perf_counter() - t, 3), flush=True)
    ui.clear()
    for text in (
        "Remember that my current project is Cedar.",
        "Remember that I am learning Python.",
        "Remember that I prefer short answers.",
        "What do you remember about me?",
    ):
        ui.entry.setText(text)
        ui.submit()
        wait_for(lambda: not ui.busy)
    assert len(ui.cloud.data) == 3, ui.log.toPlainText()
    assert "Cedar" in ui.log.toPlainText()
    errors = []

    def test():
        w = ui.memory_window

        def ready():
            return w.content.isEnabled() and w.list.count() > 1

        def fill():
            editor = app.activeModalWidget()
            editor.findChild(QPlainTextEdit).setPlainText("My goal is to publish a study guide.")
            editor.findChild(QDialogButtonBox).button(QDialogButtonBox.Save).click()

        try:
            wait_for(ready)
            w.list.setCurrentRow(1)
            w.pin.click()
            wait_for(ready)
            assert ui.cloud.data[0]["payload"]["pinned"]
            w.grab().save("docs/memory-timeline.png")
            QTimer.singleShot(100, fill)
            w.add.click()
            wait_for(ready)
            assert len(ui.cloud.data) == 4
            w.list.setCurrentRow(1)
            w.archive.click()
            wait_for(ready)
            assert ui.cloud.data[0]["payload"]["archived"]
            w.query.setText("Python")
            w.refresh()
            wait_for(ready)
            assert w.list.count() == 2
        except Exception as exc:
            errors.append((exc, w.status.text()))
        finally:
            w.reject()

    QTimer.singleShot(200, test)
    ui.memory_button.click()
    assert not errors, errors
    print("Typed chat, timeline, pin, add, archive and search passed.", flush=True)
    ui.cancel()
    ui.pet.hide()
    ui.hide()
    app.quit()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        run(Path(root))
