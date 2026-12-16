"""Predefined laptop tasks Ronnie runs locally, without any AI service.

Each task is a fixed action. Spoken or typed requests are matched to a task by
similarity; unclear requests get up to three numbered choices. Nothing here
runs a user-supplied command line, path or URL.
"""

import ast
import ctypes
import datetime
import difflib
import operator
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.providers.ai import Notice

SYSTEM32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STRONG = 0.84  # run directly from speech
TYPED = 0.93  # typed chat must be almost exact, so ordinary questions reach the AI
NEAR = 0.62  # offer as a numbered choice; weaker requests go to the AI instead


class Choices(str):
    """A reply that offers numbered tasks to pick from."""

    options = ()
    other = None  # command template for an answer that isn't on the list, e.g. "play {} on youtube"


@dataclass
class Ctx:
    cfg: dict
    gate: object
    stop: threading.Event
    folder: Path = field(default_factory=Path.cwd)

    def check(self, category, detail):
        self.gate.check(category, detail, self.stop)

    def remote(self, kind, value=None):
        hook = self.cfg.get("remote")
        if hook:
            hook(kind, value)


@dataclass
class Task:
    key: str
    title: str
    group: str
    phrases: tuple
    run: object
    hint: str = ""
    command: str = ""  # typed text that runs this option, when it differs from the title


# Matching -----------------------------------------------------------------

FILLER = re.compile(
    r"^(?:(?:hey|hi|ok|okay)\s+)?(?:ronnie|ronny|ronin|ronan|रोनी|रॉनी)\b[\s,]*"
    r"|^(?:(?:can|could|would|will)\s+you\s+|please\s+|kindly\s+|just\s+|i\s+want\s+(?:you\s+)?to\s+"
    r"|i\s+want\s+|i\s+need\s+(?:you\s+)?to\s+|i'd\s+like\s+(?:you\s+)?to\s+|let's\s+)+"
)


def clean(text):
    t = str(text).casefold().replace("’", "'")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)
    t = re.sub(r"[,!?।;\"“”()\[\]{}]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for _ in range(3):
        t = FILLER.sub("", t).strip()
    t = re.sub(r"\s+(?:please|for me|now|right now|quickly)$", "", t)
    return t.strip()


def similarity(said, phrase):
    if said == phrase:
        return 1.0
    ratio = difflib.SequenceMatcher(None, said, phrase).ratio()
    a, b = set(said.split()), set(phrase.split())
    overlap = len(a & b) / max(1, len(a | b))
    score = max(ratio, 0.5 * ratio + 0.5 * overlap)
    # "turn the volume up a bit" contains "volume up": strong, if not much else was said.
    if len(phrase) >= 4 and re.search(r"(?:^|\s)" + re.escape(phrase) + r"(?:\s|$)", said):
        if len(said.split()) <= len(phrase.split()) + 4:
            score = max(score, 0.9)
    return score


def rank(said, tasks):
    best = {}
    for task in tasks:
        score = max(similarity(said, p) for p in (task.title.casefold(),) + task.phrases)
        best[task.key] = (score, task)
    return sorted(best.values(), key=lambda x: -x[0])


ORDINALS = [  # strongest first: "the second one" means 2, not 1
    [
        {"1st", "first", "pehla", "pehli", "pahla", "pahli", "पहला", "पहली"},
        {"1", "one", "won", "ek", "एक"},
    ],
    [{"2nd", "second", "dusra", "doosra", "dusri", "दूसरा", "दूसरी"}, {"2", "two", "दो"}],
    [{"3rd", "third", "teesra", "tisra", "तीसरा", "तीसरी"}, {"3", "three", "teen", "तीन"}],
]
CANCEL = {
    "cancel",
    "none",
    "nothing",
    "no",
    "never mind",
    "nevermind",
    "stop",
    "kuch nahi",
    "rehne do",
    "chhodo",
    "छोड़ो",
    "रहने दो",
    "कुछ नहीं",
    "none of them",
    "none of these",
    "nahi",
    "no thanks",
    "नहीं",
}


def is_cancel(said):
    return clean(said) in CANCEL


def pick(said, options):
    """Resolve "1", "the second one", "teesra" or a task name to one of the options."""
    t = clean(said)
    words = t.replace("-", " ").split()
    for level in (0, 1):
        for i, names in enumerate(ORDINALS[: len(options)]):
            if any(w in names[level] for w in words):
                return options[i]
    if len(words) <= 2 and words and words[-1] in ("do", "to", "too") and len(options) >= 2:
        return options[1]  # Hindi "do" (two), or a mis-heard "two"
    scored = rank(t, options)
    if scored and scored[0][0] >= 0.62:
        return scored[0][1]
    return None


def number_word(text):
    words = {
        "a": 1,
        "an": 1,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "eleven": 11,
        "twelve": 12,
        "fifteen": 15,
        "twenty": 20,
        "twenty five": 25,
        "thirty": 30,
        "forty": 40,
        "forty five": 45,
        "fifty": 50,
        "sixty": 60,
        "ninety": 90,
        "ek": 1,
        "do": 2,
        "teen": 3,
        "char": 4,
        "paanch": 5,
        "panch": 5,
        "das": 10,
        "pandrah": 15,
        "bees": 20,
        "tees": 30,
    }
    return words.get(text.strip())


UNIT = r"(hours?|hrs?|ghante|ghanta|minutes?|mins?|minute|seconds?|secs?)"
NUM = r"(\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty five|twenty|thirty|forty five|forty|fifty|sixty|ninety|ek|do|teen|char|paanch|panch|das|pandrah|bees|tees)"


def duration(text):
    """Seconds in phrases like "10 minutes", "an hour and a half", "1 hour 20 min"."""
    t = clean(text)
    t = t.replace("half an hour", "30 minutes").replace("half hour", "30 minutes")
    t = re.sub(r"(\d+)\s*(?:and a half|\.5) hours?", lambda m: f"{int(m[1]) * 60 + 30} minutes", t)
    t = t.replace("an hour and a half", "90 minutes").replace("hour and a half", "90 minutes")
    total = 0.0
    for m in re.finditer(NUM + r"\s*" + UNIT + r"\b", t):
        n = float(m[1]) if m[1][0].isdigit() else number_word(m[1])
        unit = m[2]
        total += n * (3600 if unit[0] in "hg" else 60 if unit.startswith("m") else 1)
    return int(total) if total > 0 else None


def clock(text):
    """Seconds until "5 pm", "17:30" or "6:15 am" today or tomorrow."""
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a m|p m)?\b", clean(text))
    if not m or (not m[2] and not m[3]):
        return None
    hour, minute = int(m[1]), int(m[2] or 0)
    half = (m[3] or "").replace(" ", "")
    if half == "pm" and hour < 12:
        hour += 12
    if half == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    now = datetime.datetime.now()
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if due <= now:
        due += datetime.timedelta(days=1)
    return int((due - now).total_seconds())


def say_duration(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    parts = []
    if h:
        parts.append(f"{h} hour" + ("s" if h != 1 else ""))
    if m:
        parts.append(f"{m} minute" + ("s" if m != 1 else ""))
    if s and not h:
        parts.append(f"{s} second" + ("s" if s != 1 else ""))
    return " and ".join(parts) or "0 seconds"


# Scheduling (timers, reminders, focus sessions) ------------------------------


class Scheduler:
    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()
        self.seq = 0
        self.alert = None  # set by the UI: alert(message)

    def add(self, seconds, message, label, then=None):
        with self.lock:
            self.seq += 1
            ident = self.seq
            timer = threading.Timer(seconds, self.fire, (ident,))
            timer.daemon = True
            self.items[ident] = dict(
                label=label, message=message, due=time.time() + seconds, timer=timer, then=then
            )
        timer.start()
        return ident

    def fire(self, ident):
        with self.lock:
            item = self.items.pop(ident, None)
        if not item:
            return
        if self.alert:
            self.alert(item["message"])
        if item["then"]:
            item["then"]()

    def cancel(self, prefix=""):
        with self.lock:
            gone = [i for i, x in self.items.items() if x["label"].startswith(prefix)]
            for i in gone:
                self.items.pop(i)["timer"].cancel()
        return len(gone)

    def describe(self):
        with self.lock:
            items = sorted(self.items.values(), key=lambda x: x["due"])
        now = time.time()
        return [f"{x['label']} · {say_duration(max(0, x['due'] - now))} left" for x in items]


SCHEDULER = Scheduler()


# Laptop controls --------------------------------------------------------------


def keys(vk, times=1):
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)


