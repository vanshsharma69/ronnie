"""Agent mode: the local Ollama model works through a multi-step task on the laptop.

Each step Ronnie shows the model the window in front (its title and the buttons, links,
boxes and text that Windows UI Automation exposes, numbered) plus what happened so far.
The model replies with one action; Ronnie performs it and reports the result.

Safety: one "Agent control" approval covers the whole task. Every PowerShell command is
shown and approved separately ("Run command"). Payment/password text is refused, password
boxes are never typed into, and Stop / the emergency shortcut / saying "stop" end the loop.
"""

import json
import os
import re
import subprocess
import time

from app.privacy import sensitive
from app import brain
from app.providers.ai import Notice

MAX_STEPS = 15


class Blocked(Notice):
    """A safety refusal: the step is skipped, never retried another way."""


KINDS = {
    "Button",
    "Hyperlink",
    "Edit",
    "MenuItem",
    "TabItem",
    "ListItem",
    "CheckBox",
    "ComboBox",
    "RadioButton",
    "Text",
    "DataItem",
    "TreeItem",
    "Document",
    "SplitButton",
}

SYSTEM = """You are Ronnie's hands on a Windows laptop. Plan how to complete the user's task.
Reply with JSON only: {"steps": [{"action": "...", "arg": "..."}, ...]} with at most 8 steps.

Actions:
- "ronnie": one Ronnie command: "open notepad", "open calculator", "open <app>", "open <website>",
  "play <song> on youtube", "search google for <words>", "volume up", "close <app>"
- "wait": seconds for an app or page to load, e.g. "2"
- "type": text to type into the window in front (put the full text you want written here)
- "press": keys, e.g. "enter", "tab", "ctrl+s", "ctrl+a", "ctrl+l", "escape"
- "click": the exact name of a button, link or box shown on screen, e.g. "Save"
- "scroll": "down" or "up", optionally with an amount, e.g. "down 5"
- "run": one PowerShell command, for files, folders and settings. The user approves it.
- "say": the final message for the user, with any answer they asked for. Always the last step.

Rules: open apps and websites with "ronnie", then "wait" "2". After typing into a search box
or a form field, "press" "enter" to submit. Write real content yourself
(a poem, a note, an email body). Use "run" for files and folders, with $env:USERPROFILE paths.
Never type passwords, card numbers or OTPs. Never buy, pay or send money.
The examples only show the format: never copy their folders, text or apps into your plan.
If the task is unclear, plan just one "say" step that asks the user what they mean."""

# Only for a brain that sees the screenshot (ChatGPT).
SEEING = """
Extra actions, because you can see the attached screenshot:
- "click_at": "x,y" pixel position in the screenshot, for things without a visible name
  (icons, pictures, canvas, video players). Prefer "click" when the thing has a name.
- "double_click_at" / "right_click_at": the same, as a double or right click."""

EXAMPLES = """Examples:
Task: open notepad and write hello world
{"steps": [{"action": "ronnie", "arg": "open notepad"}, {"action": "wait", "arg": "2"}, {"action": "type", "arg": "hello world"}, {"action": "say", "arg": "I wrote hello world in Notepad."}]}

Task: make a folder called Photos on my desktop
{"steps": [{"action": "run", "arg": "New-Item -ItemType Directory -Path \"$env:USERPROFILE\\Desktop\\Photos\" -Force | Out-Null; 'created'"}, {"action": "say", "arg": "I made a Photos folder on your desktop."}]}

Task: go to amazon and search for headphones
{"steps": [{"action": "ronnie", "arg": "open amazon"}, {"action": "wait", "arg": "3"}, {"action": "click", "arg": "Search Amazon"}, {"action": "type", "arg": "headphones"}, {"action": "press", "arg": "enter"}, {"action": "say", "arg": "I searched Amazon for headphones."}]}

Task: open calculator and work out 12 times 7
{"steps": [{"action": "ronnie", "arg": "open calculator"}, {"action": "wait", "arg": "2"}, {"action": "type", "arg": "12*7="}, {"action": "say", "arg": "12 times 7 is 84. It's on the calculator."}]}"""


# Screen ----------------------------------------------------------------------


