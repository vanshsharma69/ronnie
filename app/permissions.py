"""What Ronnie may do, and for how long.

Every category has one of five modes, set in Settings → Permissions or straight from a
permission prompt:

- Ask every time
- This session   - allowed until Ronnie quits, then back to asking
- For 24 hours   - allowed for a day from when you chose it, then back to asking
- Always         - allowed until you change it
- Deny

Hard safety rules are separate and never granted away: payment/password/OTP content,
password boxes, Alt+F4, and destructive PowerShell commands always need a fresh "yes".
"""

import json
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

ASK, SESSION, DAY, ALWAYS, DENY = MODES = [
    "Ask every time",
    "This session",
    "For 24 hours",
    "Always",
    "Deny",
]
GRANTED = {SESSION, DAY, ALWAYS}
DAY_SECONDS = 24 * 3600
# Older settings files used these names.
LEGACY = {"Always ask": ASK, "Allow low risk": ALWAYS}

INFO = {
    "Agent control": "Use the mouse and keyboard to finish a task you asked for",
    "Close apps": "Close apps you name",
    "External AI": "Send your messages to ChatGPT / OpenAI",
    "External screen": "Send a screenshot of your screen to ChatGPT",
    "Files cleanup": "Tidy or delete files in folders you name",
    "Gmail read": "Read your Gmail inbox",
    "Keyboard": "Type and press keys",
    "Laptop control": "Volume, brightness, media keys, dark mode",
    "Launch app": "Open apps and websites",
    "Memory": "Save and recall notes in your cloud memory",
    "Microphone": "Listen to you",
    "Mouse click": "Click",
    "Mouse move": "Move the pointer",
    "Power": "Lock, sleep or shut down",
    "Run command": "Run PowerShell commands (destructive ones always ask)",
    "Screen": "Read the window in front (stays on this laptop)",
    "WhatsApp read": "Read WhatsApp text you paste",
    "WhatsApp send": "Prepare WhatsApp drafts",
}
CATEGORIES = sorted(INFO)
# "Allow Ronnie to …?" in the permission prompt.
ASKING = {
    "Agent control": "use your mouse and keyboard",
    "Close apps": "close an app",
    "External AI": "send this to ChatGPT",
    "External screen": "share your screen with ChatGPT",
    "Files cleanup": "tidy up files",
    "Gmail read": "read your Gmail",
    "Keyboard": "type and press keys",
    "Laptop control": "change a laptop setting",
    "Launch app": "open an app or website",
    "Memory": "use your cloud memory",
    "Microphone": "listen to you",
    "Mouse click": "click",
    "Mouse move": "move the pointer",
    "Power": "lock, sleep or shut down the laptop",
    "Run command": "run a PowerShell command",
    "Screen": "read the window in front",
    "WhatsApp read": "read the WhatsApp text you pasted",
    "WhatsApp send": "prepare a WhatsApp draft",
}
CAREFUL = {"Run command", "Power", "Files cleanup", "WhatsApp send", "External screen"}

# PowerShell that deletes, formats, downloads-and-runs or changes system security always asks.
RISKY_COMMAND = re.compile(
    r"(?i)(?:\b(?:remove-item|rm|rmdir|rd|del|erase|format(?:-volume)?|clear-disk|"
    r"initialize-disk|remove-partition|stop-computer|restart-computer|"
    r"remove-itemproperty|set-executionpolicy|invoke-expression|iex|invoke-webrequest|iwr|"
    r"invoke-restmethod|irm|curl|wget|start-bitstransfer|takeown|icacls|bcdedit|diskpart|"
    r"cipher|vssadmin|wbadmin|net\s+user|reg\s+(?:add|delete)|set-mppreference|"
    r"disable-|uninstall-|remove-appx|clear-recyclebin|clear-content)\b"
    r"|-verb\s+runas|\bmove-item\b.*-force)"
)


def risky_command(command):
    return bool(RISKY_COMMAND.search(command or ""))


def normal(mode):
    mode = LEGACY.get(mode, mode)
    return mode if mode in MODES else ASK


@dataclass(frozen=True)
class Request:
    category: str
    detail: str
    target: object = None
    grantable: bool = True  # False: only "Allow once" / "Don't allow" are offered