VOLUME_MUTE, VOLUME_DOWN, VOLUME_UP = 0xAD, 0xAE, 0xAF
MEDIA_NEXT, MEDIA_PREV, MEDIA_PLAY = 0xB0, 0xB1, 0xB3


def volume(ctx, delta=None, level=None, mute=False):
    ctx.check("Laptop control", "Change the volume")
    if mute:
        keys(VOLUME_MUTE)
        return "Toggled mute."
    if level is not None:
        level = max(0, min(100, level))
        keys(VOLUME_DOWN, 50)
        keys(VOLUME_UP, round(level / 2))
        return f"Volume set to {level}%."
    keys(VOLUME_UP if delta > 0 else VOLUME_DOWN, abs(delta) // 2)
    return "Volume up." if delta > 0 else "Volume down."


def media(ctx, vk, said):
    ctx.check("Laptop control", said)
    keys(vk)
    return said + "."


def brightness(ctx, delta=None, level=None):
    ctx.check("Laptop control", "Change screen brightness")
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        wmi = win32com.client.GetObject(r"winmgmts:\\.\root\WMI")
        now = [m.CurrentBrightness for m in wmi.ExecQuery("SELECT * FROM WmiMonitorBrightness")]
        if not now:
            raise Notice("This display doesn't support brightness control.")
        value = max(0, min(100, level if level is not None else now[0] + delta))
        for m in wmi.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"):
            m.WmiSetBrightness(1, int(value))
        return f"Brightness set to {int(value)}%."
    except Exception as e:
        if isinstance(e, Notice):
            raise
        raise Notice("This display doesn't support brightness control.") from e
    finally:
        pythoncom.CoUninitialize()


def theme(ctx, light):
    ctx.check("Laptop control", "Switch to " + ("light" if light else "dark") + " mode")
    import winreg

    path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, int(light))
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "ImmersiveColorSet", 2, 1000, None)
    return ("Light" if light else "Dark") + " mode is on."


def settings_page(ctx, page, name):
    os.startfile("ms-settings:" + page)
    return f"Opened {name} settings."


def lock(ctx):
    ctx.check("Laptop control", "Lock the computer")
    ctypes.windll.user32.LockWorkStation()
    return "Locked."


def power(ctx, mode):
    detail = {
        "sleep": "Put the laptop to sleep now?",
        "shutdown": "Shut down the laptop in 60 seconds? Save your work first.",
        "restart": "Restart the laptop in 60 seconds? Save your work first.",
    }[mode]
    ctx.check("Power", detail)
    if mode == "sleep":
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
        return "Going to sleep."
    flag = "/s" if mode == "shutdown" else "/r"
    subprocess.Popen([str(SYSTEM32 / "shutdown.exe"), flag, "/t", "60"], creationflags=NO_WINDOW)
    verb = "Shutting down" if mode == "shutdown" else "Restarting"
    return f"{verb} in 60 seconds. Say “cancel shutdown” to stop it."


def cancel_shutdown(ctx):
    subprocess.run([str(SYSTEM32 / "shutdown.exe"), "/a"], creationflags=NO_WINDOW, timeout=10)
    return "Cancelled the shutdown."


def battery(ctx):
    import psutil

    b = psutil.sensors_battery()
    if b is None:
        return "I couldn't find a battery. This looks like a desktop."
    text = f"Battery is at {round(b.percent)}%"
    if b.power_plugged:
        return text + (", fully charged." if b.percent >= 99 else " and charging.")
    if b.secsleft and b.secsleft > 0:
        return text + f", about {say_duration(b.secsleft - b.secsleft % 60)} left."
    return text + "."


def screenshot(ctx):
    ctx.check("Laptop control", "Take a screenshot of all screens")
    import mss
    import mss.tools

    ctx.remote("hide", 1500)
    time.sleep(0.45)
    folder = known("pictures") / "Screenshots"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / datetime.datetime.now().strftime("Ronnie %Y-%m-%d %H-%M-%S.png")
    with mss.mss() as shot:
        image = shot.grab(shot.monitors[0])
        mss.tools.to_png(image.rgb, image.size, output=str(path))
    return f"Screenshot saved to Pictures › Screenshots › {path.name}."


def now_time(ctx):
    return datetime.datetime.now().strftime("It's %I:%M %p.").replace(" 0", " ")


def today(ctx):
    return datetime.datetime.now().strftime("Today is %A, %d %B %Y.")


# Files ------------------------------------------------------------------------


def known(name):
    try:
        from win32com.shell import shell, shellcon

        ids = dict(
            downloads=shellcon.FOLDERID_Downloads,
            documents=shellcon.FOLDERID_Documents,
            desktop=shellcon.FOLDERID_Desktop,
            pictures=shellcon.FOLDERID_Pictures,
            music=shellcon.FOLDERID_Music,
            videos=shellcon.FOLDERID_Videos,
        )
        return Path(shell.SHGetKnownFolderPath(ids[name]))
    except Exception:
        return Path.home() / name.title()


def open_folder(ctx, name):
    path = known(name)
    if not path.is_dir():
        raise Notice(f"I couldn't find your {name.title()} folder.")
    os.startfile(path)
    return f"Opened {name.title()}."


RISKY = {".exe", ".msi", ".msix", ".appx", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse", ".wsf"}
RISKY |= {".lnk", ".scr", ".com", ".hta", ".reg", ".jar", ".url"}
PARTIAL = {".crdownload", ".part", ".tmp", ".download", ".partial"}


def latest_download(ctx):
    folder = known("downloads")
    files = [
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() not in PARTIAL and not p.name.startswith(".")
    ]
    if not files:
        return "Your Downloads folder is empty."
    latest = max(files, key=lambda p: p.stat().st_mtime)
    if latest.suffix.lower() in RISKY:
        subprocess.Popen(
            [str(SYSTEM32.parent / "explorer.exe"), "/select,", str(latest)],
            creationflags=NO_WINDOW,
        )
        return f"Your latest download is {latest.name}. It's a program, so I only showed it in the folder."
    ctx.check("Launch app", "Open your latest download: " + latest.name)
    os.startfile(latest)
    return f"Opened {latest.name}."


KINDS = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".svg", ".tiff", ".ico"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".csv"}
    | {".ppt", ".pptx", ".md", ".epub"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".m4v"},
    "Music": {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg", ".opus"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"},
    "Installers": {".exe", ".msi", ".msix", ".appx", ".appxbundle"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".ipynb", ".java", ".c", ".cpp"},
}


def unique(path):
    if not path.exists():
        return path
    for i in range(2, 1000):
        candidate = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not candidate.exists():
            return candidate
    raise Notice("Too many files with the same name.")


def sort_downloads(ctx):
    folder = known("downloads")
    plan = {}
    for p in folder.iterdir():
        if not p.is_file() or p.suffix.lower() in PARTIAL or p.name.startswith("."):
            continue
        kind = next((k for k, ext in KINDS.items() if p.suffix.lower() in ext), None)
        if kind:
            plan.setdefault(kind, []).append(p)
    if not plan:
        return "Downloads is already tidy."
    summary = ", ".join(f"{k} {len(v)}" for k, v in sorted(plan.items()))
    ctx.check("Files cleanup", f"Move files in Downloads into folders? {summary}")
    moved = 0
    for kind, files in plan.items():
        (folder / kind).mkdir(exist_ok=True)
        for p in files:
            if ctx.stop.is_set():
                break
            try:
                shutil.move(str(p), str(unique(folder / kind / p.name)))
                moved += 1
            except OSError:
                pass
    return f"Sorted {moved} files in Downloads: {summary}."


class RecycleInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("size", ctypes.c_int64), ("count", ctypes.c_int64)]


def empty_bin(ctx):
    info = RecycleInfo(ctypes.sizeof(RecycleInfo), 0, 0)
    ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info))
    if info.count == 0:
        return "The Recycle Bin is already empty."
    mb = info.size / 2**20
    ctx.check(
        "Files cleanup", f"Permanently delete {info.count} items ({mb:.0f} MB) in the Recycle Bin?"
    )
    ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 1 | 2 | 4)
    return f"Emptied the Recycle Bin and freed {mb:.0f} MB."


