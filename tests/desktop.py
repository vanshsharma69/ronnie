"""Run as python -m tests.desktop in an interactive Windows session."""

# ruff: noqa: E402
import time

start = time.perf_counter()
import tempfile
import ctypes
from ctypes.wintypes import POINT
from pathlib import Path
import psutil
from PySide6.QtTest import QTest
from app.main import QApplication, QSettings, Panel, QWidget, Qt, STYLE, QIcon, State, Settings
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage, QPainter, QColor

app = QApplication([])
app.setApplicationName("Ronnie QA")
app.setStyleSheet(STYLE)
app.setWindowIcon(QIcon("assets/character/ronnie.png"))
tmp = tempfile.TemporaryDirectory()
folder = Path(tmp.name)
s = QSettings(str(folder / "qa.ini"), QSettings.IniFormat)
s.setValue("speech", False)
s.setValue("hotkey", "F9")
s.setValue("provider", "ChatGPT via Codex")
s.setValue("pos", QPoint(510, 365))
base = QWidget()
base.setStyleSheet("background:#294461")
base.setGeometry(420, 260, 360, 345)
base.show()
ui = Panel(s, folder)
pet = ui.pet
base.raise_()
QTest.qWait(350)
print("startup including 350ms settle", round(time.perf_counter() - start, 3), flush=True)
u = ctypes.windll.user32
u.WindowFromPoint.argtypes = [POINT]
u.WindowFromPoint.restype = ctypes.c_void_p


def hit(x, y):
    p = pet.mapToGlobal(QPoint(x, y))
    scale = pet.devicePixelRatioF()
    return u.WindowFromPoint(POINT(round(p.x() * scale), round(p.y() * scale)))


def report(name, ok):
    print(name, bool(ok), flush=True)


report("native visible", u.IsWindowVisible(int(pet.winId())))
report("topmost over raised window", hit(74, 74) == int(pet.winId()))
report("transparent corner passes to window", hit(1, 1) == int(base.winId()))
a = pet.grab().toImage()
report("corner alpha", a.pixelColor(0, 0).alpha() == 0)
QTest.qWait(470)
report("animation", pet.grab().toImage() != a)
pos = pet.pos()
QTest.mousePress(pet, Qt.LeftButton, pos=QPoint(65, 65))
QTest.mouseMove(pet, QPoint(97, 85), 50)
QTest.mouseRelease(pet, Qt.LeftButton, pos=QPoint(65, 65))
QTest.qWait(1500)  # a quick drag may be thrown; wait for the glide to settle
report("Qt drag and save", pet.pos() != pos and pet.pos() == s.value("pos"))
ui.through.setChecked(True)
QTest.qWait(300)
report("click through center", hit(74, 74) != int(pet.winId()))
print(
    "handles",
    hit(74, 74),
    int(pet.winId()),
    int(base.winId()),
    pet.pos(),
    hex(u.GetWindowLongW(int(pet.winId()), -20)),
)
ui.through.setChecked(False)
QTest.qWait(300)
report("restored", hit(74, 74) == int(pet.winId()))
base.hide()
from PySide6.QtGui import QEnterEvent

app.sendEvent(pet, QEnterEvent(QPoint(60, 60), QPoint(60, 60), pet.mapToGlobal(QPoint(60, 60))))
QTest.qWait(250)
report("hover response", pet.hovered)
QTest.mouseClick(pet, Qt.LeftButton, pos=QPoint(70, 70))
report("click bounce", pet.emotion is not None and pet.emotion[0] == "joy")
ui.grab().save("docs/welcome.png")
s.setValue("provider", "Offline")
ui.entry.setText("hello")
ui.submit()
QTest.qWait(600)
report("panel and reply", ui.isVisible() and "Namaste" in ui.log.toPlainText())
report("bubble", pet.bubble.isVisible() and "Namaste" in pet.bubble.text())
Path("docs").mkdir(exist_ok=True)
out = QImage(1540, 1160, QImage.Format_ARGB32)
out.fill(QColor("#303039"))
with QPainter(out) as p:
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.scale(2, 2)
    p.drawPixmap(20, 25, ui.grab())
    p.drawPixmap(490, 145, pet.bubble.grab())
    p.drawPixmap(540, 245, pet.grab())
out.save("docs/desktop.png")
ui.hide()
pet.bubble.hide()
for state in State:
    pet.change(state)
    QTest.qWait(45)
pet.change(State.IDLE)
process = psutil.Process()
process.cpu_percent()
QTest.qWait(5000)
print(
    "5s idle CPU percent of one core",
    process.cpu_percent(),
    "working MiB",
    round(process.memory_info().rss / 2**20, 1),
)
dlg = Settings(ui)
dlg.provider.setCurrentText("ChatGPT via Codex")
dlg.show()
QTest.qWait(300)
report("settings", dlg.isVisible())
report("no API field for Codex", not dlg.key.isVisible() and dlg.card.isVisible())
dlg.grab().save("docs/settings.png")
dlg.close()
report("registered stop hotkey", ui.hotkey.ok)
ui.entry.setText("look at my screen")
ui.submit()
u.PostThreadMessageW(ctypes.windll.kernel32.GetCurrentThreadId(), 0x312, 918, 0)
QTest.qWait(250)
report("simulated hotkey stops pending action", ui.stop.is_set() and ui.gate.paused and not ui.busy)
ui.cancel()
ui.hotkey.close()
ui.tray.hide()
pet.close()
ui.close()
s.sync()
from app.ui.overlay import Pet

second = Pet(QSettings(str(folder / "qa.ini"), QSettings.IniFormat))
report("position after recreation", second.pos() == pet.pos())
second.close()
