import os
from dataclasses import dataclass
from typing import NamedTuple
import win32gui as gui
import win32process
import pythoncom
import psutil
from app.providers.ai import Notice


class Target(NamedTuple):
    hwnd: int
    pid: int
    title: str
    rect: tuple


def current():
    return window_target(gui.GetForegroundWindow())


def window_target(h):
    try:
        return _window_target(h)
    except (gui.error, psutil.Error):
        raise Notice("The selected window is no longer available.") from None


def _window_target(h):
    if not h or gui.IsIconic(h):
        raise Notice("Choose a visible window.")
    pid = win32process.GetWindowThreadProcessId(h)[1]
    if pid == os.getpid():
        raise Notice("Switch to the intended application and retry.")
    title = psutil.Process(pid).name().lower()
    return Target(h, pid, title, gui.GetWindowRect(h))


def require(target, stop):
    if stop.is_set() or current() != target:
        raise Notice("Stopped. The active window or its position changed.")


def select(gate, stop, status):
    status("Working")
    for _ in range(100):
        if stop.wait(0.08):
            raise PermissionError
        h = gui.GetForegroundWindow()
        if h and win32process.GetWindowThreadProcessId(h)[1] != os.getpid():
            break
    target = current()
    if target.title not in SCREEN_APPS:
        raise Notice(
            "Choose Notepad, Calculator, Paint, File Explorer, VS Code or Brave. Payment apps and chat windows are excluded."
        )
    gate.check(
        "Screen",
        f"Inspect standard controls only in {target.title} (PID {target.pid})? No screenshot, document text or input values. Ronnie will return focus to this window.",
        stop,
        target=target,
    )
    restore(target, stop)
    return target


def restore(target, stop):
    for _ in range(40):
        if stop.wait(0.05):
            raise PermissionError
        if gui.GetForegroundWindow() == target.hwnd:
            require(target, stop)
            return
    raise Notice("Target lost focus. No further action.")


@dataclass(frozen=True)
class Element:
    name: str
    kind: str
    rect: tuple
    identity: str

    @property
    def center(self):
        x, y, r, b = self.rect
        return ((x + r) // 2, (y + b) // 2)


SCREEN_APPS = {
    "notepad.exe",
    "calculatorapp.exe",
    "mspaint.exe",
    "explorer.exe",
    "code.exe",
    "brave.exe",
}
LABELS = set(
    "File|Edit|View|Help|Settings|New|Open|Save|Save as|Print|Close|Close tab|New tab|New window|Undo|Redo|Select all|Find|Replace|Wrap|Zoom|Zoom in|Zoom out|Minimize|Maximize|Restore|Back|Forward|Refresh|Reload|Home|Search|Downloads|Extensions|Explorer|Source Control|Terminal|Run|Selection|Go|Window|Tools|Format|History|Bookmarks|Menu|Cut|Copy|Paste|Clear|Equals|Plus|Minus|Divide|Multiply by|Navigation|Standard|Scientific|Memory|Show navigation|Open file|Open folder|New file|Brushes|Shapes|Colors|Resize|Crop|Sort|Share|Details|Properties".split(
        "|"
    )
)


def inspect(target, stop):
    """Filter in Windows UIA before requesting names. No generic text/value traversal."""
    require(target, stop)
    if target.title not in SCREEN_APPS:
        raise Notice("This app is outside the screen allowlist.")
    from pywinauto.uia_defines import IUIA
    from pywinauto.uia_element_info import UIAElementInfo

    u = IUIA()
    a = u.iuia
    root = a.ElementFromHandle(target.hwnd)
    kinds = ["Button", "MenuItem", "SplitButton", "TabItem", "CheckBox", "RadioButton"]
    names = a.CreateOrConditionFromArray([u.build_condition(title=n) for n in LABELS])
    types = a.CreateOrConditionFromArray([u.build_condition(control_type=k) for k in kinds])
    # The browser exposes only native toolbar controls. Exclude web document descendants.
    cond = a.CreateAndCondition(names, types)
    matches = root.FindAll(4, cond)
    items = []
    for idx in range(min(150, matches.Length)):
        if stop.is_set():
            raise PermissionError
        raw = matches.GetElement(idx)
        if raw.CurrentIsPassword or raw.CurrentIsOffscreen or not raw.CurrentIsEnabled:
            continue
        if target.title in ("code.exe", "brave.exe"):
            parent = raw
            for _ in range(40):
                parent = a.ControlViewWalker.GetParentElement(parent)
                if not parent or parent.CurrentControlType == u.known_control_types["Document"]:
                    break
                if a.CompareElements(parent, root):
                    break
            if not parent or not a.CompareElements(parent, root):
                continue
        info = UIAElementInfo(raw)
        name = info.name.strip()
        r = info.rectangle
        if name in LABELS and r.width() > 0 and r.height() > 0:
            items.append(
                Element(
                    name,
                    info.control_type,
                    (r.left, r.top, r.right, r.bottom),
                    str(info.runtime_id),
                )
            )
    require(target, stop)
    return items


def find(items, name):
    matches = [x for x in items if x.name.casefold() == name.casefold()]
    if len(matches) != 1:
        raise Notice(
            "Expected one exact accessible label. Use inspect to check names or narrow the window."
        )
    return matches[0]


def bounded(fn, *args, timeout=3.0):
    """`session(fn, *args)` with a hard deadline. A window that doesn't answer UI Automation
    can block a single call forever (the time budget inside a walk can't interrupt it), so
    the call runs on a daemon thread and TimeoutError is raised if it takes too long."""
    import threading

    box = {}
    done = threading.Event()

    def work():
        try:
            box["value"] = session(fn, *args)
        except BaseException as e:  # handed to the caller below
            box["error"] = e
        finally:
            done.set()

    threading.Thread(target=work, daemon=True, name="ui-automation").start()
    if not done.wait(timeout):
        raise TimeoutError("The window didn't answer UI Automation in time.")
    if "error" in box:
        raise box["error"]
    return box["value"]


def session(fn, *args):
    import ctypes

    pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
    user = ctypes.windll.user32
    user.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    previous = user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        return fn(*args)
    finally:
        if previous:
            user.SetThreadDpiAwarenessContext(ctypes.c_void_p(previous))
        pythoncom.CoUninitialize()