def clean_temp(ctx):
    root = Path(os.environ.get("TEMP", ""))
    if not root.is_dir():
        raise Notice("I couldn't find the temporary files folder.")
    cutoff = time.time() - 86400
    files, size = [], 0
    for base, _, names in os.walk(root):
        for name in names:
            p = Path(base) / name
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_mtime < cutoff:
                files.append(p)
                size += st.st_size
        if len(files) > 50000:
            break
    if not files:
        return "There are no old temporary files to clean."
    ctx.check(
        "Files cleanup",
        f"Delete {len(files)} temporary files older than a day ({size / 2**20:.0f} MB)?",
    )
    freed = 0
    for p in files:
        if ctx.stop.is_set():
            break
        try:
            n = p.stat().st_size
            p.unlink()
            freed += n
        except OSError:
            pass  # in use
    return f"Cleaned temporary files and freed {freed / 2**20:.0f} MB."


def disk_space(ctx):
    import psutil

    lines = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype:
            continue
        try:
            u = shutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        lines.append(
            f"{part.mountpoint.rstrip(chr(92))} {u.free / 2**30:.0f} GB free of {u.total / 2**30:.0f} GB"
        )
    return "Disk space: " + "; ".join(lines) + "." if lines else "I couldn't read the drives."


def biggest_files(ctx):
    found = []
    seen = 0
    for name in ("downloads", "desktop", "documents", "videos"):
        for base, dirs, names in os.walk(known(name)):
            dirs[:] = [d for d in dirs if not d.startswith((".", "node_modules", "AppData"))]
            for n in names:
                seen += 1
                try:
                    found.append((os.path.getsize(os.path.join(base, n)), os.path.join(base, n)))
                except OSError:
                    pass
            if seen > 40000:
                break
    top = sorted(found, reverse=True)[:5]
    if not top:
        return "I didn't find any large files."
    return "Your biggest files:\n" + "\n".join(
        f"• {Path(p).name} · {s / 2**20:,.0f} MB" for s, p in top
    )


# Productivity ---------------------------------------------------------------


def timer(ctx, seconds, label="Timer"):
    if not seconds:
        raise Notice("How long? For example: set a timer for 10 minutes.")
    SCHEDULER.add(seconds, f"Time's up! Your {say_duration(seconds)} timer is done.", label)
    return f"Timer set for {say_duration(seconds)}."


def remind(ctx, seconds, message):
    if not seconds:
        raise Notice("When should I remind you? For example: remind me in 20 minutes to call mom.")
    message = message.strip() or "your reminder"
    from app.privacy import protect

    protect(message)
    SCHEDULER.add(seconds, f"Reminder: {message}", "Reminder: " + message)
    due = datetime.datetime.now() + datetime.timedelta(seconds=seconds)
    return f"Okay, I'll remind you to {message} at {due.strftime('%I:%M %p').lstrip('0')}."


def pomodoro(ctx, start=True):
    if not start:
        n = SCHEDULER.cancel("Focus")
        return "Stopped the focus session." if n else "No focus session is running."
    SCHEDULER.cancel("Focus")

    def rest():
        SCHEDULER.add(
            300,
            "Break's over! Say “start focus” for another session.",
            "Focus break",
        )

    SCHEDULER.add(1500, "Great focus! Take a 5 minute break.", "Focus session", then=rest)
    return "Focus session started: 25 minutes of work, then a 5 minute break. You've got this!"


def breaks(ctx, on=True):
    SCHEDULER.cancel("Break reminder")
    if not on:
        return "Break reminders are off."

    def again():
        SCHEDULER.add(
            3000,
            "You've been working for 50 minutes. Stand up, stretch and drink some water!",
            "Break reminder",
            then=again,
        )

    again()
    return "Break reminders are on. I'll nudge you every 50 minutes."


def show_timers(ctx):
    items = SCHEDULER.describe()
    if store := ctx.cfg.get("todos"):
        items.extend(
            f"{r['title']} · {r['due'].replace('T', ' ')}"
            for r in store.rows()
            if r["due"] and not r["done"] and not r["fired"]
        )
    return "Running:\n" + "\n".join("• " + x for x in items) if items else "No timers or reminders."


def cancel_timers(ctx):
    n = SCHEDULER.cancel("")
    return (
        f"Cancelled {n} timer{'s' if n != 1 else ''} and reminders." if n else "Nothing to cancel."
    )


def notes_file(ctx):
    return Path(ctx.folder) / "notes.txt"


def add_note(ctx, text):
    from app.privacy import protect

    text = text.strip()
    if not text:
        raise Notice("What should the note say? For example: note call the plumber.")
    protect(text)
    with notes_file(ctx).open("a", encoding="utf8") as f:
        f.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + "  " + text + "\n")
    return f"Noted: {text}"


def show_notes(ctx):
    path = notes_file(ctx)
    lines = path.read_text(encoding="utf8").splitlines()[-15:] if path.exists() else []
    return (
        "Your notes:\n" + "\n".join("• " + x for x in lines) if lines else "You have no notes yet."
    )


def open_notes(ctx):
    path = notes_file(ctx)
    path.touch(exist_ok=True)
    os.startfile(path)
    return "Opened your notes."


OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def evaluate(expression):
    """Safely evaluate plain arithmetic. Returns None when it isn't maths."""
    e = clean(expression).replace("×", "*").replace("÷", "/").replace("^", "**")
    for words, sym in [
        (r"\bmultiplied by\b|\btimes\b|\binto\b|(?<=\d)\s*x\s*(?=\d)", "*"),
        (r"\bdivided by\b|\bover\b", "/"),
        (r"\bplus\b|\band\b", "+"),
        (r"\bminus\b", "-"),
        (r"\bsquared\b", "**2"),
        (r"\bcubed\b", "**3"),
        (r"\bto the power of\b", "**"),
    ]:
        e = re.sub(words, sym, e)
    e = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s*of\s*", r"\1/100*", e)
    e = re.sub(r"square root of\s*(\d+(?:\.\d+)?)", r"(\1)**0.5", e)
    e = e.replace(",", "")
    if not re.fullmatch(r"[\d\s.+\-*/%()]+", e) or not re.search(r"\d", e):
        return None
    if not re.search(r"[+\-*/%]", e.strip().lstrip("-")):
        return None

    def walk(n):
        if isinstance(n, ast.Expression):
            return walk(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            left, right = walk(n.left), walk(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 100:
                raise ValueError
            return OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](walk(n.operand))
        raise ValueError

    try:
        value = walk(ast.parse(e, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        value = int(value)
    return value


def calculate(ctx, expression):
    value = evaluate(expression)
    if value is None:
        raise Notice("I can only do plain maths, like 15% of 2400 or 12 * 7.")
    shown = f"{value:,.6g}" if isinstance(value, float) else f"{value:,}"
    return f"That's {shown}."


UNITS = {
    "length": {
        "km": 1000,
        "kilometer": 1000,
        "kilometre": 1000,
        "m": 1,
        "meter": 1,
        "metre": 1,
        "cm": 0.01,
        "centimeter": 0.01,
        "mm": 0.001,
        "mile": 1609.344,
        "mi": 1609.344,
        "ft": 0.3048,
        "foot": 0.3048,
        "feet": 0.3048,
        "inch": 0.0254,
        "inches": 0.0254,
        "yard": 0.9144,
    },
    "mass": {
        "kg": 1,
        "kilogram": 1,
        "kilo": 1,
        "g": 0.001,
        "gram": 0.001,
        "lb": 0.45359237,
        "lbs": 0.45359237,
        "pound": 0.45359237,
        "oz": 0.0283495,
        "ounce": 0.0283495,
    },
    "volume": {
        "l": 1,
        "liter": 1,
        "litre": 1,
        "ml": 0.001,
        "milliliter": 0.001,
        "gallon": 3.78541,
        "cup": 0.24,
    },
    "data": {"kb": 2**10, "mb": 2**20, "gb": 2**30, "tb": 2**40},
    "speed": {"kmh": 1, "kph": 1, "mph": 1.609344},
}
TEMPS = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}


def unit_name(u):
    u = u.strip().rstrip(".")
    if u in TEMPS:
        return u
    return u[:-1] if u.endswith("s") and u[:-1] in {k for v in UNITS.values() for k in v} else u


def convert(ctx, amount, source, target):
    a, b = unit_name(source), unit_name(target)
    if a in TEMPS and b in TEMPS:
        c = {"c": amount, "f": (amount - 32) * 5 / 9, "k": amount - 273.15}[TEMPS[a]]
        value = {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[TEMPS[b]]
    else:
        table = next((t for t in UNITS.values() if a in t and b in t), None)
        if not table:
            raise Notice(f"I can't convert {source} to {target}.")
        value = amount * table[a] / table[b]
    return f"{amount:g} {source} is {value:,.4g} {target}."


# System health -------------------------------------------------------------


def system_status(ctx):
    import psutil

    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    disk = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    up = time.time() - psutil.boot_time()
    parts = [
        f"CPU {cpu:.0f}%",
        f"memory {ram.percent:.0f}% used ({ram.available / 2**30:.1f} GB free)",
        f"C drive {disk.free / 2**30:.0f} GB free",
        f"on for {say_duration(up - up % 60)}",
    ]
    if cpu >= 60:
        feel = "Your laptop is working hard right now."
    elif ram.percent >= 85:
        feel = "Memory is almost full. Closing a few apps would speed things up."
    else:
        feel = "Your laptop is running smoothly."
    return feel + " " + ", ".join(parts) + ". " + battery(ctx)


PROTECTED = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "dwm.exe",
    "explorer.exe",
    "fontdrvhost.exe",
    "sihost.exe",
    "ctfmon.exe",
    "memory compression",
    "memcompression",
    "unsecapp.exe",
    "secure system",
    "msmpeng.exe",
    "audiodg.exe",
    "ronnie.exe",
}


def heavy_apps(ctx):
    import psutil

    procs = list(psutil.process_iter(["name"]))
    for p in procs:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(0.8)
    usage = {}
    for p in procs:
        try:
            name = p.info["name"] or ""
            if name.lower() in PROTECTED or p.pid == os.getpid():
                continue
            cpu = p.cpu_percent(None) / psutil.cpu_count()
            mem = p.memory_info().rss
        except psutil.Error:
            continue
        total = usage.setdefault(name, [0.0, 0])
        total[0] += cpu
        total[1] += mem
    top = sorted(usage.items(), key=lambda kv: -(kv[1][0] * 4 + kv[1][1] / 2**28))[:5]
    if not top:
        return "Nothing unusual is running."
    lines = [f"• {Path(n).stem} · CPU {c:.0f}% · {m / 2**20:,.0f} MB" for n, (c, m) in top]
    return (
        "These apps use the most right now:\n"
        + "\n".join(lines)
        + "\nSay “close” and the app name to close one."
    )


ALIASES = {
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "brave": "brave",
    "spotify": "spotify",
    "whatsapp": "whatsapp",
    "teams": "ms-teams",
    "notepad": "notepad",
    "file explorer": "explorer",
}


def close_app(ctx, name):
    import psutil
    import win32gui
    import win32process

    name = name.strip()
    wanted = ALIASES.get(name, name).replace(" ", "")
    pids = {}
    for p in psutil.process_iter(["name"]):
        n = (p.info["name"] or "").lower()
        if n in PROTECTED or p.pid == os.getpid():
            continue
        stem = n.removesuffix(".exe")
        if stem == wanted or (len(wanted) >= 4 and stem.startswith(wanted)):
            pids[p.pid] = n
    if not pids:
        raise Notice(f"{name.title()} doesn't seem to be running.")
    windows = []

    def visit(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h):
            if win32process.GetWindowThreadProcessId(h)[1] in pids:
                windows.append(h)

    win32gui.EnumWindows(visit, None)
    if not windows:
        raise Notice(f"{name.title()} has no open windows to close.")
    ctx.check("Close apps", f"Close {name.title()}? It may ask you to save unsaved work.")
    for h in windows:
        win32gui.PostMessage(h, 0x10, 0, 0)  # WM_CLOSE: the app can still ask to save
    return f"Asked {name.title()} to close."


def internet(ctx):
    start = time.monotonic()
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3).close()
    except OSError:
        return "You're offline. " + wifi_name(ctx)
    ms = (time.monotonic() - start) * 1000
    try:
        socket.getaddrinfo("www.microsoft.com", 443)
    except OSError:
        return "You're connected, but websites aren't resolving (DNS problem)."
    speed = "fast" if ms < 80 else "okay" if ms < 250 else "slow"
    return f"Internet is working and {speed} ({ms:.0f} ms). " + wifi_name(ctx)


def wifi_name(ctx):
    try:
        out = subprocess.run(
            [str(SYSTEM32 / "netsh.exe"), "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=NO_WINDOW,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
    return f"Wi-Fi: {m[1].strip()}." if m else "Not connected to Wi-Fi."


# App launcher ---------------------------------------------------------------

BLOCKED_APPS = {
    "command prompt",
    "windows powershell",
    "windows powershell ise",
    "powershell",
    "terminal",
    "windows terminal",
    "registry editor",
    "run",
    "windows script host",
}
_apps = {"at": 0.0, "items": []}


def installed_apps():
    if time.time() - _apps["at"] < 600 and _apps["items"]:
        return _apps["items"]
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        folder = win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
        items = [(i.Name, i.Path) for i in folder.Items()]
    finally:
        pythoncom.CoUninitialize()
    _apps.update(at=time.time(), items=items)
    return items


APP_ALIASES = {
    "vs code": "visual studio code",
    "vscode": "visual studio code",
    "code": "visual studio code",
    "chrome": "google chrome",
    "edge": "microsoft edge",
    "explorer": "file explorer",
    "files": "file explorer",
    "store": "microsoft store",
    "calc": "calculator",
    "camera app": "camera",
}


def open_app(ctx, name):
    name = clean(name)
    name = re.sub(r"^(?:the |my )|(?: app| application)$", "", name).strip()
    name = APP_ALIASES.get(name, name)
    if not name:
        raise Notice("Which app should I open?")
    apps = installed_apps()
    scored = sorted(
        (
            (similarity(name, n.casefold()) + (0.15 if n.casefold().startswith(name) else 0), n, p)
            for n, p in apps
        ),
        reverse=True,
    )
    if not scored or scored[0][0] < 0.72:
        raise Notice(f"I couldn't find an app called {name}.")
    _, title, app_id = scored[0]
    if title.casefold() in BLOCKED_APPS:
        raise Notice(f"For safety I don't open {title}.")
    ctx.check("Launch app", "Open " + title)
    subprocess.Popen(
        [str(SYSTEM32.parent / "explorer.exe"), "shell:AppsFolder\\" + app_id],
        creationflags=NO_WINDOW,
    )
    return f"Opening {title}."


# Routines -------------------------------------------------------------------

DEFAULT_ROUTINES = """start work: open visual studio code; open brave; set volume to 30; break reminders on
study mode: set volume to 20; start focus; show my notes
good night: cancel all timers; set volume to 10; lock the laptop"""


def routines(cfg):
    out = {}
    for line in str(cfg.get("routines", DEFAULT_ROUTINES)).splitlines():
        if ":" in line:
            name, steps = line.split(":", 1)
            steps = [s.strip() for s in steps.split(";") if s.strip()]
            if clean(name) and steps:
                out[clean(name)] = steps
    return out


def run_routine(ctx, name, steps):
    done = []
    for step in steps:
        if ctx.stop.is_set():
            break
        try:
            plan = understand(step, ctx, routine=False)
            if plan is None or plan.kind != "run":
                done.append(f"Skipped {step} (not a task)")
                continue
            done.append("Done: " + plan.call())
        except PermissionError:
            done.append(f"Skipped {step} (not allowed)")
        except Notice as e:
            done.append(f"Skipped {step} ({e})")
        time.sleep(0.4)
    return f"Routine “{name}”:\n" + "\n".join(done)


# Catalog --------------------------------------------------------------------


def T(key, title, group, phrases, run, hint=""):
    return Task(key, title, group, tuple(p.casefold() for p in phrases), run, hint)


TASKS = [
    T(
        "vol_up",
        "Volume up",
        "Laptop",
        [
            "turn up the volume",
            "increase volume",
            "louder",
            "volume badhao",
            "awaz badhao",
            "आवाज़ बढ़ाओ",
            "sound up",
        ],
        lambda c: volume(c, 10),
    ),
    T(
        "vol_down",
        "Volume down",
        "Laptop",
        [
            "turn down the volume",
            "decrease volume",
            "lower the volume",
            "quieter",
            "volume kam karo",
            "awaz kam karo",
            "आवाज़ कम करो",
            "sound down",
        ],
        lambda c: volume(c, -10),
    ),
    T(
        "mute",
        "Mute",
        "Laptop",
        ["mute the sound", "mute volume", "unmute", "awaz band karo", "आवाज़ बंद करो", "silent"],
        lambda c: volume(c, mute=True),
    ),
    T(
        "bright_up",
        "Brightness up",
        "Laptop",
        ["increase brightness", "make the screen brighter", "brighter", "brightness badhao"],
        lambda c: brightness(c, 20),
    ),
    T(
        "bright_down",
        "Brightness down",
        "Laptop",
        ["decrease brightness", "dim the screen", "darker screen", "brightness kam karo"],
        lambda c: brightness(c, -20),
    ),
    T(
        "play",
        "Play or pause music",
        "Laptop",
        [
            "play music",
            "pause music",
            "pause",
            "play",
            "resume music",
            "gaana chalao",
            "gaana roko",
        ],
        lambda c: media(c, MEDIA_PLAY, "Play/pause"),
    ),
    T(
        "next",
        "Next song",
        "Laptop",
        ["next track", "skip song", "next"],
        lambda c: media(c, MEDIA_NEXT, "Next track"),
    ),
    T(
        "prev",
        "Previous song",
        "Laptop",
        ["previous track", "last song", "go back a song"],
        lambda c: media(c, MEDIA_PREV, "Previous track"),
    ),
    T(
        "dark",
        "Dark mode",
        "Laptop",
        ["turn on dark mode", "switch to dark mode", "enable dark mode", "dark theme"],
        lambda c: theme(c, False),
    ),
    T(
        "light",
        "Light mode",
        "Laptop",
        ["turn on light mode", "switch to light mode", "light theme", "turn off dark mode"],
        lambda c: theme(c, True),
    ),
    T(
        "lock",
        "Lock the laptop",
        "Laptop",
        [
            "lock",
            "lock screen",
            "lock my laptop",
            "lock the computer",
            "lock pc",
            "screen lock karo",
            "laptop lock karo",
        ],
        lock,
    ),
    T(
        "sleep",
        "Sleep",
        "Laptop",
        ["put the laptop to sleep", "sleep mode", "go to sleep laptop", "laptop sula do"],
        lambda c: power(c, "sleep"),
    ),
    T(
        "shutdown",
        "Shut down",
        "Laptop",
        [
            "shut down the laptop",
            "shutdown",
            "turn off the laptop",
            "power off",
            "laptop band karo",
            "लैपटॉप बंद करो",
        ],
        lambda c: power(c, "shutdown"),
    ),
    T(
        "restart",
        "Restart",
        "Laptop",
        ["restart the laptop", "reboot", "restart karo"],
        lambda c: power(c, "restart"),
    ),
    T(
        "cancel_shutdown",
        "Cancel shutdown",
        "Laptop",
        ["stop shutdown", "abort shutdown", "don't shut down", "cancel restart"],
        cancel_shutdown,
    ),
    T(
        "battery",
        "Battery level",
        "Laptop",
        [
            "battery",
            "how much battery",
            "battery status",
            "battery percentage",
            "check battery",
            "battery kitni hai",
            "बैटरी कितनी है",
        ],
        battery,
    ),
    T(
        "screenshot",
        "Take a screenshot",
        "Laptop",
        ["screenshot", "capture the screen", "screenshot lo", "screen capture"],
        screenshot,
    ),
    T(
        "wifi",
        "Wi-Fi settings",
        "Laptop",
        ["open wifi settings", "wifi", "turn on wifi", "turn off wifi", "wifi settings"],
        lambda c: settings_page(c, "network-wifi", "Wi-Fi"),
    ),
    T(
        "bluetooth",
        "Bluetooth settings",
        "Laptop",
        [
            "open bluetooth",
            "bluetooth",
            "turn on bluetooth",
            "turn off bluetooth",
            "connect headphones",
        ],
        lambda c: settings_page(c, "bluetooth", "Bluetooth"),
    ),
    T(
        "focus_settings",
        "Do not disturb",
        "Laptop",
        ["turn on do not disturb", "focus assist", "notification settings", "stop notifications"],
        lambda c: settings_page(c, "notifications", "notification"),
    ),
    T(
        "display",
        "Display settings",
        "Laptop",
        ["open display settings", "screen settings", "night light"],
        lambda c: settings_page(c, "display", "display"),
    ),
    T(
        "sound",
        "Sound settings",
        "Laptop",
        ["open sound settings", "audio settings", "speaker settings"],
        lambda c: settings_page(c, "sound", "sound"),
    ),
    T(
        "update",
        "Windows Update",
        "Laptop",
        ["check for updates", "windows updates", "update windows"],
        lambda c: settings_page(c, "windowsupdate", "Windows Update"),
    ),
    T(
        "time",
        "What time is it",
        "Laptop",
        [
            "time",
            "current time",
            "tell me the time",
            "what's the time",
            "kitne baje hai",
            "time kya hai",
            "समय क्या है",
        ],
        now_time,
    ),
    T(
        "date",
        "Today's date",
        "Laptop",
        ["what's the date", "what day is it", "date today", "aaj kya date hai"],
        today,
    ),
    T(
        "downloads",
        "Open Downloads",
        "Files",
        ["open downloads", "downloads folder", "show my downloads", "downloads kholo"],
        lambda c: open_folder(c, "downloads"),
    ),
    T(
        "documents",
        "Open Documents",
        "Files",
        ["open documents", "documents folder", "my documents"],
        lambda c: open_folder(c, "documents"),
    ),
    T(
        "desktop",
        "Open Desktop folder",
        "Files",
        ["open desktop", "desktop folder"],
        lambda c: open_folder(c, "desktop"),
    ),
    T(
        "pictures",
        "Open Pictures",
        "Files",
        ["open pictures", "my photos", "open photos folder"],
        lambda c: open_folder(c, "pictures"),
    ),
    T(
        "videos",
        "Open Videos",
        "Files",
        ["open videos", "videos folder"],
        lambda c: open_folder(c, "videos"),
    ),
    T(
        "music_folder",
        "Open Music folder",
        "Files",
        ["open music folder", "my music"],
        lambda c: open_folder(c, "music"),
    ),
    T(
        "latest",
        "Open latest download",
        "Files",
        [
            "open the last download",
            "open my latest download",
            "open recent download",
            "latest file",
        ],
        latest_download,
    ),
    T(
        "sort",
        "Sort Downloads",
        "Files",
        ["organize downloads", "clean up downloads", "tidy downloads", "organise my downloads"],
        sort_downloads,
    ),
    T(
        "bin",
        "Empty Recycle Bin",
        "Files",
        ["empty the recycle bin", "empty trash", "clear recycle bin", "recycle bin khali karo"],
        empty_bin,
    ),
    T(
        "temp",
        "Clean temp files",
        "Files",
        [
            "delete temp files",
            "clean temporary files",
            "clear cache files",
            "free up space",
            "clean junk",
        ],
        clean_temp,
    ),
    T(
        "disk",
        "Disk space",
        "Files",
        [
            "how much storage",
            "storage left",
            "free space",
            "check disk space",
            "how much space is left",
        ],
        disk_space,
    ),
    T(
        "big",
        "Biggest files",
        "Files",
        ["find big files", "largest files", "what is taking space"],
        biggest_files,
    ),
    T(
        "focus",
        "Start focus session",
        "Productivity",
        [
            "start pomodoro",
            "start focus",
            "focus mode",
            "pomodoro",
            "start studying",
            "focus session",
        ],
        lambda c: pomodoro(c, True),
    ),
    T(
        "focus_stop",
        "Stop focus session",
        "Productivity",
        ["stop pomodoro", "stop focus", "end focus session", "end pomodoro"],
        lambda c: pomodoro(c, False),
    ),
    T(
        "breaks_on",
        "Break reminders on",
        "Productivity",
        ["remind me to take breaks", "turn on break reminders", "enable break reminders"],
        lambda c: breaks(c, True),
    ),
    T(
        "breaks_off",
        "Break reminders off",
        "Productivity",
        ["turn off break reminders", "stop break reminders", "disable break reminders"],
        lambda c: breaks(c, False),
    ),
    T(
        "timers",
        "Show timers",
        "Productivity",
        [
            "show my timers",
            "my reminders",
            "list reminders",
            "what timers are running",
            "how much time is left",
        ],
        show_timers,
    ),
    T(
        "cancel_timers",
        "Cancel all timers",
        "Productivity",
        ["cancel timers", "cancel reminders", "stop the timer", "cancel timer", "delete reminders"],
        cancel_timers,
    ),
    T(
        "notes",
        "Show my notes",
        "Productivity",
        ["read my notes", "my notes", "list notes", "what did i note"],
        show_notes,
    ),
    T(
        "open_notes",
        "Open notes file",
        "Productivity",
        ["open notes", "edit my notes", "open my notes file"],
        open_notes,
    ),
    T(
        "status",
        "System status",
        "System",
        [
            "how is my laptop",
            "system health",
            "check my laptop",
            "laptop status",
            "pc status",
            "cpu usage",
            "ram usage",
            "memory usage",
        ],
        system_status,
    ),
    T(
        "heavy",
        "What's slowing my laptop",
        "System",
        [
            "why is my laptop slow",
            "what is slowing my pc",
            "laptop is slow",
            "laptop slow hai",
            "top apps",
            "which apps use most memory",
        ],
        heavy_apps,
    ),
    T(
        "internet",
        "Check internet",
        "System",
        [
            "is the internet working",
            "am i online",
            "check wifi connection",
            "internet check",
            "internet chal raha hai",
            "net check karo",
        ],
        internet,
    ),
]

HELP_PHRASES = (
    "what can you do",
    "what all can you do",
    "what can you do for me",
    "show all tasks",
    "list tasks",
    "show tasks",
    "tasks",
    "help",
    "commands",
    "show commands",
    "what are your tasks",
    "tum kya kar sakte ho",
    "kya kar sakte ho",
    "aap kya kar sakte ho",
    "तुम क्या कर सकते हो",
    "आप क्या कर सकते हो",
)

EXAMPLES = {
    "Laptop": "set volume to 40 · set brightness to 70",
    "Apps": "open spotify · open vs code · close chrome",
    "Productivity": "set a timer for 10 minutes · remind me in 20 minutes to call mom · note call the plumber",
    "Maths": "15% of 2400 · 12 * 7 · convert 5 km to miles · 30 c to f",
}

SPOKEN_HELP = (
    "I can control volume, brightness, music and dark mode, open apps, folders and settings, "
    "lock or shut down the laptop, take screenshots, set timers, reminders and focus sessions, "
    "take notes, do maths, check battery, internet and system health, clean up files, "
    "and run your routines. What do you want me to do?"
)


def all_tasks(cfg):
    tasks = list(TASKS)
    for name, steps in routines(cfg).items():
        tasks.append(
            T(
                "routine:" + name,
                "Routine: " + name,
                "Routines",
                [name, "run " + name, "start " + name, name + " routine"],
                lambda c, n=name, s=steps: run_routine(c, n, s),
                " → ".join(steps),
            )
        )
    return tasks


def catalog(cfg):
    groups = {}
    for task in all_tasks(cfg):
        groups.setdefault(task.group, []).append(task)
    lines = ["Here's everything I can do. Press the voice shortcut and say it, or type it:"]
    for group in ("Laptop", "Files", "Productivity", "System", "Routines"):
        if group not in groups:
            continue
        lines.append(f"\n{group}")
        lines.append(" · ".join(t.title for t in groups[group]))
        if group == "Laptop":
            lines.append("Also: " + EXAMPLES["Laptop"])
    lines.append(
        "\nSearch Brave, Google Maps, Google Images, GitHub or Wikipedia · search maps for Jaipur"
    )
    lines.append("\nTo-dos · create a task call Mom tomorrow at 6 pm with note ask about the trip")
    lines.append("\nApps\n" + EXAMPLES["Apps"])
    lines.append("\nTimers & notes\n" + EXAMPLES["Productivity"])
    lines.append("\nMaths\n" + EXAMPLES["Maths"])
    return "\n".join(lines)


# Understanding requests ---------------------------------------------------------


@dataclass
class Plan:
    kind: str  # run | help | choices
    call: object = None
    options: tuple = ()
    score: float = 0.0
    explicit: bool = False  # the request named its values or app: safe to run when typed


AI_NAMES = [  # what Whisper tends to write for each service
    (r"o[ -]?l?l?ama|olama|ollama|alama|llama|local(?: ai| model)?|free(?: ai)?", "Ollama"),
    (
        r"chat[ -]?g[ -]?p[ -]?t|chat[ -]?g[ -]?b[ -]?t|chat[ -]?gpd|chatgpt|codex|चैट[ -]?जीपीटी",
        "ChatGPT",
    ),
    (r"open[ -]?ai|openai(?: api)?", "OpenAI"),
    (r"offline(?: mode)?|no ai", "Offline"),
]
_AI = "|".join(f"(?:{p})" for p, _ in AI_NAMES)


def ai_name_in(text):
    """True when the words name an AI service ("switch to that ollama thing")."""
    t = clean(text)
    return any(re.search(rf"\b(?:{p})\b", t) for p, _ in AI_NAMES[:2])


def ai_name(said):
    for pattern, name in AI_NAMES:
        if re.fullmatch(pattern, said):
            return name
    return None


_MAIL = r"(?:gmail|g mail|e-?mails?|mails?|inbox|जीमेल|ईमेल|मेल)"


def web_gmail(ctx, read=False, unread_only=False):
    """Gmail in the user's signed-in Brave (used when no Google API client is set up)."""
    from app.automation.windows import session
    from app.integrations import gmail_web

    if read:
        return session(gmail_web.read_inbox, ctx.gate, ctx.stop, 5, unread_only)
    return session(gmail_web.open_gmail, ctx.gate, ctx.stop)


# Said after "play": these mean the media key, not a YouTube search.
MEDIA_WORDS = {
    "",
    "music",
    "the music",
    "song",
    "the song",
    "a song",
    "video",
    "the video",
    "it",
    "again",
    "next",
    "previous",
    "pause",
    "gaana",
    "some music",
}
_YT = r"(?:youtube|you tube|यूट्यूब)"


def web_action(ctx, kind, value, label=""):
    from app import web

    if kind == "play":
        if web.GENERIC.search(value):
            return youtube_choices(ctx, value)
        return web.play(ctx.gate, ctx.stop, value)
    if kind == "pick":
        if not 0 <= value < len(web.LAST):
            raise Notice("That list has expired. Ask me to play something again.")
        return web.play_id(ctx.gate, ctx.stop, *web.LAST[value])
    if kind == "youtube":
        web.open_url(ctx.gate, ctx.stop, web.youtube_url(value), f"YouTube search “{value}”")
        return f"Searching YouTube for {value}."
    if kind == "google":
        web.open_url(ctx.gate, ctx.stop, web.google_url(value), f"Google search “{value}”")
        return f"Searching Google for {value}."
    web.open_url(ctx.gate, ctx.stop, value, label)
    return f"Opening {label}."


def youtube_choices(ctx, query):
    """ "play arijit singh songs": show YouTube's results in Brave, then ask which one."""
    from app import web

    web.open_url(ctx.gate, ctx.stop, web.youtube_url(query), f"YouTube search “{query}”")
    results = web.search_videos(query, 5, ctx.stop)
    if not results:
        return f"Here are YouTube results for {query}. Pick one or tell me its name."
    web.LAST[:] = results
    options = tuple(
        Task(
            f"yt{i}",
            title if len(title) <= 80 else title[:77] + "…",
            "YouTube",
            (title.casefold(),),
            lambda c, i=i: web_action(c, "pick", i),
            command=f"play youtube choice {i + 1}",
        )
        for i, (_, title) in enumerate(results)
    )
    reply = Choices(
        "Which one should I play? Say a number, or tell me a song name.\n"
        + "\n".join(f"{i}. {t.title}" for i, t in enumerate(options, 1))
    )
    reply.options = options
    reply.other = "play {} on youtube"  # an answer that isn't on the list
    return reply


def web_request(t, ctx):
    """ "play X on YouTube", "search Google for X", "open YouTube", "open github com"…"""
    from app import web

    from urllib.parse import quote_plus

    sites = {
        "google maps": "https://www.google.com/maps/search/?api=1&query=",
        "maps": "https://www.google.com/maps/search/?api=1&query=",
        "wikipedia": "https://en.wikipedia.org/w/index.php?search=",
        "github": "https://github.com/search?q=",
        "brave": "https://search.brave.com/search?q=",
        "google images": "https://www.google.com/search?tbm=isch&q=",
    }
    aliases = {
        "यूट्यूब": "youtube",
        "यूटौप": "youtube",
        "यूटिऊप": "youtube",
        "यूट्यूप": "youtube",
        "यूटुब": "youtube",
        "यूटूब": "youtube",
        "यू ट्यूब": "youtube",
        "गूगल": "google",
        "गुगल": "google",
        "ब्रेव": "brave",
        "गूगल मैप्स": "google maps",
        "विकिपीडिया": "wikipedia",
        "गिटहब": "github",
    }
    names = "|".join(
        sorted([*sites, *aliases, "youtube", "you tube", "google"], key=len, reverse=True)
    )
    m = re.fullmatch(
        rf"(?:search|find|look up)(?: on)? ({names})(?: for)? (.+)|(?:search|find|look up)(?: for)? (.+?) (?:on|in) ({names})",
        t,
    )
    action = "search"
    if m:
        site, query = m[1] or m[4], m[2] or m[3]
    else:
        m = re.fullmatch(
            rf"(?:({names}) (?:पर|पे|pe|par) (.+?)|(.+?) ({names}) (?:पर|पे|pe|par)) (सर्च करो|सर्च कर दो|खोजो|ढूंढो|ढूँढो|search karo|dhundo|khojo|चलाओ|चला दो|बजाओ)",
            t,
        )
        if m:
            site, query = m[1] or m[4], m[2] or m[3]
            if m[5] in ("चलाओ", "चला दो", "बजाओ"):
                action = "play"
    if m:
        site = aliases.get(site, site).replace("you tube", "youtube")
        if site in sites and action == "search":
            return lambda: web_action(
                ctx, "site", sites[site] + quote_plus(query), f"{site} search for {query}"
            )
        if site == "youtube" or (site == "google" and action == "search"):
            return lambda: web_action(ctx, site if action == "search" else action, query)
    m = re.fullmatch(r"play youtube choice (\d)", t)
    if m:
        return lambda: web_action(ctx, "pick", int(m[1]) - 1)

    m = re.fullmatch(
        rf"play (?:the )?(?:song |video )?(.+?) (?:on|in|from) {_YT}"
        rf"|{_YT} (?:pe|par|par se) (.+?) (?:chalao|lagao|play karo|bajao)"
        rf"|(.+?) {_YT} (?:pe|par) (?:chalao|lagao|play karo|bajao)"
        # Not "chalao"/"lagao" alone: "notepad chalao" means open the Notepad app.
        rf"|(?:play|bajao) (?:the )?(?:song |video )?(.+)"
        rf"|(.+?) (?:bajao|play karo)",
        t,
    )
    if m:
        query = next(g for g in m.groups() if g is not None).strip()
        if query not in MEDIA_WORDS and not re.fullmatch(
            r"(?:the )?(?:music|song|gaana|video)", query
        ):
            return lambda: web_action(ctx, "play", query)
    m = re.fullmatch(
        rf"(?:search|find|look up)(?: on)? {_YT}(?: for)? (.+)"
        rf"|(?:search|find|look up)(?: for)? (.+?) (?:on|in) {_YT}"
        rf"|{_YT} (?:pe|par) (.+?) (?:search karo|dhundo|khojo)"
        rf"|(.+?) {_YT} (?:pe|par) (?:search karo|dhundo|khojo)",
        t,
    )
    if m:
        return lambda: web_action(ctx, "youtube", next(g for g in m.groups() if g))
    m = re.fullmatch(
        r"(?:search|google|look up|find)(?: on)? google(?: for)? (.+)"
        r"|(?:search|look up)(?: for)? (.+?) (?:on|in) google"
        r"|google (?:pe|par) (.+?) (?:search karo|dhundo|khojo)"
        r"|(.+?) google (?:pe|par)? ?(?:search karo|karo|dhundo|khojo)"
        r"|google (?!chrome\b|drive\b|docs\b|maps\b|sheets\b|calendar\b|translate\b|news\b)(.+)"
        r"|(?:search|look up)(?: for)? (.+)",
        t,
    )
    if m:
        query = next(g for g in m.groups() if g)
        # Ronnie's own search commands: WhatsApp contacts and email search.
        if not re.match(r"(?:whatsapp|e-?mails?|mails?|my e-?mails?|for e-?mails?)\b", query):
            return lambda: web_action(ctx, "google", query)
    m = re.fullmatch(
        r"(?:open|go to|visit|launch|show|kholo)(?: the)? (.+?)(?: website| site| kholo| in brave| on brave)?"
        r"|(.+?) (?:website |site )?kholo",
        t,
    )
    if m:
        name = next(g for g in m.groups() if g)
        url = web.site_url(name)
        if url:
            label = name.title() if name in web.SITES else url.split("/")[2]
            return lambda: web_action(ctx, "open", url, label)
    return None


def mail_request(t, ctx):
    if ctx.cfg.get("client"):  # Google API is set up: the agent's mail commands handle it
        return None
    if re.fullmatch(
        rf"(?:open|show|go to|launch)(?: my| the)? {_MAIL}(?: in brave| on brave)?"
        rf"|{_MAIL} (?:kholo|open karo|dikhao)",
        t,
    ):
        return lambda: web_gmail(ctx)
    m = re.fullmatch(
        rf"(?:read|check|show|list|tell me|what are|what's in)(?: me)?(?: my| the)?(?: (new|unread|latest|recent))? {_MAIL}"
        rf"|(?:any|do i have any|do i have) (new|unread)? ?{_MAIL}"
        rf"|(?:check|read) (?:for )?(new) {_MAIL}"
        rf"|(?:naye |new )?{_MAIL} (?:padho|check karo|sunao)",
        t,
    )
    if m:
        unread_only = any(g in ("new", "unread") for g in m.groups() if g)
        return lambda: web_gmail(ctx, read=True, unread_only=unread_only)
    return None


def start_live(ctx):
    if not ctx.cfg.get("remote"):
        raise Notice("Tap ◉ Live in Ronnie's panel to start live mode.")
    ctx.remote("live")
    return "Starting live mode…"


def switch_ai(ctx, name):
    from app.providers.codex import SERVICE

    ctx.remote("provider", SERVICE if name == "ChatGPT" else name)
    return {
        "Ollama": "Switched to Ollama. Chat now stays on this laptop.",
        "ChatGPT": "Switched to ChatGPT.",
        "OpenAI": "Switched to the OpenAI API. Requests are billed to your key.",
        "Offline": "Switched to offline mode. Only local commands work now.",
    }[name]


def current_ai(ctx):
    from app.providers.codex import SERVICE

    provider = ctx.cfg.get("provider", "Offline")
    name = "ChatGPT" if provider == SERVICE else provider
    if provider == "Ollama" and ctx.cfg.get("model"):
        name += f" ({ctx.cfg['model']})"
    return f"I'm using {name}."


def patterns(t, ctx, routine=True):
    """Requests with values: "set volume to 30", "timer 10 minutes", "note ..."."""
    m = re.fullmatch(
        rf"(?:please )?(?:switch|change|swap|go|move|turn)(?: back| over)?(?: the ai| ai| model)? (?:to|into) (?:the )?({_AI})(?: mode| model| please)?"
        rf"|(?:please )?use (?:the )?({_AI})(?: instead| now| mode| model| please)*"
        rf"|({_AI}) (?:use karo|pe switch karo|par switch karo|lagao|chalao)",
        t,
    )
    if m:
        name = ai_name(next(g for g in m.groups() if g))
        return lambda: switch_ai(ctx, name)
    if re.fullmatch(
        r"(?:start |turn on |open |begin |switch to )?live(?: mode| assist| assistant| help)?"
        r"|go live|(?:watch|see|share) my screen(?: and help(?: me)?)?|screen share"
        r"|live (?:mode )?(?:chalu karo|shuru karo|on karo)",
        t,
    ):
        return lambda: start_live(ctx)
    call = mail_request(t, ctx) or web_request(t, ctx)
    if call:
        return call
    if re.fullmatch(
        r"(?:which|what) (?:ai|model|service|brain)(?: are you| am i)? (?:using|on|running)|(?:which|what) ai is (?:this|on|active)",
        t,
    ):
        return lambda: current_ai(ctx)
    m = re.fullmatch(
        r"(?:set |change |make )?(?:the )?volume (?:to |at )?(\d{1,3})(?: ?%| percent)?", t
    )
    if m:
        return lambda: volume(ctx, level=int(m[1]))
    m = re.fullmatch(
        r"(?:set |change |make )?(?:the )?(?:screen )?brightness (?:to |at )?(\d{1,3})(?: ?%| percent)?",
        t,
    )
    if m:
        return lambda: brightness(ctx, level=int(m[1]))
    if re.search(r"\btimer\b", t) and duration(t):
        return lambda: timer(ctx, duration(t))
    m = re.fullmatch(r"remind me (?:in|after) (.+?) (?:to|that|about) (.+)", t) or re.fullmatch(
        r"remind me (?:to |about |that )?(.+?) (?:in|after) (.+)", t
    )
    if m:
        first_is_time = duration(m[1]) is not None and t.startswith(
            ("remind me in", "remind me after")
        )
        when, what = (m[1], m[2]) if first_is_time else (m[2], m[1])
        if duration(when):
            return lambda: remind(ctx, duration(when), what)
    m = re.fullmatch(r"remind me at (.+?) (?:to|that|about) (.+)", t) or re.fullmatch(
        r"remind me (?:to |about )?(.+?) at (.+)", t
    )
    if m:
        when, what = (m[1], m[2]) if t.startswith("remind me at") else (m[2], m[1])
        if clock(when):
            return lambda: remind(ctx, clock(when), what)
    m = re.fullmatch(
        r"(?:take a |add a |add |make a |write a |write )?note(?: down)?(?: that)?[: ]+(.+)", t
    )
    if m and not re.fullmatch(r"(?:my |the )?notes?(?: file)?", m[1]):
        return lambda: add_note(ctx, m[1])
    m = re.fullmatch(r"(?:convert )?(-?\d+(?:\.\d+)?) ?([a-z°]+) (?:to|in|into) ([a-z°]+)", t)
    if m:
        return lambda: convert(ctx, float(m[1]), m[2], m[3])
    m = re.fullmatch(r"(?:calculate |calc |compute |what is |what's |whats |how much is )?(.+)", t)
    if m and evaluate(m[1]) is not None:
        return lambda: calculate(ctx, m[1])
    if routine:
        m = re.fullmatch(r"(?:run|start) (?:the )?(?:routine )?(.+?)(?: routine)?", t)
        if m and clean(m[1]) in routines(ctx.cfg):
            name = clean(m[1])
            return lambda: run_routine(ctx, name, routines(ctx.cfg)[name])
    return None


def generic(t, ctx):
    """Open or close any app by name: checked after fixed tasks."""
    if re.search(r"\b(?:and|then|aur|phir|after that)\b", t) or len(t.split()) > 6:
        return None  # "open notepad and write a poem" is a multi-step job, not an app name
    m = re.fullmatch(r"(?:open|launch|start|kholo|chalao) (.+)", t) or re.fullmatch(
        r"(.+) (?:kholo|open karo|chalao)", t
    )
    if m:
        return lambda: open_app(ctx, m[1])
    m = re.fullmatch(r"(?:close|quit|exit|band karo) (.+)", t) or re.fullmatch(
        r"(.+) (?:band karo|close karo)", t
    )
    if m:
        return lambda: close_app(ctx, m[1])
    return None


def understand(text, ctx, routine=True, strong=STRONG):
    from app.todos import command

    todo = command(FILLER.sub("", text.strip()).strip(), ctx)
    if todo:
        return Plan("run", todo, score=1.0, explicit=True)
    t = clean(text)
    if not t:
        return None
    t = re.sub(r"^(?:कृपया |प्लीज |मुझे )(?=यूट|गूगल|ब्रेव|विकिपीडिया|गिटहब)", "", t)
    t = {
        "आवाज़ बढ़ाओ": "volume up",
        "आवाज बढ़ाओ": "volume up",
        "आवाज़ कम करो": "volume down",
        "आवाज कम करो": "volume down",
        "स्क्रीनशॉट लो": "screenshot",
    }.get(t, t)
    if max(similarity(t, p) for p in HELP_PHRASES) >= 0.86:
        return Plan("help", score=1.0)
    call = patterns(t, ctx, routine)
    if call:
        return Plan("run", call, score=1.0, explicit=True)
    tasks = [x for x in all_tasks(ctx.cfg) if routine or x.group != "Routines"]
    scored = rank(t, tasks)
    if scored:
        best, task = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0
        if best >= strong and (best - second >= 0.1 or best >= 0.95):
            return Plan("run", lambda: task.run(ctx), score=best)
    call = generic(t, ctx)
    if call:
        return Plan("run", call, score=0.8, explicit=True)
    near = tuple(task for score, task in scored[:3] if score >= NEAR)
    if len(near) == 1 and scored[0][0] < 0.75:
        return None  # one weak guess: probably a question for the AI, not a task
    if near:
        return Plan("choices", options=near, score=scored[0][0])
    return None


def choice_text(options, voice=True):
    lines = [f"{i}. {t.title}" for i, t in enumerate(options, 1)]
    ask = "Say" if voice else "Type"
    numbers = ", ".join(str(i) for i in range(1, len(options))) + f" or {len(options)}"
    return "Did you mean:\n" + "\n".join(lines) + f"\n{ask} {numbers if len(options) > 1 else '1'}."


def spoken_choices(options):
    names = [t.title for t in options]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]
    count = ["", "one", "one or two", "one, two or three"][len(options)]
    return f"Did you mean {joined}? Say {count}."


def typed(text, cfg, gate, stop):
    """Chat entry: run near-exact task requests; offline mode also offers choices."""
    ctx = Ctx(cfg, gate, stop, Path(cfg.get("folder", ".")))
    plan = understand(text, ctx, strong=TYPED)
    if plan is None:
        return None
    if plan.kind == "help":
        return (
            catalog(cfg)
            + "\n\nType “advanced commands” for screen, Gmail, WhatsApp and memory commands."
        )
    offline = cfg.get("provider") == "Offline"
    if plan.kind == "run" and (plan.explicit or plan.score >= TYPED or offline):
        return plan.call()
    if plan.kind == "choices" and cfg.get("provider") == "Offline":
        reply = Choices(choice_text(plan.options, voice=False))
        reply.options = plan.options
        return reply
    return None


def converse(ctx, listen, speak, post, fallback):
    """Voice command: listen, run a matching task, or offer numbered choices."""
    options, other = (), None
    for _ in range(4):
        words = listen()
        if ctx.stop.is_set():
            return
        if not words.strip():
            post("hint", "I didn't catch that. Press the shortcut and try again.")
            return
        from app.privacy import protect

        protect(words)
        post("heard", words)
        reply = None
        if options:
            if is_cancel(words):
                post("reply", (words, "Okay, cancelled."))
                speak("Okay.")
                return
            chosen = pick(words, options)
            if chosen:
                reply = chosen.run(ctx)
            elif other and patterns(clean(words), ctx) is None:
                words = other.format(clean(words))  # "tum hi ho" → play tum hi ho on youtube
            options, other = (), None
        if reply is None:
            from app.memory import intent

            plan = None if intent(words) else understand(words, ctx)
            if plan is None:
                reply = fallback(words)
            elif plan.kind == "help":
                post("catalog", catalog(ctx.cfg))
                speak(SPOKEN_HELP)
                continue
            elif plan.kind == "choices":
                options = plan.options
                post("choices", choice_text(options))
                speak(spoken_choices(options))
                continue
            else:
                reply = plan.call()
        finish(words, reply, post, speak)
        if isinstance(reply, Choices) and reply.options:
            options, other = reply.options, reply.other  # keep listening for the pick
            continue
        return
    post("hint", "Let's try again. Press the shortcut whenever you're ready.")


def finish(words, reply, post, speak):
    post("reply", (words, reply))
    text = str(reply or "")
    if text and not type(reply).__name__ == "Private":
        first = text.split("\n")[0]
        speak(first if len(first) < 260 else first[:257] + "…")
