import os
import subprocess
from pathlib import Path
import re
from app.automation.launchers import brave, wait_window, windows
from win32com.client import Dispatch
from app.providers.ai import Notice


def open_app(gate, stop):
    try:
        apps = Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
        appid = next(
            (
                a.Path
                for a in apps.Items()
                if re.fullmatch(r"5319275A\.WhatsAppDesktop_[a-z0-9]+![a-zA-Z0-9.]+", a.Path or "")
            ),
            None,
        )
    except Exception:
        appid = None
    if not appid:
        return brave(gate, stop, whatsapp=True)
    gate.check("Launch app", "Open installed WhatsApp Desktop?", stop)
    old = windows("whatsapp.exe")
    if stop.is_set():
        raise PermissionError
    try:
        os.startfile("whatsapp:")
    except OSError:
        subprocess.Popen(
            [str(Path(os.environ["SystemRoot"]) / "explorer.exe"), "shell:AppsFolder\\" + appid]
        )
    if wait_window("whatsapp.exe", stop, old):
        return "WhatsApp Desktop is open."
    if not windows("whatsapp.exe") and not stop.is_set():
        subprocess.Popen(
            [str(Path(os.environ["SystemRoot"]) / "explorer.exe"), "shell:AppsFolder\\" + appid]
        )
        if wait_window("whatsapp.exe", stop, old):
            return "WhatsApp Desktop is open."
    if windows("whatsapp.exe"):
        return "WhatsApp is running. Select it from the taskbar."
    raise Notice("WhatsApp did not open. Use open WhatsApp Web to launch Brave.")


def draft(text, cfg, gate, stop):
    from app.privacy import protect

    protect(text)
    recipient, sep, message = text.partition(":")
    recipient = recipient.strip()
    message = message.strip()
    if not sep or not recipient or not message or len(recipient) > 80 or len(message) > 1500:
        raise Notice("Use draft Rahul: I will call tomorrow")
    if any(ord(c) < 32 or 0x202A <= ord(c) <= 0x202E or 0x2066 <= ord(c) <= 0x2069 for c in text):
        raise Notice("Remove control characters first.")
    gate.check(
        "WhatsApp send",
        f"Copy draft for manual sending?\nRecipient: {recipient}\nMessage: {message}\nClipboard history may save this text. You must verify the recipient and press Send in WhatsApp.",
        stop,
    )
    cfg["post"]("copy", message)
    return f"Draft for {recipient}: {message}\nSearch in WhatsApp, verify the number, paste, review and press Send yourself. Delivery is unverified."
