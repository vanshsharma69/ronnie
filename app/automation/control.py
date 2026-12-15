import os
import subprocess
from pathlib import Path
import psutil
import win32gui as gui
import win32api
from app.automation import windows as w
from app.providers.ai import Notice

APPS = {"notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe"}
ALLOWED = {"notepad.exe", "calculatorapp.exe", "mspaint.exe"}
KEYS = {"select all": ("ctrl", "a"), "undo": ("ctrl", "z"), "tab": ("tab",)}


def launch(app, gate, stop):
    if app == "brave":
        from app.automation.launchers import brave

        return brave(gate, stop)
    if app not in APPS:
        raise Notice("Allowed apps are Notepad, Paint and Calculator.")
    path = Path(os.environ["SystemRoot"]) / "System32" / APPS[app]
    gate.check("Launch app", str(path), stop)
    if stop.is_set():
        raise PermissionError
    subprocess.Popen([str(path)])
    from app.automation.launchers import wait_window

    exe = "calculatorapp.exe" if app == "calculator" else APPS[app]
    return (
        app.title() + " is open."
        if wait_window(exe, stop)
        else "Launch requested. Window not verified."
    )


def safe_app(t):
    proc = psutil.Process(t.pid)
    path = Path(proc.exe()).resolve()
    roots = [Path(os.environ["SystemRoot"]), Path(os.environ["ProgramFiles"]) / "WindowsApps"]
    if path.name.lower() not in ALLOWED or not any(
        path.is_relative_to(root.resolve()) for root in roots
    ):
        raise Notice("Physical input is limited to Windows Notepad, Calculator and Paint.")


def focus(app, gate, stop):
    import win32process

    if app not in APPS:
        raise Notice("Choose Notepad, Paint or Calculator.")
    name = "calculatorapp.exe" if app == "calculator" else APPS[app]
    matches = []

    def visit(hwnd, _):
        if stop.is_set() or not gui.IsWindowVisible(hwnd):
            return
        try:
            pid = win32process.GetWindowThreadProcessId(hwnd)[1]
            if psutil.Process(pid).name().lower() == name:
                matches.append(w.Target(hwnd, pid, name, gui.GetWindowRect(hwnd)))
        except (psutil.Error, gui.error):
            pass

    gui.EnumWindows(visit, None)
    if len(matches) != 1:
        raise Notice("Choose the window manually. No unique target.")
    t = matches[0]
    safe_app(t)
    gate.check("Keyboard", f"Focus {t.title} (PID {t.pid})?", stop)
    if (
        stop.is_set()
        or win32process.GetWindowThreadProcessId(t.hwnd)[1] != t.pid
        or psutil.Process(t.pid).name().lower() != t.title
    ):
        raise Notice("Focus request expired.")
    if gui.IsIconic(t.hwnd):
        gui.ShowWindow(t.hwnd, 9)
    if not stop.is_set():
        gui.SetForegroundWindow(t.hwnd)
    if gui.GetForegroundWindow() != t.hwnd:
        raise Notice("Windows did not grant foreground focus.")
    return "Window focus verified."


def guard(t, stop, point=None):
    w.require(t, stop)
    if point:
        x, y = point
        left, top, r, b = t.rect
        if (
            not left <= x < r
            or not top <= y < b
            or gui.GetAncestor(gui.WindowFromPoint(point), 2) != t.hwnd
        ):
            raise Notice("Target obscured or outside its window.")
    if any(win32api.GetAsyncKeyState(k) & 0x8000 for k in (1, 2, 4, 16, 17, 18, 91, 92)):
        raise Notice("Mouse button or modifier is held.")


def focused(t):
    from pywinauto.uia_defines import IUIA

    ui = IUIA()
    e = ui.iuia.GetFocusedElement()
    if (
        e
        and e.CurrentProcessId == t.pid
        and e.CurrentHasKeyboardFocus
        and not e.CurrentIsPassword
        and e.CurrentIsEnabled
        and e.CurrentControlType
        in (ui.known_control_types["Document"], ui.known_control_types["Edit"])
    ):
        return str(e.GetRuntimeId())
    raise Notice("Focus a non-password editor first.")


def move(t, point, stop, mouse):
    start = last = tuple(mouse.position())
    for i in range(1, 21):
        guard(t, stop, point)
        if tuple(mouse.position()) != last:
            raise Notice("Manual mouse override.")
        last = tuple(round(a + (b - a) * i / 20) for a, b in zip(start, point))
        mouse.moveTo(*last, _pause=False)
        if stop.wait(0.018):
            raise PermissionError
    if tuple(mouse.position()) != point:
        raise Notice("Cursor did not reach the target.")


def action(op, arg, gate, stop, status):
    from app.privacy import protect

    protect(arg)
    if op in ("click", "double click", "right click") and arg.casefold() in (
        "paste",
        "copy",
        "cut",
        "share",
        "print",
        "close",
        "save",
        "save as",
        "close tab",
    ):
        raise Notice("Use the application directly for clipboard, export, save or close actions.")
    import pyautogui as mouse

    mouse.FAILSAFE = True
    if op == "press" and arg not in KEYS:
        raise Notice("Use select all, undo or tab.")
    if op == "type" and (len(arg) > 300 or not arg.isascii() or not arg.isprintable()):
        raise Notice("Use up to 300 printable ASCII characters.")
    t = w.select(gate, stop, status)
    safe_app(t)
    item = None
    edit = None
    point = None
    category = "Mouse move"
    if op in ("type", "press"):
        category = "Keyboard"
        edit = focused(t)
    elif op == "scroll":
        category = "Mouse click"
        if arg not in ("up", "down"):
            raise Notice("Choose up or down.")
        point = tuple(mouse.position())
    elif op in ("move", "click", "right click", "double click"):
        item = w.find(w.inspect(t, stop), arg)
        point = item.center
    else:
        raise Notice("Unknown action.")
    detail = f"{op} {arg}\n{t.title} · PID {t.pid}\n{item or point or edit}\nReturn focus to the target after approval."
    gate.check(category, detail, stop, target=t)
    if item and op != "move":
        gate.check("Mouse click", detail, stop, target=t)
    w.restore(t, stop)
    safe_app(t)
    guard(t, stop, point)
    if edit:
        if focused(t) != edit:
            raise Notice("Editor changed.")
        start = mouse.position()
        if op == "type":
            for c in arg:
                guard(t, stop)
                if start != mouse.position() or focused(t) != edit:
                    raise Notice("Editor or cursor changed. Typing interrupted.")
                guard(t, stop)
                mouse.write(c, _pause=False)
        else:
            guard(t, stop)
            mouse.hotkey(*KEYS[arg])
    elif item:
        if w.find(w.inspect(t, stop), arg) != item:
            raise Notice("Element changed.")
        move(t, point, stop, mouse)
        if op != "move":
            if w.find(w.inspect(t, stop), arg) != item or tuple(mouse.position()) != point:
                raise Notice("Element or cursor changed.")
            guard(t, stop, point)
            mouse.click(
                button="right" if op == "right click" else "left",
                clicks=2 if op == "double click" else 1,
            )
    else:
        if tuple(mouse.position()) != point:
            raise Notice("Place the pointer over the same scroll target and use keyboard approval.")
        mouse.scroll(4 if arg == "up" else -4)
    gate.log(op, "input dispatched")
    return (
        "Cursor position verified."
        if op == "move"
        else "Input dispatched. Check the result in the application."
    )
