"""Gmail through your own signed-in Brave: no Google Cloud project and no API key.

New mail: Gmail puts the unread count in its tab title ("Inbox (3) - you@gmail.com - Gmail").
Ronnie reads Brave's tab titles, which works for background tabs too, and alerts when the
count rises. Reading: the Gmail tab is brought forward and the visible inbox rows are read
from the page's accessibility tree, the same text a screen reader hears. Nothing leaves
this laptop unless you then ask an online AI to summarize it.
"""

import os
import re
import subprocess
import threading
from pathlib import Path

from app.providers.ai import Notice

URL = "https://mail.google.com/mail/u/0/#inbox"
_INBOX = {"inbox", "इनबॉक्स", "primary"}
_COUNT = re.compile(r"^(.*?)\s*\((\d[\d,]*)\)\s*$")


def unread_from_title(title):
    """Unread count shown in a Gmail inbox tab title, or None for any other page."""
    parts = [p.strip() for p in (title or "").split(" - ")]
    if parts and parts[-1] == "Brave":  # window titles add the browser name
        parts.pop()
    if len(parts) < 3 or parts[-1] != "Gmail" or "@" not in parts[-2]:
        return None
    head, count = parts[0], 0
    m = _COUNT.match(head)
    if m:
        head, count = m[1], int(m[2].replace(",", ""))
    return count if head.casefold() in _INBOX else None


def _brave_path():
    for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        path = Path(os.environ.get(root, "")) / "BraveSoftware/Brave-Browser/Application/brave.exe"
        if path.is_absolute() and path.is_file():
            return path
    raise Notice("Brave was not found in its Windows installation folders.")


def _gmail_tabs():
    """(window, tab, unread) for every Gmail inbox tab in Brave. Needs COM on this thread."""
    from pywinauto import Desktop
    from app.automation.launchers import windows

    found = []
    for handle in windows("brave.exe"):
        try:
            window = Desktop(backend="uia").window(handle=handle)
            for tab in window.descendants(control_type="TabItem"):
                count = unread_from_title(tab.window_text())
                if count is not None:
                    found.append((window, tab, count))
        except Exception:  # window closed mid-scan, or Brave is starting up
            continue
    return found


def unread():
    """Unread count of the first Gmail inbox tab, or None when no Gmail tab is open."""
    tabs = _gmail_tabs()
    return max(c for _, _, c in tabs) if tabs else None


def open_gmail(gate, stop):
    """Bring the Gmail tab forward, or open Gmail in Brave when no tab has it."""
    tabs = _gmail_tabs()
    if tabs:
        window, tab, count = tabs[0]
        tab.select()
        window.set_focus()
        return f"Gmail is open. {_say_count(count)}"
    gate.check("Launch app", "Open Gmail in Brave?", stop)
    if stop.is_set():
        raise PermissionError
    subprocess.Popen([str(_brave_path()), URL])
    return "Opening Gmail in Brave. If it asks, sign in there yourself."


def _say_count(count):
    return {0: "No unread mail.", 1: "1 unread email."}.get(count, f"{count} unread emails.")


def read_inbox(gate, stop, limit=8, unread_only=False):
    """Text of the top inbox rows: sender, subject, snippet and time."""
    from app.privacy import sensitive

    gate.check("Gmail read", "Read the inbox rows from Gmail in Brave?", stop)
    tabs = _gmail_tabs()
    if not tabs:
        open_gmail(gate, stop)
        for _ in range(30):  # Gmail takes a few seconds to load
            if stop.wait(1):
                raise PermissionError
            tabs = _gmail_tabs()
            if tabs:
                break
        else:
            raise Notice("Gmail didn't load in Brave. Check you're signed in, then try again.")
    window, tab, count = tabs[0]
    tab.select()
    window.set_focus()
    rows = []
    for _ in range(10):  # the page's accessibility tree fills in after the tab is shown
        if stop.wait(0.5):
            raise PermissionError
        # Each email is a DataItem directly under the inbox DataGrid; its children are
        # the star, sender, subject and date cells, which would repeat the same text.
        rows = [
            r.window_text().strip()
            for grid in window.descendants(control_type="DataGrid")
            for r in grid.children(control_type="DataItem")
            if r.window_text().strip()
        ]
        if rows:
            break
    if not rows:
        raise Notice("I couldn't read the inbox list. Make sure Gmail shows your inbox.")
    if unread_only:
        rows = [r for r in rows if r.casefold().startswith("unread")]
        if not rows:
            return "No unread mail in the inbox."
    lines = []
    for row in rows[:limit]:
        text = re.sub(r"\s+", " ", row)
        lines.append("• " + ("[hidden: looks like payment or banking mail]" if sensitive(text) else text))
    return f"{_say_count(count)}\n" + "\n".join(lines)


class Watcher:
    """Checks Brave's Gmail tab every `every` seconds and calls `alert(new, total)`
    from its own thread when the unread count rises."""

    def __init__(self, alert, enabled, every=30):
        self.alert = alert
        self.enabled = enabled
        self.every = every
        self.last = None
        self._closed = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._closed.clear()
        self._thread = threading.Thread(target=self._run, name="gmail-watch", daemon=True)
        self._thread.start()

    def close(self):
        self._closed.set()

    def _run(self):
        from app.automation.windows import session

        while not self._closed.wait(self.every):
            if not self.enabled():
                self.last = None
                continue
            try:
                count = session(unread)
            except Exception:
                continue
            self.check(count)

    def check(self, count):
        if count is None:  # no Gmail tab right now: keep the last count
            return
        if self.last is not None and count > self.last:
            self.alert(count - self.last, count)
        self.last = count
