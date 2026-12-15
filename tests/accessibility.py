"""Test the UIA allowlist against a dedicated fixture without reading pixels."""

import sys
import threading
import subprocess
import psutil
import time
import win32gui
import win32process

if __name__ == "__main__" and "fixture" in sys.argv:
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget, QVBoxLayout
    from PySide6.QtCore import QTimer

    app = QApplication([])
    w = QWidget()
    w.setStyleSheet("QWidget {background: #3265ab}")
    w.setFixedSize(420, 250)
    w.setWindowTitle("Ronnie UIA fixture")
    layout = QVBoxLayout(w)
    layout.addWidget(QPushButton("Apricot"))
    layout.addWidget(QPushButton("Settings"))
    w.show()
    w.activateWindow()
    QTimer.singleShot(18000, app.quit)
    app.exec()
elif __name__ == "__main__":
    import ctypes

    ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    from app.automation import windows

    proc = subprocess.Popen([sys.executable, "-m", "tests.accessibility", "fixture"])
    from concurrent.futures import ThreadPoolExecutor

    for i in range(60):
        time.sleep(0.1)
        h = win32gui.FindWindow(None, "Ronnie UIA fixture")
        pids = {proc.pid, *[p.pid for p in psutil.Process(proc.pid).children(recursive=True)]}
        if h and win32process.GetWindowThreadProcessId(h)[1] in pids:
            break
    else:
        raise RuntimeError("No sample")
    time.sleep(0.6)

    def fixture():
        assert (
            win32process.GetWindowThreadProcessId(h)[1] in pids
            and win32gui.GetWindowText(h) == "Ronnie UIA fixture"
        )
        return h

    win32gui.GetForegroundWindow = fixture
    t = windows.current()
    windows.SCREEN_APPS.add(t.title)

    def worker():
        items = windows.session(windows.inspect, t, threading.Event())
        assert windows.find(items, "Settings")
        assert not any(i.name == "Apricot" for i in items)
        print("Allowed UI control found. Nonstandard label omitted.")

    with ThreadPoolExecutor(1) as pool:
        pool.submit(worker).result()
    win32gui.PostMessage(t.hwnd, 16, 0, 0)
    proc.wait(timeout=4)