def front_window():
    """The top visible window that isn't Ronnie's own."""
    import win32gui as gui
    import win32process

    h = gui.GetForegroundWindow()
    seen = 0
    while h and seen < 200:
        seen += 1
        try:
            pid = win32process.GetWindowThreadProcessId(h)[1]
            if (
                pid != os.getpid()
                and gui.IsWindowVisible(h)
                and not gui.IsIconic(h)
                and gui.GetWindowText(h)
            ):
                return h
        except Exception:
            pass
        h = gui.GetWindow(h, 2)  # GW_HWNDNEXT: next window down in z-order
    return None


def read_screen(limit=60, budget=2.5, hwnd=None):
    """(title, [elements]) of the front window; elements keep their UIA wrappers.
    Walks the control tree lazily and stops after `budget` seconds (big apps are slow)."""
    from pywinauto import Desktop

    h = hwnd or target_window()
    if not h:
        return "(no window)", []
    window = Desktop(backend="uia").window(handle=h)
    title = window.window_text()
    items, seen = [], set()
    deadline = time.monotonic() + budget
    for el in window.iter_descendants():
        if time.monotonic() > deadline:
            break
        try:
            kind = el.element_info.control_type
            if hwnd and (
                kind in ("Edit", "Document", "ComboBox")
                or el.element_info.element.CurrentIsPassword
            ):
                continue
            name = (el.window_text() or "").strip()
            if kind not in KINDS or not name or not el.is_visible():
                continue
            r = el.rectangle()
            if r.width() <= 2 or r.height() <= 2:
                continue
            if kind == "Button" and name in ("Minimize", "Maximize", "Restore", "Close"):
                continue
            key = (kind, name[:60])
            if key in seen:
                continue
            seen.add(key)
            items.append((kind, name[:90], el))
        except Exception:
            continue
        if len(items) >= limit:
            break
    return title, items


def front_title():
    import win32gui as gui

    h = target_window()
    return (gui.GetWindowText(h) if h else "") or "(no window)"


def read_screen_safe(limit=60, budget=2.5):
    """read_screen with a hard deadline; ((title, []) if the window doesn't answer)."""
    from app.automation.windows import bounded

    try:
        return bounded(read_screen, limit, budget, timeout=budget + 1.5)
    except TimeoutError:
        return front_title(), []


def describe(title, items):
    lines = [f"Window: {title}"]
    for i, (kind, name, _) in enumerate(items, 1):
        lines.append(f'[{i}] {kind} "{name}"')
    return "\n".join(lines)


# Actions ---------------------------------------------------------------------


SYNTHETIC = {"esc": 0.0}  # when the agent itself last pressed Esc
TARGET = {"hwnd": None}  # the window the agent works in, set when it opens an app


def _alive(h):
    import win32gui as gui

    return bool(h) and gui.IsWindow(h) and gui.IsWindowVisible(h)


def target_window():
    h = TARGET["hwnd"]
    return h if _alive(h) else front_window()


def focus_target():
    """Bring the agent's window to the front and confirm it, or refuse to send input."""
    import win32gui as gui
    from pywinauto import Desktop

    h = target_window()
    if not h:
        raise Notice("There's no window to work in.")
    for _ in range(3):
        if gui.GetForegroundWindow() == h:
            return h
        try:
            Desktop(backend="uia").window(handle=h).set_focus()
        except Exception:
            pass
        time.sleep(0.3)
    if gui.GetForegroundWindow() != h:
        raise Notice(
            f"I couldn't bring “{gui.GetWindowText(h)[:60]}” to the front, so I didn't type."
        )
    return h


def find_app_window(name, before, wait=6.0):
    """After "open NAME": a new window, or an existing one whose title or program matches."""
    import psutil
    import win32gui as gui
    import win32process

    name = name.casefold().strip()
    end = time.monotonic() + wait
    while time.monotonic() < end:
        new, named = [], []

        def visit(h, _):
            if not gui.IsWindowVisible(h) or not gui.GetWindowText(h):
                return
            try:
                pid = win32process.GetWindowThreadProcessId(h)[1]
                if pid == os.getpid():
                    return
                exe = psutil.Process(pid).name().casefold()
            except Exception:
                return
            title = gui.GetWindowText(h).casefold()
            if h not in before and (name in title or name.split()[0] in exe):
                new.append(h)
            elif name in title or exe.startswith(name.split()[0]):
                named.append(h)

        gui.EnumWindows(visit, None)
        if new:  # a window that appeared after the open: the one we just launched
            return new[0]
        time.sleep(0.4)
    # Apps that reuse their window (a browser opening a tab, Notepad adding a tab).
    return named[0] if named else None


