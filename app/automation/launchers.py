"""Explicit launch targets. No user-supplied path, command line or URL."""

import os
from pathlib import Path
import subprocess
import win32gui
import win32process
import psutil
from app.providers.ai import Notice


def windows(exe):
    handles = []

    def visit(h, _):
        if not win32gui.IsWindowVisible(h):
            return
        try:
            pid = win32process.GetWindowThreadProcessId(h)[1]
            names = {"whatsapp.exe", "whatsapp.root.exe"} if exe == "whatsapp.exe" else {exe}
            if psutil.Process(pid).name().casefold() in names:
                handles.append(h)
        except (psutil.Error, win32gui.error):
            return

    win32gui.EnumWindows(visit, None)
    return handles


def wait_window(exe, stop, old=()):
    for _ in range(60):
        if stop.wait(0.12):
            raise PermissionError
        for h in windows(exe):
            if h not in old or h == win32gui.GetForegroundWindow():
                return True
    return False


def brave(gate, stop, whatsapp=False):
    url = "https://web.whatsapp.com/" if whatsapp else "about:blank"
    for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        path = Path(os.environ.get(root, "")) / "BraveSoftware/Brave-Browser/Application/brave.exe"
        if path.is_absolute() and path.is_file():
            gate.check(
                "Launch app",
                "Open WhatsApp Web in Brave?" if whatsapp else "Open a blank Brave window?",
                stop,
            )
            old = windows("brave.exe")
            if stop.is_set():
                raise PermissionError
            subprocess.Popen([str(path), "--new-window", url])
            if wait_window("brave.exe", stop, old):
                return (
                    "Brave is open."
                    if not whatsapp
                    else "Brave is open. Complete WhatsApp sign-in yourself."
                )
            return "Brave launch requested. I couldn't verify a new window."
    raise Notice("Brave was not found in its Windows installation folders.")
