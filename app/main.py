import html
import os
import sys
import time
import threading
import winreg
from pathlib import Path

os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_XET="1", DO_NOT_TRACK="1")
from PySide6.QtCore import (
    Qt,
    QSettings,
    QSize,
    QTimer,
    Signal,
    QStandardPaths,
    QThreadPool,
    QLockFile,
)
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QScrollArea,
    QTextEdit,
    QLineEdit,
    QPushButton,
    QMenu,
    QSystemTrayIcon,
    QMessageBox,
)
from app.ui.overlay import Pet, State, portrait
from app.ui.settings import Settings
from app.permissions import Gate
import asyncio
from app.providers import voice, codex
from app.providers.wake import WakeWord
from app.providers.ai import Notice
from app import agent, dialogue
from app.privacy import protect, sensitive, WARNING
from app.emergency import Emergency, Hotkey, LiveHotkey, ClipboardHotkey
from app import tasks
from app.integrations.cloud import Cloud
from app.integrations.gmail import Gmail, quiet
from app.integrations import gmail_web

STYLE = """
QWidget {background:#131316;color:#ededf0;font:10pt "Segoe UI"}
QLabel, QCheckBox {background:transparent}
QToolTip {background:#232329;color:#ededf0;border:1px solid #34343c;padding:6px;border-radius:6px}
QLabel#title {font:700 13pt "Segoe UI";color:#fafafa}
QLabel#status {color:#9b9ba6;font:9pt "Segoe UI"}
QLabel#intro {font:600 15pt "Segoe UI";color:#fafafa}
QLabel#hint {color:#8e8e99;font:9pt "Segoe UI"}
QLabel#pageTitle {font:600 13pt "Segoe UI";color:#fafafa;padding-bottom:2px}
QLabel#cardTitle {font:600 10.5pt "Segoe UI";color:#fafafa}
QLabel#listen {color:#fca5a5;font-weight:600;padding:2px 4px}
QLabel#preview {color:#b4b4bf;background:#1a1a1f;border:1px solid #26262c;border-radius:10px;padding:10px;font:9.5pt "Segoe UI"}
QFrame#divider {background:#232329;border:0}
QFrame#composer {background:#1c1c21;border:1px solid #2c2c33;border-radius:16px}
QFrame#card {background:#1a1a1f;border:1px solid #2a2a31;border-radius:12px}
QFrame#card QLabel {background:transparent}
QTextEdit {background:transparent;border:0;font:10.5pt "Segoe UI";selection-background-color:#5b4d1c}
QLineEdit,QSpinBox,QComboBox {background:#1c1c21;border:1px solid #2e2e35;border-radius:8px;padding:6px 10px;selection-background-color:#5b4d1c;min-height:18px}
QLineEdit:focus,QSpinBox:focus,QComboBox:focus {border:1px solid #a68a1f}
QLineEdit#entry {background:transparent;border:0;padding:8px 4px;font-size:10.5pt}
QComboBox::drop-down {border:0;width:22px}
QComboBox QAbstractItemView {background:#1c1c21;border:1px solid #2e2e35;selection-background-color:#2e2a1c;outline:0;padding:4px}
QSpinBox::up-button,QSpinBox::down-button {border:0;width:16px}
QPushButton {background:#222228;border:1px solid #2e2e35;border-radius:9px;padding:7px 14px;font-weight:500;color:#e4e4e7}
QPushButton:hover {background:#2a2a31;border-color:#3a3a43}
QPushButton:pressed {background:#1d1d22}
QPushButton:disabled {color:#6b6b75;background:#1a1a1e;border-color:#24242a}
QPushButton#accent {background:#facc15;color:#16161a;border:0;font-weight:600}
QPushButton#accent:hover {background:#fde047}
QPushButton#accent:pressed {background:#eab308}
QPushButton#accent:disabled {background:#2a2a30;color:#6b6b75}
QPushButton#subtle {background:transparent;border:0;color:#a1a1aa;padding:6px 10px}
QPushButton#subtle:hover {background:#222228;color:#fafafa}
QPushButton#icon {background:transparent;border:0;border-radius:9px;padding:0}
QPushButton#icon:hover {background:#222228;color:#fafafa}
QPushButton#chip {background:#18181c;border:1px solid #2a2a31;border-radius:14px;padding:5px 10px;color:#c4c4cc;font-size:9pt}
QPushButton#chip:hover {border-color:#6b5a1e;color:#fde047}
QPushButton#chip:disabled {color:#5c5c66;border-color:#202025}
QPushButton#mic {border-radius:12px;padding:8px 12px;background:#24242a}
QPushButton#mic:checked {background:#3b1d22;border:1px solid #b45a5a;color:#fecaca}
QCheckBox {spacing:8px}
QCheckBox::indicator {width:16px;height:16px;border-radius:5px;border:1px solid #3a3a43;background:#1c1c21}
QCheckBox::indicator:hover {border-color:#a68a1f}
QCheckBox::indicator:checked {background:#facc15;border-color:#facc15}
QMenu {background:#1c1c21;border:1px solid #2e2e35;border-radius:10px;padding:6px}
QMenu::item {padding:7px 20px 7px 12px;border-radius:6px;background:transparent}
QMenu::item:selected {background:#2a2a31}
QMenu::separator {height:1px;background:#2e2e35;margin:5px 8px}
QListWidget#nav {background:transparent;border:0;outline:0}
QListWidget#nav::item {padding:9px 12px;border-radius:8px;color:#a1a1aa;margin:1px 0}
QListWidget#nav::item:hover {background:#1c1c21;color:#e4e4e7}
QListWidget#nav::item:selected {background:#262219;color:#fde047}
QScrollArea,QStackedWidget {border:0;background:transparent}
QScrollBar:vertical {background:transparent;width:10px;margin:2px}
QScrollBar::handle:vertical {background:#2e2e35;border-radius:4px;min-height:30px}
QScrollBar::handle:vertical:hover {background:#3d3d46}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent}
QPlainTextEdit {background:#16161a;border:1px solid #26262c;border-radius:10px;font:9pt "Consolas"}
"""


def arrows(folder):
    """Style sheet rules for dropdown and spin box arrows. Qt style sheets need image files,
    so the chevrons are drawn once into the app's data folder."""
    paths = {}
    for name, points in (
        ("down", ((8, 12), (16, 20), (24, 12))),
        ("up", ((8, 20), (16, 12), (24, 20))),
    ):
        pix = QPixmap(32, 32)
        pix.fill(QColor(0, 0, 0, 0))
        with QPainter(pix) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#a1a1aa"), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for a, b in zip(points, points[1:]):
                p.drawLine(*a, *b)
        path = Path(folder) / f"arrow-{name}.png"
        pix.save(str(path))
        paths[name] = path.as_posix()
    return f"""
QComboBox::drop-down {{border:0;width:28px}}
QComboBox::down-arrow {{image:url("{paths["down"]}");width:12px;height:12px}}
QSpinBox::up-arrow {{image:url("{paths["up"]}");width:10px;height:10px}}
QSpinBox::down-arrow {{image:url("{paths["down"]}");width:10px;height:10px}}
"""


def glyph(kind, color="#a1a1aa"):
    """Simple line icons drawn in code, so no icon or emoji font has to load."""
    pix = QPixmap(64, 64)
    pix.fill(QColor(0, 0, 0, 0))
    with QPainter(pix) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(color), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if kind == "new":
            p.drawLine(32, 14, 32, 50)
            p.drawLine(14, 32, 50, 32)
        elif kind == "settings":
            p.translate(32, 32)
            for _ in range(8):
                p.drawLine(0, -15, 0, -23)
                p.rotate(45)
            p.drawEllipse(-14, -14, 28, 28)
            p.drawEllipse(-5, -5, 10, 10)
        elif kind == "power":
            p.drawArc(13, 15, 38, 38, 120 * 16, 300 * 16)
            p.drawLine(32, 9, 32, 31)
    return QIcon(pix)


