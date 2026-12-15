import ctypes
from ctypes.wintypes import MSG
from PySide6.QtCore import QAbstractNativeEventFilter


class Emergency(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.ok = False

    def bind(self, key):
        self.close()
        if key not in ("F8", "F9", "F10"):
            raise ValueError
        self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, 918, 0x4006, 111 + int(key[1:])))
        return self.ok

    def close(self):
        if self.ok:
            ctypes.windll.user32.UnregisterHotKey(None, 918)
            self.ok = False

    def nativeEventFilter(self, eventType, message):
        msg = MSG.from_address(int(message))
        if msg.message == 0x312 and msg.wParam == 918:
            self.callback()
            return True, 0
        return False, 0


# MOD_NOREPEAT 0x4000 | MOD_ALT 1 | MOD_CONTROL 2 | MOD_SHIFT 4
COMMAND_KEYS = {
    "Ctrl+Shift+Space": (0x4006, 0x20),
    "Ctrl+Alt+Space": (0x4003, 0x20),
    "Ctrl+Alt+R": (0x4003, 0x52),
    "Off": None,
}


class Hotkey(QAbstractNativeEventFilter):
    """Global shortcut that starts a voice command."""

    ID = 919

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.ok = False

    def bind(self, name):
        self.close()
        combo = COMMAND_KEYS.get(name, COMMAND_KEYS["Ctrl+Shift+Space"])
        if combo is None:
            return True
        self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, *combo))
        return self.ok

    def close(self):
        if self.ok:
            ctypes.windll.user32.UnregisterHotKey(None, self.ID)
            self.ok = False

    def nativeEventFilter(self, eventType, message):
        msg = MSG.from_address(int(message))
        if msg.message == 0x312 and msg.wParam == self.ID:
            self.callback()
            return True, 0
        return False, 0


LIVE_KEYS = {
    "Ctrl+Alt+L": (0x4003, 0x4C),
    "Ctrl+Shift+L": (0x4006, 0x4C),
    "Ctrl+Alt+G": (0x4003, 0x47),
    "Off": None,
}


class LiveHotkey(Hotkey):
    """Global shortcut that starts live mode, or ends it when it's on."""

    ID = 920

    def bind(self, name):
        self.close()
        combo = LIVE_KEYS.get(name, LIVE_KEYS["Ctrl+Alt+L"])
        if combo is None:
            return True
        self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, *combo))
        return self.ok


CLIP_KEYS = {
    "Ctrl+Shift+Y": (0x4006, 0x59),
    "Ctrl+Alt+Y": (0x4003, 0x59),
    "Ctrl+Shift+Space": COMMAND_KEYS["Ctrl+Shift+Space"],
    "Off": None,
}


class ClipboardHotkey(Hotkey):
    ID = 921

    def bind(self, name):
        self.close()
        combo = CLIP_KEYS.get(name)
        if combo is None:
            return name == "Off"
        self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, *combo))
        return self.ok


class PreviousWindow:
    """Remember only the last external foreground HWND. Never observe text or input."""

    def __init__(self):
        from ctypes.wintypes import DWORD, HWND, LONG, HANDLE

        self.hwnd = ctypes.windll.user32.GetForegroundWindow()
        callback = ctypes.WINFUNCTYPE(None, HANDLE, DWORD, HWND, LONG, LONG, DWORD, DWORD)
        self.callback = callback(self.changed)
        install = ctypes.windll.user32.SetWinEventHook
        install.restype = HANDLE
        # EVENT_SYSTEM_FOREGROUND, WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS
        self.hook = install(3, 3, None, self.callback, 0, 0, 2)

    def changed(self, hook, event, hwnd, *_):
        self.hwnd = hwnd

    def close(self):
        if self.hook:
            ctypes.windll.user32.UnhookWinEvent(ctypes.c_void_p(self.hook))
            self.hook = None