def all_windows():
    import win32gui as gui

    found = set()
    gui.EnumWindows(lambda h, _: found.add(h), None)
    return found


def _focused_is_password():
    try:
        from pywinauto.uia_defines import IUIA

        return bool(IUIA().iuia.GetFocusedElement().CurrentIsPassword)
    except Exception:
        return False


def _escape_keys(text):
    return re.sub(r"([{}+^%~()\[\]])", r"{\1}", text).replace("\n", "{ENTER}")


KEY_NAMES = {
    "enter",
    "tab",
    "escape",
    "esc",
    "backspace",
    "delete",
    "space",
    "up",
    "down",
    "left",
    "right",
    "home",
    "end",
    "pageup",
    "pagedown",
    "f5",
    "f11",
    "f1",
    "f2",
    "f3",
    "f4",
    "f6",
    "ctrl",
    "alt",
    "shift",
    "win",
} | set("abcdefghijklmnopqrstuvwxyz0123456789")


def press(keys):
    import pyautogui

    parts = [p.strip().casefold() for p in re.split(r"[+ ]+", keys) if p.strip()]
    parts = ["esc" if p == "escape" else p for p in parts]
    if not parts or len(parts) > 4 or any(p not in KEY_NAMES for p in parts):
        raise Notice(f"Unsupported keys: {keys}")
    if parts == ["alt", "f4"] or parts == ["ctrl", "alt", "delete"]:
        raise Blocked("I don't press that combination.")
    focus_target()
    if "esc" in parts:
        SYNTHETIC["esc"] = time.monotonic()  # so Ronnie's Esc watcher doesn't cancel the task
    pyautogui.hotkey(*parts)
    return f"pressed {'+'.join(parts)}"


def type_text(text):
    from pywinauto.keyboard import send_keys

    if sensitive(text):
        raise Blocked("I don't type payment, password or OTP details.")
    if len(text) > 2000:
        raise Notice("That's too much text to type in one go.")
    focus_target()
    if _focused_is_password():
        raise Blocked("That's a password box. Type passwords yourself.")
    send_keys(_escape_keys(text), with_spaces=True, with_newlines=True, pause=0.01)
    return f"typed {len(text)} characters"


BOXES = {"Edit", "ComboBox", "Document"}


def click(items, arg, box=False):
    """Click by element name ("Save") or list number. `box`: the next step types, so a
    text box named like `arg` beats a button ("Search" box, not the Search button)."""
    from difflib import SequenceMatcher

    arg = str(arg).strip().strip('"[]#')
    chosen = None
    if arg.isdigit() and 1 <= int(arg) <= len(items):
        chosen = items[int(arg) - 1]
    else:
        want = arg.casefold()
        scored = sorted(
            (
                (
                    1.0
                    if name.casefold() == want
                    else 0.9
                    if want in name.casefold()
                    else SequenceMatcher(None, want, name.casefold()).ratio()
                )
                + (0.15 if box and kind in BOXES else 0),
                i,
            )
            for i, (kind, name, _) in enumerate(items)
        )
        if scored and scored[-1][0] >= 0.6:
            chosen = items[scored[-1][1]]
    if chosen is None:
        raise Notice(f"I can't see “{arg}” on screen.")
    kind, name, el = chosen
    if sensitive(name):
        raise Blocked("I don't click payment buttons.")
    focus_target()
    try:
        r = el.rectangle()
        glide(r.mid_point().x, r.mid_point().y)  # so you can see where Ronnie is going
    except Exception:
        pass
    try:
        el.click_input()
    except Exception:
        el.invoke()
    return f'clicked {kind} "{name[:50]}"'


def glide(x, y, seconds=0.22):
    """Move the pointer smoothly to (x, y), easing in and out, so the motion is visible."""
    import pyautogui

    pyautogui.moveTo(int(x), int(y), duration=seconds, tween=pyautogui.easeInOutQuad)


def _point(arg):
    m = re.match(r"\s*\(?\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*\)?\s*$", str(arg))
    if not m:
        raise Notice(f"“{arg}” isn't a position like 640,360.")
    return float(m[1]), float(m[2])