STATUS_COLORS = {
    State.IDLE: "#4ade80",
    State.LISTEN: "#6fffd1",
    State.THINK: "#b89cff",
    State.TALK: "#facc15",
    State.WORK: "#7cc4ff",
    State.ASK: "#fb923c",
    State.ERROR: "#f87171",
    State.NOTICE: "#facc15",
    State.SLEEP: "#71717a",
}


class Panel(QWidget):
    events = Signal(object, str, object)
    account_ready = Signal(object)
    alert_ready = Signal(str)
    remote_ready = Signal(str, object)
    wake_heard = Signal(str)
    stop_heard = Signal()
    mail_heard = Signal(int, int)

    def __init__(self, s, folder):
        super().__init__()
        self.s = s
        self.folder = folder
        from app.todos import Todos

        self.todos = Todos(folder)
        self.todo_timer = QTimer(self)
        self.todo_timer.timeout.connect(self.check_todos)
        self.todo_timer.start(1000)
        self.cloud = Cloud()
        self.gmail = Gmail()
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll)
        self.poll_timer.start(s.value("interval", 180, int) * 1000)
        self.gate = Gate(s, folder / "activity.jsonl")
        self.gate.prompt.connect(self.ask)
        self.events.connect(self.handle)
        self.account_ready.connect(self.on_account)
        self.alert_ready.connect(self.show_alert)
        self.remote_ready.connect(self.on_remote)
        self.wake_heard.connect(self.on_wake)
        self.stop_heard.connect(self.on_voice_stop)
        self.mail_heard.connect(self.on_new_mail)
        self.tray_action = None
        tasks.SCHEDULER.alert = self.alert_ready.emit
        self.commanding = False
        self.choices = ()
        self.choice_other = None
        self.account = None
        self.checking = False
        self.recheck = False
        self.current = State.IDLE
        self.stop = threading.Event()
        self.release = threading.Event()
        self.history = []
        self.summary_turns = []
        self.voice_chat = False
        self.dialog = None
        self.clip_window = None
        from app.emergency import PreviousWindow

        self.previous_window = PreviousWindow()
        QApplication.instance().aboutToQuit.connect(self.previous_window.close)
        self.busy = False
        self.dictating = False
        self.live_turn = threading.Event()  # Esc in live mode: abort the current turn only
        self.esc_down = False
        self.esc_last = 0.0
        self.esc_timer = QTimer(self, interval=50)
        self.esc_timer.timeout.connect(self.watch_esc)
        self.esc_timer.start()
        self.clock = QTimer(self, interval=250)
        self.clock.timeout.connect(self.elapsed)
        self.setWindowTitle("Ronnie")
        self.resize(460, 620)
        self.setMinimumSize(440, 460)
        self.pet = Pet(s)
        self.pet.clicked.connect(self.toggle)
        self.pet.menu.connect(self.menu_at)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(10)

        def button(row, text, callback, name=None, tip=None):
            b = QPushButton(text)
            b.clicked.connect(callback)
            b.setCursor(Qt.PointingHandCursor)
            if name:
                b.setObjectName(name)
            if tip:
                b.setToolTip(tip)
            row.addWidget(b)
            return b

        head = QHBoxLayout()
        head.setSpacing(10)
        layout.addLayout(head)
        self.avatar = QLabel()
        head.addWidget(self.avatar)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(QLabel("Ronnie", objectName="title"))
        self.label = QLabel(objectName="status")
        self.label.setTextFormat(Qt.RichText)
        names.addWidget(self.label)
        head.addLayout(names, 1)
        self.memory_button = button(
            head, "Memory", self.timeline, "chip", "Search and edit saved memories"
        )
        for kind, callback, tip in [
            ("new", self.new_chat, "New chat"),
            ("settings", self.configure, "Settings"),
            ("power", self.quit_app, "Quit Ronnie"),
        ]:
            icon = button(head, "", callback, "icon", tip)
            icon.setIcon(glyph(kind))
            icon.setIconSize(QSize(18, 18))
            icon.setFixedSize(34, 34)
        divider = QFrame(objectName="divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        from app.ui.model_picker import ModelPicker

        bar = QHBoxLayout()
        self.model_picker = ModelPicker(self)
        bar.addWidget(self.model_picker, 1)
        button(bar, "To-dos", self.open_todos, "chip")
        self.voice_toggle = button(
            bar, "Voice", self.toggle_voice, "chip", "Enable or mute all microphone input"
        )
        self.clip_button = button(bar, "Clipboard", self.toggle_clipboard, "chip")
        self.clip_button.setFocusPolicy(Qt.NoFocus)
        layout.addLayout(bar)
        self.clip_area = QScrollArea(widgetResizable=True)
        self.clip_area.setFrameShape(QFrame.NoFrame)
        self.clip_area.hide()
        layout.addWidget(self.clip_area, 1)
        self.chat_area = QWidget()
        layout.addWidget(self.chat_area, 1)
        layout = QVBoxLayout(self.chat_area)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.log = QTextEdit(readOnly=True)
        self.log.document().setDocumentMargin(4)
        self.log.hide()
        layout.addWidget(self.log, 1)
        self.welcome = QWidget()
        intro = QVBoxLayout(self.welcome)
        intro.setAlignment(Qt.AlignCenter)
        intro.setSpacing(6)
        self.art = QLabel(alignment=Qt.AlignCenter)
        intro.addWidget(self.art)
        intro.addSpacing(6)
        intro.addWidget(
            QLabel("What can I help with?", objectName="intro", alignment=Qt.AlignCenter)
        )
        intro.addWidget(
            QLabel(
                "Speak or type in Hindi, English or Hinglish.",
                objectName="hint",
                alignment=Qt.AlignCenter,
            )
        )
        layout.addWidget(self.welcome, 1)
        shortcuts = QHBoxLayout()
        shortcuts.setSpacing(6)
        self.speak_button = button(
            shortcuts,
            "Speak",
            self.voice_command,
            "chip",
            "Say a task, like “volume up” or “what can you do”. Shortcut: Ctrl+Shift+Space",
        )
        self.tasks_button = button(
            shortcuts, "Tasks", lambda: None, "chip", "Run a task with one click"
        )
        self.tasks_menu = QMenu(self)
        self.tasks_menu.aboutToShow.connect(self.fill_tasks)
        self.tasks_button.setMenu(self.tasks_menu)
        self.screen_button = button(
            shortcuts,
            "Explain screen",
            lambda: self.quick("look at my screen"),
            "chip",
            "Select a window within 8 seconds. Only standard controls can be shared, never pixels.",
        )
        self.live_button = button(
            shortcuts,
            "◉ Live",
            self.start_live,
            "chip",
            "Live mode: talk hands-free while Ronnie sees your screen, answers and can do things. "
            "Say “stop” or press End to finish.",
        )
        self.help_button = button(
            shortcuts,
            "Help",
            lambda: self.quick("what can you do"),
            "chip",
            "What can Ronnie do? Shows every task and example phrases.",
        )
        shortcuts.addStretch()
        layout.addLayout(shortcuts)
        self.listening = QLabel(objectName="listen")
        self.listening.hide()
        layout.addWidget(self.listening)
        self.preview = QLabel(wordWrap=True, objectName="preview")
        self.preview.setTextFormat(Qt.PlainText)
        self.preview.hide()
        layout.addWidget(self.preview)
        composer = QFrame(objectName="composer")
        row = QHBoxLayout(composer)
        row.setContentsMargins(6, 6, 6, 6)
        row.setSpacing(6)
        layout.addWidget(composer)
        self.talk = QPushButton(
            "●   Talk" if s.value("handsfree", True, bool) else "●   Mic off", objectName="mic"
        )
        self.talk.setCheckable(True)
        self.talk.setCursor(Qt.PointingHandCursor)
        self.talk.setToolTip(
            "Tap to start a spoken conversation. Tap again to stop. Dictation mode is in Settings → Voice."
        )
        self.talk.clicked.connect(self.record)
        row.addWidget(self.talk)
        self.entry = QLineEdit(placeholderText="Message Ronnie…", objectName="entry")
        self.entry.setMaxLength(4000)
        self.entry.setContextMenuPolicy(Qt.CustomContextMenu)
        self.entry.customContextMenuRequested.connect(self.draft_menu)
        self.entry.returnPressed.connect(self.submit)
        row.addWidget(self.entry, 1)
        self.stop_button = button(row, "Cancel", self.cancel, "subtle")
        self.stop_button.hide()
        self.send = button(row, "Send", self.submit, "accent")
        self.menu = QMenu()
        self.voice_action = self.menu.addAction("Voice command", self.voice_command)
        self.menu.addAction("Open chat", self.toggle)
        self.menu.addAction("To-dos", self.open_todos)
        self.voice_switch = self.menu.addAction("Voice", self.toggle_voice)
        self.clip_action = self.menu.addAction("Clipboard assistant", self.open_clipboard)
        self.live_action = self.menu.addAction("Live mode (see my screen)", self.toggle_live)
        self.menu.addAction("Show Ronnie", self.pet.show)
        self.menu.addAction("Hide Ronnie", self.pet.hide)
        self.menu.addAction("Settings", self.configure)
        self.menu.addSeparator()
        self.through = self.menu.addAction("Click through")
        self.through.setCheckable(True)
        self.through.toggled.connect(self.pet.apply)
        self.sleep = self.menu.addAction("Pause animation")
        self.sleep.setCheckable(True)
        self.sleep.toggled.connect(lambda _: self.state(State.IDLE))
        self.menu.addSeparator()
        self.menu.addAction("Stop what Ronnie is doing", self.cancel)
        self.menu.addAction("Reset temporary permissions", self.revoke)
        self.pause = self.menu.addAction("Pause actions")
        self.pause.setCheckable(True)
        self.pause.toggled.connect(self.set_paused)
        self.menu.addSeparator()
        self.menu.addAction("Quit Ronnie", QApplication.quit)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("Ronnie")
        self.tray.activated.connect(self.tray_click)
        self.tray.messageClicked.connect(self.tray_message_click)
        self.tray.show()
        self.hotkey = Emergency(self.emergency)
        QApplication.instance().installNativeEventFilter(self.hotkey)
        QApplication.instance().aboutToQuit.connect(self.hotkey.close)
        self.command_key = Hotkey(self.voice_command)
        QApplication.instance().installNativeEventFilter(self.command_key)
        QApplication.instance().aboutToQuit.connect(self.command_key.close)
        self.live_key = LiveHotkey(self.toggle_live)
        QApplication.instance().installNativeEventFilter(self.live_key)
        QApplication.instance().aboutToQuit.connect(self.live_key.close)
        self.clip_key = ClipboardHotkey(self.open_clipboard)
        QApplication.instance().installNativeEventFilter(self.clip_key)
        QApplication.instance().aboutToQuit.connect(self.clip_key.close)
        self.bind()
        self.wake_allowed = self.stop_allowed = False
        self.wake = WakeWord(
            self.wake_heard.emit,
            lambda: self.wake_allowed and not self.busy and not self.gate.paused,
            lambda: self.wake_mic,
            lambda: self.wake_language,
            self.stop_heard.emit,
            # While a task runs, except when Ronnie itself is recording your words.
            lambda: self.stop_allowed and self.busy and self.current != State.LISTEN,
            recognizer=lambda: self.wake_recognizer,
        )
        QApplication.instance().aboutToQuit.connect(self.wake.close)
        self.mail_watch_on = False
        self.mail_watch = gmail_web.Watcher(
            self.mail_heard.emit, lambda: self.mail_watch_on and not self.gate.paused
        )
        QApplication.instance().aboutToQuit.connect(self.mail_watch.close)
        QApplication.instance().aboutToQuit.connect(codex.WARM.close)
        self.configure_ai()
        self.model_picker.refresh()
        self.portraits()
        self.update_wake()
        self.state(State.IDLE)

    def check_account(self, force=False):
        """Ask Codex in the background whether ChatGPT is signed in."""
        if self.checking or (not force and self.s.value("provider", "Offline") != codex.SERVICE):
            return
        self.checking = True
        QThreadPool.globalInstance().start(lambda: self.account_ready.emit(codex.status()))

    def on_account(self, result):
        self.checking = False
        self.account = result
        self.state(self.current)

    def bind(self):
        self.clip_key.close()
        if not self.hotkey.bind(self.s.value("hotkey", "F8")):
            self.write(
                "Status",
                "Emergency shortcut unavailable. Physical input disabled. Select another shortcut.",
            )
        key = self.s.value("commandKey", "Ctrl+Shift+Space")
        if not self.command_key.bind(key):
            self.write(
                "Status",
                f"{key} is used by another app. Pick another voice shortcut in Settings → Voice.",
            )
        label = "" if key == "Off" else f"  ({key})"
        self.voice_action.setText("Voice command" + label)
        self.speak_button.setToolTip(
            "Say a task, like “volume up” or “what can you do”."
            + (f" Shortcut: {key}" if label else "")
        )
        live = self.s.value("liveKey", "Ctrl+Alt+L")
        if not self.live_key.bind(live):
            self.write(
                "Status",
                f"{live} is used by another app. Pick another live mode shortcut in Settings → Voice.",
            )
        tip = "" if live == "Off" else f"  ({live})"
        self.live_action.setText("Live mode (see my screen)" + tip)
        clip = self.s.value("clipKey", "Ctrl+Shift+Y")
        available = (clip == "Off" or clip != key) and self.clip_key.bind(clip)
        if not available:
            self.write(
                "Status",
                f"{clip} unavailable. Use the tray or choose another key in Settings → Clipboard.",
            )
        shortcut = f"  ({clip})" if available and clip != "Off" else ""
        self.clip_button.setToolTip("Clipboard assistant" + shortcut)
        self.clip_action.setText("Clipboard assistant" + shortcut)
        self.live_button.setToolTip(
            "Live mode: talk hands-free while Ronnie sees your screen, answers and can do things. "
            "Say “stop” or press End to finish."
            + (f" Shortcut: {live}, press again to end." if tip else "")
        )

    def open_todos(self):
        if getattr(self, "todo_window", None):
            self.todo_window.raise_()
            return
        from app.ui.todos import TodoWindow

        self.todo_window = window = TodoWindow(self, self.todos)
        window.exec()
        self.todo_window = None
        window.deleteLater()

    def check_todos(self):
        from datetime import datetime

        row = self.todos.due(datetime.now())
        if row:
            self.show_alert(
                "Reminder: " + row["title"] + (" — " + row["note"] if row["note"] else "")
            )

    def toggle_voice(self):
        self.s.setValue("mute", not self.s.value("mute", False, bool))
        self.update_wake()

    def update_wake(self):
        """Read wake word settings on the UI thread; the listener thread only reads these copies."""
        self.wake_mic = self.s.value("mic", "Default")
        self.wake_recognizer = self.s.value("recognizer", "Balanced")
        self.wake_language = self.s.value("language", "Auto")
        muted = self.s.value("mute", False, bool)
        label = "Voice off" if muted else "Voice on"
        self.voice_toggle.setText(label)
        self.voice_toggle.setStyleSheet("color:#fca5a5" if muted else "color:#86efac")
        self.voice_switch.setText(
            label + (" · Enable microphone" if muted else " · Mute microphone")
        )
        if muted:
            self.pending_live = False
            if self.commanding or self.dictating or getattr(self, "live_on", False):
                self.cancel()
        self.wake_allowed = self.s.value("wake", False, bool) and not muted
        self.stop_allowed = self.s.value("voice_stop", False, bool) and not muted
        if self.wake_allowed or self.stop_allowed:
            self.wake.start()
        else:
            self.wake.close()
        self.mail_watch_on = self.s.value("gmail_watch", False, bool)
        if self.mail_watch_on:
            self.mail_watch.start()
        else:
            self.mail_watch.close()
        heard = [
            "“Ronnie”" if self.wake_allowed else "",
            "“stop” during tasks" if self.stop_allowed else "",
        ]
        heard = " and ".join(h for h in heard if h)
        self.tray.setToolTip(f"Ronnie · listening for {heard}" if heard else "Ronnie")

    def on_voice_stop(self):
        """Heard "stop", "cancel this", "abort"… while a task was running."""
        if not self.stop_allowed or not self.busy:
            return
        self.cancel()
        self.write("Ronnie", "Stopped. You said stop.")
        self.pet.say("Okay, stopped.", seconds=4)

    def on_wake(self, rest):
        """Someone said "Ronnie". Words after the name are run as the command directly."""
        if not self.wake_allowed or self.busy or self.gate.paused:
            return
        if not rest:
            self.voice_command()
            return
        self.commanding = True
        self.release = threading.Event()
        self.pet.show()
        self.pet.say(f"“{rest}”", seconds=5)
        self.start(None, command=True, first=rest)

    def voice_command(self):
        """Shortcut pressed: listen for one task. Pressing again finishes listening early."""
        if self.clip_window:
            self.pet.say("Close the clipboard assistant first.")
            return
        if self.gate.paused:
            self.pet.say("Actions are paused. Resume them from the tray menu.")
            return
        if self.s.value("mute", False, bool):
            self.pet.say("The microphone is muted in Settings → Voice.")
            return
        if self.commanding and self.current == State.LISTEN:
            self.release.set()
            return
        if self.busy:
            self.cancel()
        self.commanding = True
        self.release = threading.Event()
        self.pet.show()
        self.pet.say("I'm listening… tell me a task, or ask “what can you do?”", seconds=8)
        self.start(None, command=True)

    def fill_tasks(self):
        self.tasks_menu.clear()
        self.tasks_menu.addAction(self.clip_action)
        self.tasks_menu.addSeparator()
        cfg = dict(routines=self.s.value("routines", tasks.DEFAULT_ROUTINES))
        groups = {}
        for task in tasks.all_tasks(cfg):
            groups.setdefault(task.group, []).append(task)
        for group, items in groups.items():
            sub = self.tasks_menu.addMenu(group)
            for task in items:
                sub.addAction(task.title, lambda t=task.title: self.quick(t))
        self.tasks_menu.addSeparator()
        for template in (
            "set a timer for 10 minutes",
            "remind me in 20 minutes to ",
            "note ",
            "open ",
            "set volume to 40",
        ):
            self.tasks_menu.addAction(template.strip() + "…", lambda t=template: self.prefill(t))

    def prefill(self, text):
        if not self.isVisible():
            self.toggle()
        self.entry.setText(text)
        self.entry.setFocus()

    def on_new_mail(self, new, total):
        """Brave's Gmail tab shows more unread mail than at the last check."""
        what = "1 new email" if new == 1 else f"{new} new emails"
        message = f"{what} in Gmail. Click here or say “open Gmail” to see it."
        hour = time.localtime().tm_hour
        if quiet(hour, self.s.value("quietStart", 22, int), self.s.value("quietEnd", 8, int)):
            self.tray.showMessage("Ronnie", message, self.windowIcon(), 10000)
        else:
            self.show_alert(message)
        self.tray_action = "gmail"

    def tray_message_click(self):
        if self.tray_action == "gmail":
            self.open_gmail()
        self.tray_action = None

    def open_gmail(self):
        def work():
            from app.automation.windows import session

            try:
                session(gmail_web.open_gmail, self.gate, threading.Event())
            except Exception as e:
                self.alert_ready.emit(f"Couldn't open Gmail: {e}")

        QThreadPool.globalInstance().start(work)

    def show_alert(self, message):
        """A timer, reminder or focus session finished."""
        import winsound

        self.tray_action = None
        self.pet.show()
        if not self.busy:
            self.state(State.NOTICE)
            QTimer.singleShot(5000, lambda: None if self.busy else self.state(State.IDLE))
        self.pet.say(message, seconds=15)
        self.write("Ronnie", message)
        self.tray.showMessage("Ronnie", message, self.windowIcon(), 10000)
        winsound.MessageBeep(0x40)
        if self.s.value("speech", True, bool):
            cfg = self.voice_settings()
            spoken = message
            QThreadPool.globalInstance().start(
                lambda: voice.speak(spoken, cfg, threading.Event(), lambda _: None)
            )

    def on_remote(self, kind, value):
        if kind == "todos":
            self.open_todos()
        elif kind == "live":
            self.pending_live = True
            if not self.busy:
                QTimer.singleShot(300, self.start_live)
        elif kind == "provider":
            # Spoken or typed "switch to Ollama": takes effect from the next request.
            self.s.setValue("provider", value)
            self.model_picker.refresh()
            self.history.clear()
            self.summary_turns.clear()
            self.state(self.current)
            self.check_account()
            self.warm_ai()
        elif kind == "hide":
            self.pet.hide()
            QTimer.singleShot(int(value or 1500), self.pet.show)

    def voice_settings(self):
        return {
            k: self.s.value(k, d, type(d))
            for k, d in dict(
                speech=True,
                voice="Default",
                output="Default",
                speed=0,
                tts="Piper",
                speaker="Default",
                language="Auto",
            ).items()
        }

    def emergency(self):
        self.pause.setChecked(True)
        self.cancel()
        self.pet.emote("scared", 1.6)
        self.pet.say("Stopped. Resume actions from the tray.")

    def quit_app(self):
        if (
            QMessageBox.question(
                self, "Ronnie", "Quit Ronnie? Any running action will be cancelled."
            )
            == QMessageBox.Yes
        ):
            QApplication.quit()

    def set_paused(self, paused):
        self.gate.paused = paused
        self.cancel()

    def tray_click(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.pet.show()
            self.toggle()

    def menu_at(self, pos):
        self.menu.popup(pos)

    def toggle(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            a = self.pet.screen().availableGeometry()
            x = self.pet.x() - self.width() - 8
            if x < a.left():
                x = self.pet.geometry().right() + 8
            self.move(
                max(a.left(), min(a.right() - self.width(), x)),
                max(a.top(), min(a.bottom() - self.height(), self.pet.y() - 260)),
            )
            self.showNormal()
            self.raise_()
            self.activateWindow()
            self.entry.setFocus()

    def draft_menu(self, pos):
        menu = self.entry.createStandardContextMenu()
        menu.addSeparator()
        action = menu.addAction("Clipboard assistant", self.open_clipboard)
        action.setEnabled(not self.busy)
        menu.exec(self.entry.mapToGlobal(pos))
        menu.deleteLater()

    def new_chat(self):
        self.close_clipboard()
        self.clear()

    @property
    def selection_target(self):
        from app.automation.windows import window_target

        try:
            return window_target(self.previous_window.hwnd)
        except Notice:
            return None

    def toggle_clipboard(self):
        if self.clip_window:
            self.close_clipboard()
        else:
            self.open_clipboard()

    def open_clipboard(self):
        import win32gui
        from app.ui.clipboard import Assistant

        if not self.clip_window and (self.busy or self.gate.paused):
            self.pet.say("Finish the current task or resume actions first.")
            return
        import win32process

        hwnd = win32gui.GetForegroundWindow()
        if hwnd and win32process.GetWindowThreadProcessId(hwnd)[1] != os.getpid():
            self.previous_window.hwnd = hwnd
        if not self.clip_window:
            self.clip_window = Assistant(self)
            self.busy = True
            self.chat_area.hide()
            self.clip_area.setWidget(self.clip_window)
            self.clip_area.show()
            self.clip_button.setText("Back to chat")
            self.memory_button.setEnabled(False)
        if not self.isVisible() or self.isMinimized():
            self.toggle()
        self.raise_()
        self.activateWindow()
        self.clip_window.preview.setFocus()

    def close_clipboard(self):
        box = self.clip_window
        if not box:
            return
        box.cancel()
        self.clip_window = None
        self.busy = False
        self.clip_area.hide()
        self.clip_area.takeWidget().deleteLater()
        self.chat_area.show()
        self.clip_button.setText("Clipboard")
        self.memory_button.setEnabled(True)
        self.state(State.IDLE)
        if box.to_chat:
            self.write("Ronnie", box.to_chat)
        self.entry.setFocus()

    def timeline(self):
        if self.busy or self.gate.paused:
            self.pet.say("Finish the current task or resume actions first.")
            return
        from app.ui.timeline import Timeline

        self.busy = True
        self.memory_window = Timeline(self)
        self.memory_window.exec()
        settings = self.memory_window.settings_requested
        self.memory_window.deleteLater()
        self.memory_window = None
        self.busy = False
        self.state(State.IDLE)
        if settings:
            self.configure(memory_page=True)

    def configure(self, checked=False, memory_page=False):
        self.cancel()
        self.poll_timer.stop()
        dlg = Settings(self)
        if memory_page:
            dlg.nav.setCurrentItem(dlg.nav.findItems("Memory", Qt.MatchExactly)[0])
        self.account_ready.connect(dlg.show_account)
        self.check_account()
        accepted = dlg.exec()
        self.account_ready.disconnect(dlg.show_account)
        if accepted and dlg.action:
            if dlg.action in ("Connect Codex", "Switch Codex"):
                if not self.isVisible():
                    self.toggle()
                self.recheck = True
                self.start("", connection=dlg.action)
            elif dlg.action == "Sign in":
                self.start("Sign in", (dlg.email.text(), dlg.password.text()))
            elif dlg.action == "Sign out":
                self.cloud.close()
                self.state(State.IDLE)
            else:
                self.start(dlg.action)
        dlg.deleteLater()
        self.poll_timer.start()

    def apply(self):
        self.cancel()
        self.bind()
        self.poll_timer.start(self.s.value("interval", 180, int) * 1000)
        if not self.s.value("memory", False, bool) or self.s.value("url", "") != getattr(
            self.cloud, "url", ""
        ):
            self.cloud.close()
        self.history.clear()
        self.summary_turns.clear()
        self.update_wake()
        self.pet.apply(self.through.isChecked())
        self.configure_ai()
        self.model_picker.refresh()
        self.portraits()
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"
        ) as reg:
            if self.s.value("startup", False, bool):
                cmd = (
                    f'"{sys.executable}"'
                    if getattr(sys, "frozen", False)
                    else f'"{Path(sys.executable).with_name("pythonw.exe")}" "{Path(__file__).resolve().parents[1] / "launch.py"}"'
                )
                winreg.SetValueEx(reg, "Ronnie", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(reg, "Ronnie")
                except FileNotFoundError:
                    pass
        self.state(State.IDLE)
        self.check_account()

    def clear(self):
        self.cancel()
        self.log.clear()
        self.log.hide()
        self.welcome.show()
        self.entry.clear()
        self.history.clear()
        self.summary_turns.clear()

    def poll(self):
        if self.busy or self.gate.paused or not self.s.value("monitor", False, bool):
            return
        if self.gate.allows("Gmail read"):
            self.start("_poll")

    def state(self, state):
        self.current = state
        self.pet.change(State.SLEEP if self.sleep.isChecked() else state)
        service = self.s.value("provider", "Offline")
        if service == codex.SERVICE:
            known = (self.account or {}).get("state")
            service = {
                "connected": "ChatGPT connected",
                "signed_out": "ChatGPT · sign in needed",
                "unavailable": "ChatGPT unavailable",
            }.get(known, "ChatGPT")
        elif service == "Offline":
            service = "Offline mode"
        parts = [
            "Paused" if self.gate.paused else "Ready" if state == State.IDLE else state.value,
            service,
        ]
        if self.cloud.connected():
            parts.append("Memory on")
        color = "#fb923c" if self.gate.paused else STATUS_COLORS.get(state, "#facc15")
        self.label.setText(
            f'<span style="color:{color}">●</span>&nbsp; '
            + html.escape("  ·  ".join(parts)).replace("  ", "&nbsp; ")
        )
        if self.voice_chat and state != State.LISTEN:
            self.clock.stop()
            self.listening.setText("Voice chat   ·   Microphone off   ·   " + state.value)
        if state == State.LISTEN and self.dictating and not self.release.is_set():
            self.began = time.monotonic()
            self.clock.start()
            self.elapsed()
        if (
            state == State.THINK
            and self.dictating
            and self.clock.isActive()
            and not self.voice_chat
        ):
            self.end_recording()

    def write(self, who, text):
        self.welcome.hide()
        self.log.show()
        body = html.escape(str(text)).replace("\n", "<br>")
        c = self.log.textCursor()
        c.movePosition(QTextCursor.End)

        def block(markup, align, top, bottom, spacing=100):
            fmt = QTextBlockFormat()
            fmt.setAlignment(align)
            fmt.setTopMargin(top)
            fmt.setBottomMargin(bottom)
            fmt.setLineHeight(spacing, 1)  # 1 = proportional height
            if self.log.document().isEmpty():
                c.setBlockFormat(fmt)
            else:
                c.insertBlock(fmt, QTextCharFormat())
            c.insertHtml(markup)

        if who in ("Status", "Gmail"):
            color = "#fca5a5" if who == "Status" else "#7cc4ff"
            block(
                f'<span style="color:{color};font-size:9pt">{html.escape(who)} · {body}</span>',
                Qt.AlignHCenter,
                8,
                8,
            )
        else:
            mine = who == "You"
            align = Qt.AlignRight if mine else Qt.AlignLeft
            name_color = "#8e8e99" if mine else "#facc15"
            text_color = "#d4d4d8" if mine else "#f4f4f5"
            block(
                f'<span style="font-size:8.5pt;font-weight:600;color:{name_color}">'
                f"{html.escape(who)}</span>",
                align,
                12,
                2,
            )
            block(f'<span style="color:{text_color}">{body}</span>', align, 0, 4, 118)
        self.log.setTextCursor(c)
        self.log.ensureCursorVisible()

    def ask(self, req, done, result):
        if done.is_set():
            return
        from app.ui.consent import Consent

        self.state(State.ASK)
        box = Consent(req, self.clip_window or getattr(self, "memory_window", None) or self)
        self.dialog = box
        approved = box.exec() == Consent.Accepted and box.choice is not None
        result.append(approved)
        if approved and box.choice != "once" and req.grantable:
            self.gate.grant(req.category, box.choice)
            result.append(box.choice)
        if result[0] and req.target and not done.is_set():
            import win32gui
            import win32process

            try:
                h = win32gui.GetForegroundWindow()
                t = req.target
                if (
                    h != t.hwnd
                    and win32process.GetWindowThreadProcessId(h)[1] == os.getpid()
                    and win32process.GetWindowThreadProcessId(t.hwnd)[1] == t.pid
                    and win32gui.GetWindowRect(t.hwnd) == t.rect
                ):
                    win32gui.SetForegroundWindow(t.hwnd)
            except Exception:
                result[0] = False
        self.dialog = None
        box.deleteLater()
        done.set()
        self.state(State.WORK if self.busy else State.IDLE)

    def portraits(self):
        hat = self.s.value("hat", True, bool)
        self.avatar.setPixmap(portrait(42, "glad", hat))
        self.art.setPixmap(portrait(112, "glad", hat))

    def showEvent(self, event):
        self.pet.stay = True  # don't wander away from the open chat
        super().showEvent(event)

    def revoke(self):
        self.gate.revoke_temporary()
        self.pet.say("Done. “This session” and 24-hour permissions will ask again.", seconds=5)

    def configure_ai(self):
        """Hand the model choices from Settings to the ChatGPT client."""
        codex.configure(
            chat_model=self.s.value("codexChatModel", "gpt-6.2-sol"),
            task_model=self.s.value("codexModel", "gpt-6.1-terra"),
            fast=self.s.value("codexFast", True, bool),
            effort=self.s.value("codexEffort", "low"),
        )

    def warm_ai(self):
        """Start the selected AI in the background while the user is still talking, so the
        first answer doesn't wait for Codex to start or for Ollama to load the model."""
        provider = self.s.value("provider", "Offline")
        if provider == codex.SERVICE:
            codex.WARM.prewarm()
        elif provider == "Ollama":
            from app.providers.ai import ollama_warm

            model = self.s.value("ollama_model", "")
            last_model, started = getattr(self, "_last_warm", (None, 0))
            if last_model == model and time.monotonic() - started < 90:
                return
            self._last_warm = (model, time.monotonic())
            QThreadPool.globalInstance().start(lambda: ollama_warm(model))

    def cancel(self):
        if self.clip_window:
            self.clip_window.reject()
        if getattr(self, "memory_window", None):
            self.memory_window.reject()
        self.stop.set()
        if hasattr(self, "mark"):
            self.mark.close()
        self.release.set()
        if self.dialog:
            self.dialog.reject()
        self.finish()

    def watch_esc(self):
        """Esc cancels what Ronnie is doing. It isn't a global hotkey, so Esc keeps working in
        other apps; it only acts while Ronnie is busy. In live mode one Esc stops the current
        answer or action and Ronnie keeps listening; two quick presses end live mode."""
        import ctypes
        from app import agent_mode

        down = bool(ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)
        pressed = down and not self.esc_down
        self.esc_down = down
        if not pressed or not self.busy:
            return
        if time.monotonic() - agent_mode.SYNTHETIC["esc"] < 0.8:
            return  # the agent pressed Esc as one of its steps
        now = time.monotonic()
        double = now - self.esc_last < 0.8
        self.esc_last = now
        if getattr(self, "live_on", False):
            if double:
                self.cancel()
                self.pet.say("Live mode ended.", seconds=3)
            elif self.current != State.LISTEN:
                self.live_turn.set()
                self.pet.say("Stopped. Still listening — Esc twice to end.", seconds=4)
            return
        self.cancel()
        self.pet.say("Cancelled.", seconds=3)

    def toggle_live(self):
        """The live shortcut: start live mode, or end it if it's running."""
        if getattr(self, "live_on", False) and self.busy:
            self.cancel()
            self.pet.say("Live mode ended.", seconds=3)
            return
        self.start_live()

    def start_live(self):
        """Tap "Live", the tray item, or say "start live mode"."""
        self.pending_live = False
        if self.s.value("mute", False, bool):
            self.pet.say("Voice is off. Enable it before starting Live.")
            return
        if self.busy:
            self.pet.say("Finish or cancel the current task first.")
            return
        self.release = threading.Event()
        self.pet.show()
        self.start(None, live=True)

    def finish(self):
        if getattr(self, "pending_live", False):
            QTimer.singleShot(400, self.start_live)
        self.live_on = False
        self.stop_button.setText("Cancel")
        self.commanding = False
        self.busy = False
        self.dictating = False
        self.voice_chat = False
        self.clock.stop()
        self.listening.hide()
        self.talk.setChecked(False)
        self.talk.setEnabled(True)
        self.talk.setText("●   Talk" if self.s.value("handsfree", True, bool) else "●   Mic off")
        self.stop_button.hide()
        self.entry.setReadOnly(False)
        for b in (
            self.screen_button,
            self.tasks_button,
            self.help_button,
            self.speak_button,
            self.live_button,
        ):
            b.setEnabled(True)
        self.preview.hide()
        self.send.setEnabled(True)
        self.state(State.IDLE)

    def elapsed(self):
        seconds = int(time.monotonic() - self.began)
        if self.voice_chat:
            self.listening.setText(
                f"●   Listening    0:{seconds:02d}     ·     Pause to get a reply"
            )
            return
        self.listening.setText(
            f"●   Listening    0:{seconds:02d}  /  0:30     ·     Tap Mic on to finish"
        )

    def end_recording(self):
        self.release.set()
        self.clock.stop()
        self.talk.setChecked(False)
        self.talk.setEnabled(False)
        self.talk.setText("●   Mic off")
        self.listening.setText("Transcribing on this device…")

    def hideEvent(self, event):
        self.pet.stay = False
        if self.dictating:
            self.cancel()
        super().hideEvent(event)

    def record(self, checked):
        if not checked:
            if self.voice_chat:
                self.cancel()
            elif self.dictating:
                self.end_recording()
            return
        if self.s.value("mute", False, bool) or self.gate.paused:
            self.talk.setChecked(False)
            self.pet.say("Microphone muted or actions paused.")
            return
        if self.busy:
            self.cancel()
        self.dictating = True
        self.voice_chat = self.s.value("handsfree", True, bool)
        self.release = threading.Event()
        self.talk.setChecked(True)
        self.talk.setText("■   End talk" if self.voice_chat else "●   Mic on")
        self.listening.setText("Starting microphone…")
        self.listening.show()
        self.entry.setReadOnly(True)
        self.start(None)

    def quick(self, text):
        if not self.busy:
            self.write("You", text)
            self.start(text)

    def submit(self):
        text = self.entry.text().strip()
        if sensitive(text):
            self.entry.clear()
            self.error(Notice(WARNING))
            return
        if text.casefold() in ("cancel", "stop"):
            self.cancel()
            self.choices = ()
        elif (
            text
            and self.choices
            and not self.busy
            and (tasks.pick(text, self.choices) or tasks.is_cancel(text))
        ):
            chosen = None if tasks.is_cancel(text) else tasks.pick(text, self.choices)
            self.choices = ()
            self.choice_other = None
            self.entry.clear()
            self.write("You", text)
            if chosen:
                self.start(chosen.command or chosen.title, direct=True)
            else:
                self.write("Ronnie", "Okay, cancelled.")
        elif text and not self.busy:
            other = self.choice_other if self.choices else None
            self.choices = ()
            self.choice_other = None
            self.entry.clear()
            self.write("You", text)
            if (
                other
                and tasks.patterns(tasks.clean(text), tasks.Ctx({}, self.gate, self.stop)) is None
            ):
                text = other.format(tasks.clean(text))  # a song name that wasn't on the list
            self.start(text, direct=True)

    def start(
        self,
        text,
        credentials=None,
        connection=None,
        direct=False,
        command=False,
        first=None,
        live=False,
    ):
        if self.gate.paused:
            self.pet.say("Actions paused. Resume in the tray menu.")
            return
        self.live_on = live
        self.busy = True
        self.stop_button.show()
        for b in (
            self.screen_button,
            self.tasks_button,
            self.help_button,
            self.speak_button,
            self.live_button,
        ):
            b.setEnabled(False)
        self.send.setEnabled(False)
        self.stop = stop = threading.Event()
        QTimer.singleShot(
            31 * 60000 if live else 600000 if self.voice_chat else 180000 if command else 120000,
            lambda: self.cancel() if self.stop is stop and self.busy else None,
        )
        release = self.release
        cfg = {
            k: self.s.value(k, d, type(d))
            for k, d in dict(
                speech=True,
                provider="Offline",
                model="gpt-4.1-mini",
                style="",
                mic="Default",
                language="Auto",
                voice="Default",
                output="Default",
                speed=0,
                tts="Piper",
                recognizer="Balanced",
                speaker="Default",
            ).items()
        }
        cfg.update(
            {
                k: self.s.value(k, d, type(d))
                for k, d in dict(
                    memory=False,
                    semantic=False,
                    days=90,
                    url="",
                    publishable="",
                    memory_context=False,
                    memory_mode="Explicit only",
                ).items()
            }
        )
        if cfg["provider"] == "Ollama":
            cfg["model"] = self.s.value("ollama_model", "")
        cfg.update(
            cloud=self.cloud,
            folder=self.folder,
            todos=self.todos,
            previous=self.selection_target
            if text and ("screen" in text.lower() or "स्क्रीन" in text)
            else None,
        )
        cfg.update(
            gmail=self.gmail,
            client=self.s.value("client", ""),
            quiet=quiet(
                time.localtime().tm_hour,
                self.s.value("quietStart", 22, int),
                self.s.value("quietEnd", 8, int),
            ),
        )
        history = list(self.history)
        cfg["summary_turns"] = list(self.summary_turns)
        self.state(State.THINK)

        def post(k, v=None):
            if not stop.is_set():
                self.events.emit(stop, k, v)

        def status(s):
            post("state", s)

        cfg["post"] = post
        cfg["emergency"] = self.hotkey.ok
        cfg["wa"] = self.s.value("wa", False, bool)
        cfg["direct_codex"] = direct
        cfg["handsfree"] = self.voice_chat
        cfg["routines"] = self.s.value("routines", tasks.DEFAULT_ROUTINES)
        cfg["codex_model"] = self.s.value("codexModel", "gpt-6.1-terra")
        cfg["live_turn"] = self.live_turn
        cfg["remote"] = self.remote_ready.emit
        if cfg["provider"] != "Ollama" or command or live or text is None:
            self.warm_ai()

        def work():
            try:
                if connection:
                    post(
                        "reply",
                        (
                            "",
                            agent.Private(
                                asyncio.run(codex.login(stop, connection == "Switch Codex"))
                            ),
                        ),
                    )
                elif live:
                    from app import live as live_mode

                    ended = live_mode.run(cfg, self.gate, stop, release, post, status)
                    post("hint", ended)
                elif command:
                    self.gate.check(
                        "Microphone", "Listen for one voice command", stop, pressed=True
                    )
                    heard = dict(cfg, handsfree=True)
                    pending = [first] if first else []

                    def listen():
                        if pending:
                            return pending.pop()
                        release.clear()
                        return voice.listen(heard, release, stop, status).strip()

                    def speak(words):
                        if cfg["speech"] and words and not stop.is_set():
                            voice.speak(words, cfg, stop, status)

                    tasks.converse(
                        tasks.Ctx(cfg, self.gate, stop, self.folder),
                        listen,
                        speak,
                        post,
                        lambda words: agent.run(
                            words,
                            cfg,
                            history,
                            stop,
                            self.gate,
                            lambda s: post("stream", s),
                            status,
                        ),
                    )
                elif text == "_poll":
                    self.gate.check("Gmail read", "Check inbox metadata", stop)
                    notice = self.gmail.poll(cfg["client"], stop)
                    if notice and not cfg["quiet"]:
                        post("notice", notice)
                        if cfg["speech"]:
                            voice.speak(notice, cfg, stop, status)
                elif credentials is not None:
                    if not cfg["memory"]:
                        raise Notice("Enable memory to sign in.")
                    post(
                        "reply",
                        ("", self.cloud.login(cfg["url"], cfg["publishable"], *credentials, stop)),
                    )
                elif text is None and cfg["handsfree"]:
                    dialogue.talk(cfg, history, stop, release, self.gate, post, status)
                elif text is None:
                    self.gate.check(
                        "Microphone",
                        "Start listening locally now? Tap Mic on again to finish, or Cancel to discard. Recording stops after 30 seconds.",
                        stop,
                    )
                    words = voice.listen(cfg, release, stop, status)
                    protect(words)
                    post("words", words)
                else:
                    reply = agent.run(
                        text, cfg, history, stop, self.gate, lambda s: post("stream", s), status
                    )
                    post("reply", (text, reply))
                    if (
                        cfg["speech"]
                        and reply
                        and not stop.is_set()
                        and not isinstance(reply, agent.Private)
                    ):
                        voice.speak(reply, cfg, stop, status)
            except Exception as e:
                post("error", e)
            finally:
                post("done")

        QThreadPool.globalInstance().start(work)

    def react(self, reply, worked):
        """A small emotion that matches how the request went."""
        said = reply.casefold()
        if said.startswith(("sorry", "i couldn't", "i can't", "i didn't", "couldn't", "stopped")):
            self.pet.emote("sad", 2.2)
        elif said.startswith(("okay, i won't", "okay, i didn't")):
            self.pet.emote("worried", 1.6)
        elif worked or said.startswith(("done", "i wrote", "i made", "i opened", "i searched")):
            self.pet.emote("proud", 2.4)

    def error(self, e):
        msg = (
            "Permission denied or request cancelled."
            if isinstance(e, PermissionError)
            else str(e)
            if isinstance(e, Notice)
            else type(e).__name__ + " · Check devices, provider and connection."
        )
        self.write("Status", msg)
        self.pet.say(msg)
        self.state(State.ERROR)

    def handle(self, token, k, v):
        if token is not self.stop or token.is_set():
            return
        if k == "state":
            self.state(State(v))
        elif k == "heard":
            self.write("You", v)
        elif k == "live":
            self.live_on = bool(v)
            if v:
                self.stop_button.setText("End live")
                self.listening.setText(
                    "◉  Live  ·  Ronnie can see your screen  ·  say “stop” to end"
                )
                self.listening.show()
                self.pet.say("Live mode on. I can see your screen.", seconds=4)
            else:
                self.stop_button.setText("Cancel")
                self.listening.hide()
        elif k == "stream" and not sensitive(v):
            self.preview.setText(v[-240:])
            self.preview.show()
        elif k == "hint":
            self.pet.say(v)
        elif k == "memory_status":
            self.write("Memory", v)
        elif k == "choices":
            self.write("Ronnie", v)
            self.pet.say(v, limit=400, seconds=25)
            self.state(State.CHOOSE)
        elif k == "catalog":
            self.write("Ronnie", v)
            if not self.isVisible():
                self.toggle()
            self.pet.say(
                "Here's everything I can do. The full list is in the chat. What should I do?",
                seconds=12,
            )
        elif k == "copy":
            QApplication.clipboard().setText(v)
        elif k == "suggest" and not self.entry.text() and not sensitive(v):
            self.entry.setText(v)
            self.entry.selectAll()
        elif k == "highlight":
            from app.automation.windows import require
            import win32gui

            try:
                target, (x, y, r, b) = v
                require(target, token)
                self.mark = QWidget(
                    None,
                    Qt.Tool
                    | Qt.WindowTransparentForInput
                    | Qt.FramelessWindowHint
                    | Qt.WindowStaysOnTopHint
                    | Qt.WindowDoesNotAcceptFocus,
                )
                self.mark.setAttribute(Qt.WA_TranslucentBackground)
                frame = QLabel(self.mark)
                frame.setStyleSheet("border:3px solid #facc15;background:transparent")
                self.mark.show()
                win32gui.SetWindowPos(
                    int(self.mark.winId()), -1, x - 4, y - 4, r - x + 8, b - y + 8, 16
                )
                frame.setGeometry(self.mark.rect())
                QTimer.singleShot(3500, self.mark.close)
            except Exception as e:
                self.error(e)
        elif k == "notice":
            self.state(State.NOTICE)
            self.pet.say(v)
            self.write("Gmail", v)
        elif k == "words":
            if v:
                self.entry.setText((self.entry.text() + " " + v).strip())
            self.pet.say(
                "Review and send your transcript." if v else "I didn’t hear speech. Try again."
            )
        elif k == "reply":
            text, reply = v
            self.write("Ronnie", reply)
            self.preview.hide()
            self.pet.say(
                "Private result in chat." if isinstance(reply, agent.Private) else reply,
                limit=400 if isinstance(reply, tasks.Choices) else 158,
            )
            worked = self.current == State.WORK
            self.state(State.HAPPY)
            self.react(str(reply), worked)
            if isinstance(reply, tasks.Choices):
                self.choices = reply.options
                self.choice_other = reply.other
                self.state(State.CHOOSE)
            if isinstance(reply, (agent.Chat, agent.Personalized)):
                self.summary_turns = (self.summary_turns + [dict(role="user", content=text)])[-4:]
            if isinstance(reply, agent.Chat):
                self.history = (
                    self.history
                    + [dict(role="user", content=text), dict(role="assistant", content=reply)]
                )[-8:]
        elif k == "error":
            self.error(v)
        elif k == "done":
            self.finish()
            if self.recheck:
                self.recheck = False
                self.check_account()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Ronnie QA" if "--smoke" in sys.argv else "Ronnie")
    app.setWindowIcon(
        QIcon(str(Path(__file__).resolve().parents[1] / "assets/character/ronnie.png"))
    )
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    try:
        app.setStyleSheet(STYLE + arrows(folder))
    except Exception:
        app.setStyleSheet(STYLE)
    lock = QLockFile(str(folder / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, "Ronnie", "Already running. Use the Ronnie tray icon.")
        return 0
    settings = QSettings(str(folder / "settings.ini"), QSettings.IniFormat)
    if not settings.value("codexConfigured", False, bool):
        if settings.value("provider", "OpenAI") in ("Offline", "OpenAI"):
            settings.setValue("provider", codex.SERVICE)
        settings.setValue("codexConfigured", True)
        settings.sync()
    for category in ("Laptop control", "Launch app"):
        if not settings.contains("permission/" + category):
            settings.setValue("permission/" + category, "Always")
    ui = Panel(settings, folder)
    app.aboutToQuit.connect(ui.cancel)
    key = settings.value("commandKey", "Ctrl+Shift+Space")
    ui.pet.say(
        "Hi, I’m Ronnie! Click me to chat"
        + ("." if key == "Off" else f", or press {key} and tell me what to do.")
    )
    if "--smoke" not in sys.argv:
        QTimer.singleShot(1500, ui.check_account)
        QTimer.singleShot(1600, ui.warm_ai)
        if ui.wake_allowed or ui.stop_allowed:
            QTimer.singleShot(
                2300,
                lambda: QThreadPool.globalInstance().start(
                    lambda: voice.warm_recognizer(ui.wake_recognizer)
                ),
            )
        if settings.value("speech", True, bool) and settings.value("tts", "Piper") == "Piper":
            from app.providers.speech import warm_voice

            QTimer.singleShot(4000, lambda: QThreadPool.globalInstance().start(warm_voice))
    if "--smoke" in sys.argv:
        finished = threading.Event()
        poll_done = QTimer(ui)
        poll_done.timeout.connect(lambda: app.quit() if finished.is_set() else None)
        poll_done.start(100)
        ui.toggle()
        from app.ui.timeline import Timeline

        preview = Timeline(ui)
        preview.stop.set()
        preview.show()
        app.processEvents()
        memory_ready = preview.isVisible() and ui.memory_button.isVisible()
        preview.reject()
        ui.entry.setText("A fictional draft for the packaged UI check.")
        ui.entry.selectAll()
        ui.clip_button.click()
        clip = ui.clip_window
        app.processEvents()
        assert clip.isVisible() and clip.preview.toPlainText() == ui.entry.text()
        clip.reject()
        ui.entry.clear()
        ui_ready = (
            memory_ready and ui.pet.isVisible() and ui.isVisible() and not ui.windowIcon().isNull()
        )

        def check_package():
            import traceback

            try:
                assert ui_ready
                import importlib
                from app.automation.windows import session

                session(importlib.import_module, "pywinauto")

                for name in [
                    "pyautogui",
                    "google_auth_oauthlib.flow",
                    "sounddevice",
                    "faster_whisper",
                ]:
                    importlib.import_module(name)
                session(voice.devices)
                from faster_whisper import WhisperModel
                import numpy as np

                model = WhisperModel(
                    str(
                        Path(sys.executable).parent
                        / (
                            "models/base"
                            if (Path(sys.executable).parent / "models/base/model.bin").exists()
                            else "models/tiny"
                        )
                    ),
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=2,
                )
                parts, _ = model.transcribe(
                    np.zeros(32000, dtype="float32"), language="en", vad_filter=True
                )
                list(parts)
                from app.providers.speech import chunks

                for phrase in ("Hello there.", "नमस्ते।"):
                    assert sum(len(samples) for _, samples in chunks(phrase)) > 1000
                result = "UI, Clipboard assistant, Memory timeline, devices, integrations, Whisper, VAD, Piper English + Hindi OK"
                if "--check-gpu" in sys.argv:
                    from app.providers import speech

                    rate, pcm = next(chunks("Hello Ronnie. What time is it?"))
                    audio = (
                        np.interp(
                            np.arange(0, len(pcm), rate / 16000), np.arange(len(pcm)), pcm
                        ).astype("float32")
                        / 32768
                    )
                    voice.transcribe(
                        audio, dict(language="English", recognizer="Balanced"), threading.Event()
                    )
                    result += " Whisper=" + voice._model.model.device
                    for p in (speech.root / "models/voices").glob("*.onnx"):
                        result += (
                            " " + p.stem + "=" + speech.load_voice(p).session.get_providers()[0]
                        )
                if "--check-codex" in sys.argv:

                    async def probe():
                        async with codex.connect(threading.Event()) as server:
                            return (await server.account())["planType"]

                    result += " · ChatGPT via Codex · " + asyncio.run(probe())
            except Exception:
                result = traceback.format_exc()
            (folder / "smoke.log").write_text(result, encoding="utf8")
            finished.set()

        QTimer.singleShot(1000, lambda: QThreadPool.globalInstance().start(check_package))
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
