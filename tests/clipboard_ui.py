"""Desktop probe with isolated settings, a fake clipboard and optional real local model."""

import ctypes
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch, Mock

from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from app.main import QApplication, Panel, STYLE, QSettings, arrows


def wait(ok):
    for _ in range(600):
        time.sleep(0.02)
        QApplication.processEvents()
        if ok():
            return
    raise AssertionError("UI timeout")


def external_selection(ui):
    import subprocess
    import win32gui
    from app import clipboard
    from app.automation import windows

    # Only this isolated test editor is allowed for this probe.
    code = """
import win32gui as g, win32con as c
import ctypes, os
ctypes.windll.LoadLibrary("Msftedit.dll")
h = g.CreateWindow("RICHEDIT50W", "before Cedar project after",
    c.WS_OVERLAPPEDWINDOW | c.ES_MULTILINE | c.WS_VISIBLE,
    100, 100, 360, 160, 0, 0, 0, None)
g.SetForegroundWindow(h)
g.SetFocus(h)
g.SendMessage(h, c.EM_SETSEL, 7, 20)
ctypes.windll.user32.AllowSetForegroundWindow(os.getppid())
print(h, flush=True)
g.PumpMessages()
"""
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE) as editor:
        try:
            hwnd = int(editor.stdout.readline())
            target = windows.current()
            assert target.hwnd == hwnd and target.title == "python.exe"
            with patch.object(clipboard, "SELECTION_APPS", {target.title}):
                win32gui.SetForegroundWindow(int(ui.winId()))
                QTest.qWait(200)
                assert win32gui.GetForegroundWindow() == int(ui.winId())
                ui.clip_button.click()
                box = ui.clip_window
                assert ui.selection_target == target, (ui.selection_target, target)
                box.select.click()
                def approve():
                    if ui.dialog and ui.selection_target == target:
                        ui.dialog.pick("once")
                timer = QTimer()
                timer.timeout.connect(approve)
                timer.start(100)
                wait(lambda: box.stop is None)
                timer.stop()
                assert box.preview.toPlainText() == "Cedar project", box.status.text()
                ui.clip_button.click()
        finally:
            editor.terminate()


def probe(root):
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(STYLE + arrows(root))
    settings = QSettings(str(root / "clip.ini"), QSettings.IniFormat)
    for k, v in dict(
        clipKey="Ctrl+Alt+Y",
        commandKey="Off",
        liveKey="Off",
        mute=True,
        speech=False,
        provider="Ollama",
    ).items():
        settings.setValue(k, v)
    ui = Panel(settings, root)
    assert ui.clip_key.ok
    original = "The Cedar team is testing a new app. It have three features."
    clipboard = Mock()
    clipboard.text.return_value = original
    errors = []

    def test():
        dialog = ui.clip_window
        if dialog is None:
            errors.append("shortcut")
            return
        try:
            assert dialog.preview.toPlainText() == original and len(dialog.actions) == 12
            assert dialog.window() is ui and not ui.chat_area.isVisible()
            assert ui.model_picker.isVisible() and not dialog.preview.isReadOnly()
            if "--live" in sys.argv:
                wait(lambda: ui.model_picker.box.count() > 1)
                ui.model_picker.box.setCurrentIndex(1)
                ui.model_picker.box.activated.emit(1)
                assert settings.value("ollama_model") == ui.model_picker.box.currentText()
            dialog.write.click()
            QTest.keyClicks(dialog.preview, "New sentence")
            assert dialog.preview.toPlainText() == "New sentence"
            dialog.copy_input.click()
            clipboard.setText.assert_called_once_with("New sentence")
            clipboard.setText.reset_mock()
            dialog.preview.selectAll()
            dialog.read.click()
            assert dialog.preview.toPlainText() == original
            assert dialog.geometry().width() <= dialog.screen().availableGeometry().width()
            dialog.actions["Fix grammar"].click()
            wait(lambda: dialog.stop is None)
            assert dialog.copy.isEnabled(), dialog.status.text()
            assert "has three" in dialog.output.toPlainText(), dialog.output.toPlainText()
            assert not clipboard.setText.called
            print(
                "DPI", dialog.devicePixelRatioF(), dialog.size(), dialog.status.text(), flush=True
            )
            if "--live" in sys.argv:
                ui.grab().save("docs/clipboard-assistant.png")
            dialog.copy.click()
            clipboard.setText.assert_called_once_with(dialog.output.toPlainText())
            dialog.again.click()
            dialog.cancel_btn.click()
            assert not dialog.output.toPlainText() and dialog.stop is None
            dialog.actions["Fix grammar"].click()
            wait(lambda: dialog.stop is None)
            assert dialog.chat.isEnabled()
            dialog.chat.click()
        except Exception as ex:
            errors.append(ex)
            dialog.reject()

    def exercise():
        QTimer.singleShot(250, test)
        # Windows sends this message to the registering thread on the real shortcut.
        assert ctypes.windll.user32.PostThreadMessageW(
            ctypes.windll.kernel32.GetCurrentThreadId(), 0x312, ui.clip_key.ID, 0
        )
        QTest.qWait(500)
        assert not errors, errors
        assert "has three" in ui.log.toPlainText() and not ui.history
        if "--selection" in sys.argv:
            external_selection(ui)
        settings.setValue("provider", "ChatGPT via Codex")
        ui.model_picker.refresh()
        ui.model_picker.box.setCurrentIndex(1)
        ui.model_picker.box.activated.emit(1)
        assert settings.value("codexChatModel") == ui.model_picker.box.currentText()
        clipboard.text.return_value = "OTP 1234"
        ui.clip_button.click()
        box = ui.clip_window
        assert not box.preview.toPlainText() and box.badge.text() == "ChatGPT via Codex"
        box.load("A test. " * 800, "Clipboard")
        assert len(box.parts) == 2
        box.pages.setCurrentIndex(1)
        assert box.preview.toPlainText() == box.parts[1]
        box.reject()
        ui.entry.setText("the draft")
        ui.entry.selectAll()
        ui.clip_button.click()
        box = ui.clip_window
        assert box.draft
        box.select.click()
        assert box.preview.toPlainText() == "the draft"
        box.output.setPlainText("The draft.")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            box.replace_draft()
            assert ui.entry.text() == "the draft"
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            box.replace_draft()
            assert ui.entry.text() == "The draft.", (box.status.text(), box.draft, ui.entry.selectionStart())
        ui.entry.clear()
        ui.log.selectAll()
        ui.clip_button.click()
        assert "has three" in ui.clip_window.preview.toPlainText()
        ui.clip_button.click()
        assert ui.chat_area.isVisible() and ui.clip_window is None
        ui.cancel()
        ui.hide()
        ui.pet.hide()
        app.quit()

    with patch("app.ui.clipboard.QApplication.clipboard", return_value=clipboard):
        if "--live" in sys.argv:
            exercise()
        else:
            with patch("app.clipboard.transform", return_value=original.replace("have", "has")):
                exercise()
    print("PASS clipboard UI", flush=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        try:
            probe(Path(tmp))
        finally:
            QApplication.instance().aboutToQuit.emit()