def click_at(arg, button="left", clicks=1):
    """Click a spot ChatGPT picked on the screenshot ("x,y" in screenshot pixels)."""
    import pyautogui
    import win32gui as gui
    from app import live

    x, y = live.to_screen(*_point(arg))
    h = gui.WindowFromPoint((x, y))
    top = gui.GetAncestor(h, 2) if h else 0
    import win32process

    if top and win32process.GetWindowThreadProcessId(top)[1] == os.getpid():
        raise Blocked("That spot is on Ronnie himself.")
    title = gui.GetWindowText(top) if top else ""
    if sensitive(title):
        raise Blocked("I don't click on payment or password pages.")
    glide(x, y)
    if top and gui.GetForegroundWindow() != top:
        TARGET["hwnd"] = top
    pyautogui.click(x, y, clicks=clicks, interval=0.08, button=button)
    return f"clicked at {x},{y}" + (f" in “{title[:40]}”" if title else "")


def scroll(arg):
    import pyautogui

    parts = str(arg).casefold().split()
    direction = parts[0] if parts else "down"
    if direction not in ("up", "down"):
        raise Notice("Scroll up or down.")
    amount = min(20, max(1, int(re.sub(r"\D", "", parts[1]) or 3))) if len(parts) > 1 else 3
    h = focus_target()
    import win32gui as gui

    left, top, right, bottom = gui.GetWindowRect(h)
    x, y = pyautogui.position()
    if not (left <= x < right and top <= y < bottom):
        glide((left + right) // 2, (top + bottom) // 2)
    pyautogui.scroll((120 if direction == "up" else -120) * amount)
    return f"scrolled {direction} {amount}"


def run_command(command, gate, stop):
    from app.permissions import risky_command

    # "$env:USERPROFILE" is a PowerShell variable, not a dollar amount.
    if sensitive(re.sub(r"\$(?=[{\w])", "", command)):
        raise Blocked("That command touches payment or password details.")
    risky = risky_command(command)
    gate.check("Run command", command, stop, always_ask=risky)
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    out = (done.stdout + ("\n" + done.stderr if done.stderr else "")).strip()
    return f"exit {done.returncode}: " + (out[:1200] or "(no output)")


def ronnie(command, cfg, gate, stop):
    from pathlib import Path
    from app import tasks

    ctx = tasks.Ctx(cfg, gate, stop, Path(cfg.get("folder", ".")))
    plan = tasks.understand(command, ctx)
    if plan is None or plan.kind != "run":
        raise Notice(f"“{command}” isn't a Ronnie command.")
    return str(plan.call())[:400]


# Loop ------------------------------------------------------------------------


def plan(goal, note="", cfg=None, stop=None):
    cfg = cfg or {"provider": "Ollama"}
    prompt = f"{EXAMPLES}\n\nTask: {goal}\n{note}\nYour plan as JSON:"
    image = None
    system = SYSTEM
    if cfg.get("provider") == brain.SERVICE:  # ChatGPT can see: show it the screen
        image = _screen_for_planner()
        if image:
            prompt += "\n(A screenshot of the screen right now is attached.)"
            system += SEEING
    reply = brain.ask_json(system, prompt, cfg, stop, image)
    return normalize(reply.get("steps") if isinstance(reply, dict) else None)


def normalize(steps):
    """[(action, arg)] from a model's JSON list of {"action", "arg"} steps."""
    if not isinstance(steps, list):
        return []
    clean = []
    for step in steps[:10]:
        if isinstance(step, dict):
            action = str(step.get("action", "")).strip().casefold()
            arg = step.get("arg", "")
            arg = json.dumps(arg) if isinstance(arg, (dict, list)) else str(arg).strip()
            if action:
                clean.append((action, arg))
    return clean


def run(goal, cfg, gate, stop, post, status=lambda s: None, steps=None):
    """Work on `goal` until the model says done, or MAX_STEPS. Returns the final message.
    `steps`: a plan already made (live mode with ChatGPT), used before asking for one."""
    from app.automation.windows import session

    if sensitive(goal):
        raise Notice("I don't do tasks involving payments, passwords or OTPs.")
    from app.providers.codex import SERVICE

    online = (
        "\n\nChatGPT plans the steps: it receives this task and, if a step fails, the names "
        "of buttons and boxes in the window Ronnie is working in."
        if cfg.get("provider") == SERVICE
        else ""
    )
    gate.check(
        "Agent control",
        f"Let Ronnie use the mouse and keyboard to do this?\n\n{goal}\n\n"
        "Press Esc or say “stop” to interrupt. PowerShell commands ask "
        "separately." + online,
        stop,
    )
    return session(_loop, goal, cfg, gate, stop, post, status, normalize(steps))


def _screen_for_planner():
    """A screenshot for ChatGPT's plan, unless the window is a payment or password page."""
    from app import live

    try:
        title, items = read_screen_safe(40, 1.0)
        if live.private_page(title, [name for _, name, _ in items]):
            return None
        return live.screenshot()
    except Exception:
        return None


def act(action, arg, items, cfg, gate, stop, box=False):
    if action == "ronnie":
        before = all_windows()
        result = ronnie(arg, cfg, gate, stop)
        m = re.match(r"(?:open|launch|start) (.+)", arg.casefold().strip())
        if m:
            h = find_app_window(m[1], before)
            if h:
                TARGET["hwnd"] = h
                TARGET["opened"] = time.monotonic()
                try:
                    focus_target()
                except Notice:
                    pass
        return result
    if action == "open_url":
        from app import web

        web.open_url(gate, stop, arg if arg.startswith("https://") else "https://" + arg, arg)
        return "opened"
    if action == "click":
        return click(items, arg, box)
    if action in ("click_at", "double_click_at", "right_click_at"):
        return click_at(
            arg,
            button="right" if action == "right_click_at" else "left",
            clicks=2 if action == "double_click_at" else 1,
        )
    if action == "scroll":
        return scroll(arg)
    if action == "type":
        return type_text(arg)
    if action == "press":
        return press(arg)
    if action == "run":
        return run_command(arg, gate, stop)
    if action == "wait":
        seconds = min(10.0, max(0.5, float(re.sub(r"[^\d.]", "", arg) or 2)))
        if _alive(TARGET["hwnd"]) and time.monotonic() - TARGET.get("opened", 0) < 8:
            seconds = min(seconds, 0.7)  # the app's window is already up and in front
        stop.wait(seconds)
        return f"waited {seconds:g}s"
    raise Notice(f"Unknown action “{action}”.")


def _loop(goal, cfg, gate, stop, post, status, first=None):
    TARGET["hwnd"] = None
    TARGET["opened"] = 0.0
    done_log, note, count, skipped = [], "", 0, []
    for attempt in range(3):
        status("Thinking")
        steps = first if attempt == 0 and first else plan(goal, note, cfg, stop)
        if not steps:
            return "I couldn't work out how to do that. Try saying it in smaller steps."
        failed = None
        for n, (action, arg) in enumerate(steps):
            if stop.is_set():
                return "Stopped."
            if action == "say":
                return (arg or "Done.") + (" (I skipped one step for safety.)" if skipped else "")
            count += 1
            if count > MAX_STEPS:
                return "That took too many steps, so I stopped. Tell me the next part."
            status("Working")
            items = []
            if action == "click":
                items = read_screen_safe()[1]
            try:
                box = n + 1 < len(steps) and steps[n + 1][0] == "type"
                result = act(action, arg, items, cfg, gate, stop, box)
            except PermissionError:
                return "Stopped: permission was not given."
            except Blocked as e:
                post("hint", f"Step {count}: skipped {action}: {e}")
                skipped.append(str(e))
                continue
            except Exception as e:
                failed = f"{action} {arg[:80]} failed: {e if isinstance(e, Notice) else type(e).__name__}"
                post("hint", f"Step {count}: {failed}")
                break
            done_log.append(f"{action} {arg[:80]} -> {result}")
            post("hint", f"Step {count}: {action} {arg[:60]} → {str(result)[:120]}")
            if action == "run" and result.startswith("exit ") and not result.startswith("exit 0"):
                failed = f"the command failed: {result[:300]}"
                break
            time.sleep(0.15)
        if failed is None:
            return "Done."
        title, items = read_screen_safe(40)
        note = (
            "Already done:\n"
            + "\n".join(done_log[-8:])
            + f"\nProblem: {failed}\nThe screen now shows:\n{describe(title, items)}\n"
            + "Plan only the REMAINING steps, another way. If the task is already complete, "
            + 'reply with just a "say" step.'
        )
    return "I couldn't finish that. " + (failed or "")