class Gate(QObject):
    """`prompt(request, done, result)`: the UI appends True/False, and optionally a mode
    from MODES to remember the answer (then calls grant on the UI thread)."""

    prompt = Signal(object, object, object)

    def __init__(self, settings, path):
        super().__init__()
        self.settings = settings
        self.path = Path(path)
        self.session = set()  # categories granted "This session" during this run
        self.paused = False
        self.lock = threading.Lock()
        self.migrate()

    # modes ----------------------------------------------------------------------
    def migrate(self):
        """Old names to new ones. A "This session" grant from an earlier run has ended."""
        for c in CATEGORIES:
            key = "permission/" + c
            if not self.settings.contains(key):
                continue
            old = self.settings.value(key)
            new = normal(old)
            if new == SESSION:
                new = ASK
            if new != old:
                self.settings.setValue(key, new)

    def mode(self, category):
        """The mode in force right now; expired grants fall back to asking."""
        mode = normal(self.settings.value("permission/" + category, ASK))
        if mode == SESSION and category not in self.session:
            return ASK
        if mode == DAY and time.time() >= self.until(category):
            self.settings.setValue("permission/" + category, ASK)
            return ASK
        return mode

    def until(self, category):
        try:
            return float(self.settings.value("permission_until/" + category, 0) or 0)
        except (TypeError, ValueError):
            return 0.0

    def grant(self, category, mode):
        """Remember `mode` for `category` (from Settings or a prompt)."""
        mode = normal(mode)
        with self.lock:
            self.settings.setValue("permission/" + category, mode)
            if mode == DAY:
                self.settings.setValue("permission_until/" + category, time.time() + DAY_SECONDS)
            else:
                self.settings.remove("permission_until/" + category)
            if mode == SESSION:
                self.session.add(category)
            else:
                self.session.discard(category)
        self.log(category, "set to " + mode)

    def revoke_temporary(self):
        """Session and 24-hour grants go back to asking. "Always" and "Deny" stay."""
        for c in CATEGORIES:
            if normal(self.settings.value("permission/" + c, ASK)) in (SESSION, DAY):
                self.grant(c, ASK)
        self.session.clear()

    def describe(self, category):
        """Short status for the UI, e.g. "18 h left"."""
        mode = self.mode(category)
        if mode == DAY:
            left = max(0, self.until(category) - time.time())
            return f"{int(left // 3600)} h {int(left % 3600 // 60)} min left"
        if mode == SESSION:
            return "until Ronnie quits"
        return ""

    def allows(self, category):
        """True when `category` would be allowed without a prompt."""
        return not self.paused and self.mode(category) in GRANTED

    # checks ---------------------------------------------------------------------
    def log(self, event, outcome):
        try:
            with self.path.open("a", encoding="utf8") as f:
                f.write(
                    json.dumps(dict(time=int(time.time()), action=event, result=outcome)) + "\n"
                )
        except OSError:
            pass

    def check(
        self,
        category,
        detail,
        stop,
        *,
        chat_submit=False,
        target=None,
        session_voice=False,
        pressed=False,
        always_ask=False,
    ):
        if category not in CATEGORIES or stop.is_set() or self.paused:
            raise PermissionError
        mode = self.mode(category)
        ok = False
        if mode != DENY:
            if not always_ask and mode in GRANTED:
                ok = True
            elif not always_ask and category == "External AI" and chat_submit:
                # Explicit "Send" covers only the visible conversation.
                ok = True
            elif not always_ask and category == "Microphone" and pressed:
                # Pressing the voice shortcut is itself the request to listen once.
                ok = True
            else:
                done = threading.Event()
                result = []
                self.prompt.emit(
                    Request(category, detail, target, grantable=not always_ask), done, result
                )
                for _ in range(1200):
                    if stop.is_set() or self.paused or done.wait(0.05):
                        break
                ok = bool(result and result[0])
                done.set()
        ok = ok and not stop.is_set() and not self.paused and self.mode(category) != DENY
        self.log(category, "approved" if ok else "denied")
        if not ok:
            raise PermissionError
