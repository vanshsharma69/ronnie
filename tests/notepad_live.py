"""One-off local test. Run only with permission for a new blank Notepad, text and Edit."""

import os
import subprocess
import threading
import time
from pathlib import Path
import win32gui
from app.automation import control, windows as w
from app.automation.launchers import windows


def run():
    from pywinauto import Desktop

    old = set(windows("notepad.exe"))
    # Windows 11 can restore a previous document. Request a separate new window.
    if len(old) == 1:
        active = next(iter(old))
        win32gui.SetForegroundWindow(active)
        time.sleep(0.3)
        previous = w.current()
        if previous.hwnd != active or previous.title != "notepad.exe":
            raise RuntimeError("Notepad is not active.")
        control.safe_app(previous)
        import pyautogui

        control.guard(previous, threading.Event())
        pyautogui.hotkey("ctrl", "shift", "n")
    else:
        subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32/notepad.exe")])
    for _ in range(80):
        new = set(windows("notepad.exe")) - old
        if len(new) == 1 and win32gui.GetForegroundWindow() in new:
            break
        time.sleep(0.1)
    if len(new) != 1:
        raise RuntimeError("No unique new window. Input cancelled.")
    hwnd = new.pop()
    if win32gui.GetForegroundWindow() != hwnd:
        win32gui.SetForegroundWindow(hwnd)
    time.sleep(0.7)
    t = w.current()
    if t.hwnd != hwnd or t.title != "notepad.exe":
        raise RuntimeError("Focus changed. No input.")
    control.safe_app(t)

    def editor():
        w.require(t, stop)
        root = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
        matches = [
            n
            for n in root.descendants(control_type="Document")
            + root.descendants(control_type="Edit")
            if n.element_info.element.CurrentHasKeyboardFocus
            and not n.element_info.element.CurrentIsPassword
        ]
        if len(matches) != 1:
            raise RuntimeError("Expected one focused editor.")
        return matches[0].iface_text.DocumentRange.GetText(18).strip()

    stop = threading.Event()
    items = w.inspect(t, stop)
    print("Supported controls", [(x.name, x.kind) for x in items[:25]], flush=True)
    edit = w.find(items, "Edit")

    class Approved:
        def check(self, category, detail, event, **kw):
            if kw.get("target") != t or category not in (
                "Screen",
                "Keyboard",
                "Mouse move",
                "Mouse click",
            ):
                raise PermissionError
            if category == "Keyboard" and (not detail.startswith("type Ronnie test\n") or editor()):
                raise PermissionError
            if category.startswith("Mouse") and not detail.startswith("click Edit\n"):
                raise PermissionError

        def log(self, *args):
            print(*args, flush=True)

    if editor():
        raise RuntimeError("Editor is not empty. No input.")
    control.action("type", "Ronnie test", Approved(), stop, lambda _: None)
    time.sleep(0.2)
    if editor() != "Ronnie test":
        raise RuntimeError("Text did not match.")
    print("Verified exact typed text", flush=True)
    if w.find(w.inspect(t, stop), "Edit").center != edit.center:
        raise RuntimeError("Edit changed.")
    control.action("click", "Edit", Approved(), stop, lambda _: None)
    time.sleep(0.35)
    print(
        "Menu options after click",
        [x.name for x in w.inspect(t, stop) if x.name in ("Undo", "Select all", "Find", "Replace")],
    )


if __name__ == "__main__":
    import sys

    if "--approved" not in sys.argv:
        raise SystemExit("Explicit permission required.")
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(1) as pool:
        pool.submit(w.session, run).result()
