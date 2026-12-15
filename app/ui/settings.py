from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QFormLayout,
    QCheckBox,
    QComboBox,
    QSpinBox,
    QLineEdit,
    QListWidget,
    QStackedWidget,
    QHBoxLayout,
    QMessageBox,
    QVBoxLayout,
    QPushButton,
    QWidget,
    QScrollArea,
    QLabel,
)
from app.permissions import CATEGORIES, MODES
from app.providers import voice
from app.providers.ai import secret
from app.providers.codex import SERVICE


class Settings(QDialog):
    found = Signal(object)  # ChatGPT models read in the background
    listed = Signal(object)  # Ollama models

    def __init__(self, ui):
        super().__init__(ui)
        self.ui = ui
        self.setWindowTitle("Ronnie · Settings")
        self.resize(720, 560)
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 16)
        box.setSpacing(12)
        content = QHBoxLayout()
        content.setSpacing(16)
        self.nav = QListWidget(objectName="nav")
        self.nav.setFixedWidth(150)
        self.nav.setCursor(Qt.PointingHandCursor)
        self.tabs = QStackedWidget()
        self.nav.currentRowChanged.connect(self.tabs.setCurrentIndex)
        content.addWidget(self.nav)
        content.addWidget(self.tabs, 1)
        box.addLayout(content, 1)
        self.fields = {}
        self.page("Intelligence", "Choose which AI answers you.")
        self.provider = self.add("provider", "Service", [SERVICE, "Offline", "Ollama", "OpenAI"])
        self.card = QFrame(objectName="card")
        card = QVBoxLayout(self.card)
        card.setContentsMargins(14, 12, 14, 12)
        card.setSpacing(6)
        top = QHBoxLayout()
        self.dot = QLabel()
        self.dot.setTextFormat(Qt.RichText)
        self.card_title = QLabel(objectName="cardTitle")
        top.addWidget(self.dot)
        top.addWidget(self.card_title)
        top.addStretch()
        card.addLayout(top)
        self.card_detail = QLabel(objectName="hint", wordWrap=True)
        card.addWidget(self.card_detail)
        actions = QHBoxLayout()
        self.connect = QPushButton("Sign in with ChatGPT", objectName="accent")
        self.connect.clicked.connect(lambda: self.perform("Connect Codex"))
        self.switch = QPushButton("Use another account", objectName="subtle")
        self.switch.clicked.connect(self.switch_account)
        self.recheck = QPushButton("Check again", objectName="subtle")
        self.recheck.clicked.connect(self.check_again)
        for b in (self.connect, self.switch, self.recheck):
            b.setCursor(Qt.PointingHandCursor)
            actions.addWidget(b)
        actions.addStretch()
        card.addLayout(actions)
        self.form.addRow(self.card)
        self.show_account(self.ui.account)
        from app.ui.model_picker import cached_models
        self.models = cached_models(self.ui.s)
        self.chat_model = self.model_box("codexChatModel", "Chat model", "gpt-6.2-sol")
        self.codex_model = self.model_box("codexModel", "Live && tasks model", "gpt-6.1-terra")
        self.codex_hint = QLabel(objectName="hint", wordWrap=True)
        self.form.addRow(self.codex_hint)
        self.fast = self.add("codexFast", "Fast mode", True)
        self.fast.setText("Priority processing (1.5–2× faster)")
        self.effort = self.add("codexEffort", "Thinking", ["low", "medium", "high"])
        self.speed_hint = QLabel(
            "Fastest: GPT-6.1 Terra or GPT-6.2 Sol, Fast mode on, Thinking low. On this laptop "
            "that answers in about 2 seconds. Fast mode on some models uses more of your plan's "
            "limits; the list below the models says which.",
            objectName="hint",
            wordWrap=True,
        )
        self.form.addRow(self.speed_hint)
        refresh_row = QHBoxLayout()
        self.refresh = QPushButton("Refresh model list", objectName="subtle")
        self.refresh.setCursor(Qt.PointingHandCursor)
        self.refresh.clicked.connect(self.load_models)
        refresh_row.addWidget(self.refresh)
        refresh_row.addStretch()
        self.refresh_row = QWidget()
        self.refresh_row.setLayout(refresh_row)
        self.form.addRow(self.refresh_row)
        for combo in (self.chat_model, self.codex_model):
            combo.currentIndexChanged.connect(self.describe_models)
        self.describe_models()
        self.model = self.add("model", "Model", "gpt-4.1-mini")
        self.ollama_model = QComboBox(editable=True)
        saved = self.ui.s.value("ollama_model", "")
        self.ollama_model.addItem(saved)
        self.ollama_model.setCurrentText(saved)
        self.ollama_model.lineEdit().setPlaceholderText("Blank uses the first installed model")
        self.form.addRow("Ollama model", self.ollama_model)
        self.fields["ollama_model"] = (lambda: self.ollama_model.currentText().strip(), True)
        self.listed.connect(self.show_ollama_models)
        self.found.connect(self.show_models)
        self.ollama_hint = QLabel(
            "Free and private: runs on this laptop. Install Ollama from ollama.com, then run "
            "“ollama pull llama3.2”. Say “switch to Ollama” or “switch to ChatGPT” any time.",
            objectName="hint",
            wordWrap=True,
        )
        self.form.addRow(self.ollama_hint)
        self.key = QLineEdit(echoMode=QLineEdit.Password)
        self.key.setPlaceholderText("Blank keeps existing key")
        self.form.addRow("OpenAI API key", self.key)
        self.forget = self.add("forget", "Remove API key", False, False)
        self.warning = QLabel(
            "API usage is billed separately. Ronnie asks before sending.", wordWrap=True
        )
        self.form.addRow(self.warning)
        self.add("style", "Response style", "Friendly and clear")
        self.ai_form = self.form
        self.provider.currentTextChanged.connect(self.change_service)
        self.change_service(self.provider.currentText())
        self.page("Appearance", "How Ronnie looks and behaves on your desktop.")
        self.add("top", "Always on top", True)
        self.add("size", "Character size", (84, 300, 148))
        self.add("fps", "Active frames / second", (10, 60, 30))
        self.add("hat", "Santa cap", True)
        self.add("walk", "Walk around when idle", True)
        self.note(
            "When he's idle Ronnie strolls along, gets bored, plays peekaboo and sometimes hides "
            "at the screen edge and peeks back. He stays put while the chat is open or he's busy. "
            "Hover over him to wake him; pet him by brushing the pointer back and forth."
        )
        self.add("startup", "Start with Windows", False)
        self.page("Voice", "Speech recognition and spoken replies.")
        from app.emergency import COMMAND_KEYS

        self.add("commandKey", "Voice command shortcut", list(COMMAND_KEYS))
        self.note(
            "Press the shortcut anywhere, then say a task such as “volume up”, “open downloads” or "
            "“what can you do”. If Ronnie isn't sure, he shows numbered choices: just say 1, 2 or 3."
        )
        from app.emergency import LIVE_KEYS

        self.add("liveKey", "Live mode shortcut", list(LIVE_KEYS))
        self.note(
            "Starts live mode from anywhere; press it again to end. In live mode say “switch to "
            "Ollama” or “switch to ChatGPT” any time, “pause” to stop Ronnie looking for a moment, "
            "and “stop” to finish."
        )
        self.add("handsfree", "Conversation mode", True)
        self.note(
            "Talk listens for pauses, sends recognized chat to your selected AI and speaks back. Turn this off for two-tap dictation."
        )
        self.add("tts", "Speech engine", ["Piper", "Windows"])
        self.add("speech", "Speak replies", True)
        self.add("mute", "Mute microphone", False)
        self.add("wake", "Wake word “Ronnie”", False)
        self.note(
            "Keeps the microphone open while Ronnie is idle. Say “Ronnie” or “Hey Ronnie”, then "
            "your task, or say it in one go: “Ronnie, volume up”. Sound is checked on this device "
            "and never saved. Off while muted, paused or busy."
        )
        self.add("voice_stop", "Stop by voice", False)
        self.note(
            "While Ronnie is working or talking, say “stop”, “cancel this”, “abort”, “close this”, "
            "“ruko” or “bas karo” to cancel. Only these short phrases count, so Ronnie's own voice "
            "won't stop him."
        )
        self.add("language", "Recognition", ["Auto", "Hindi", "English"])
        self.add("recognizer", "Whisper", ["Balanced", "Accurate", "Fast"])
        self.note(
            "Balanced prefers Small, Accurate prefers Medium, Fast uses Tiny. Missing models fall back to smaller installed versions. Select Hindi for Hindi-heavy conversations."
        )
        self.add("speed", "Speech rate", (-8, 8, 0))
        try:
            import sounddevice as sd

            speakers = [
                f"{i} · {d['name']}"
                for i, d in enumerate(sd.query_devices())
                if d["max_output_channels"]
            ]
        except Exception:
            speakers = []
        self.add("speaker", "Piper output", ["Default"] + speakers)
        try:
            inputs, voices, outputs = voice.devices()
        except Exception:
            inputs, voices, outputs = [], [], []
        for k, label, opts in [
            ("mic", "Microphone", inputs),
            ("voice", "Windows voice", voices),
            ("output", "Windows output", outputs),
        ]:
            self.add(k, label, ["Default"] + opts)
        self.note(
            "Whisper transcribes locally. Piper selects Hindi for Devanagari and English for Latin text. Stop ends the voice session."
        )
        self.page("Clipboard", "Transform copied text with the selected AI service.")
        from app.emergency import CLIP_KEYS
        self.add("clipKey", "Assistant shortcut", list(CLIP_KEYS))
        self.note(
            "Copy text, then press the shortcut or use Clipboard assistant in the tray. "
            "Highlight text first, then choose Read selected text and approve the read. "
            "The assistant keeps no clipboard history. External requests always ask first."
        )
        self.page("Tasks", "Routines run several tasks with one phrase.")
        from PySide6.QtWidgets import QPlainTextEdit
        from app import tasks

        self.note(
            "One routine per line: name, a colon, then tasks separated by semicolons. "
            "Say the name (for example “start work”) to run it. Any task from “what can you do” works as a step."
        )
        routines = QPlainTextEdit(self.ui.s.value("routines", tasks.DEFAULT_ROUTINES))
        routines.setMinimumHeight(160)
        self.form.addRow(routines)
        self.fields["routines"] = (routines.toPlainText, True)
        self.note(
            "Example:  start work: open visual studio code; open brave; set volume to 30; break reminders on"
        )
        self.permissions_page()
        self.extra()
        self.nav.setCurrentRow(0)
        footer = QHBoxLayout()
        footer.addStretch()
        cancel = QPushButton("Cancel", objectName="subtle")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save", objectName="accent")
        save.setDefault(True)
        save.clicked.connect(self.commit)
        for b in (cancel, save):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumWidth(96)
            footer.addWidget(b)
        box.addLayout(footer)

    def permissions_page(self):
        from app.permissions import ALWAYS, ASK, CAREFUL, DAY, INFO, SESSION

        self.page("Permissions", "What Ronnie may do without asking you each time.")
        self.add("hotkey", "Emergency stop · Ctrl + Shift +", ["F8", "F9", "F10"])
        self.note(
            "This session: until Ronnie quits.  24 hours: for a day from when you choose it.  "
            "Always: until you change it here. You can also choose these in any permission "
            "prompt. Payment, password and OTP details are never typed or read out, and "
            "PowerShell commands that delete or change system settings always ask."
        )
        quick = QHBoxLayout()
        quick.setSpacing(6)
        quick.addWidget(QLabel("Set all:", objectName="hint"))
        self.permission_boxes = {}
        for text, mode in (
            ("Ask", ASK), ("This session", SESSION), ("24 hours", DAY), ("Always", ALWAYS)
        ):
            b = QPushButton(text, objectName="chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=mode: self.set_all(m))
            quick.addWidget(b)
        quick.addStretch()
        self.form.addRow(quick)
        gate = self.ui.gate
        for c in CATEGORIES:
            row = QHBoxLayout()
            row.setSpacing(10)
            names = QVBoxLayout()
            names.setSpacing(0)
            names.addWidget(QLabel(c + ("  ⚠" if c in CAREFUL else ""), objectName="cardTitle"))
            names.addWidget(QLabel(INFO.get(c, ""), objectName="hint", wordWrap=True))
            row.addLayout(names, 1)
            status = QLabel(gate.describe(c), objectName="hint")
            row.addWidget(status)
            box = QComboBox()
            box.addItems(MODES)
            box.setCurrentText(gate.mode(c))
            box.setMinimumWidth(150)
            row.addWidget(box)
            self.form.addRow(row)
            self.permission_boxes[c] = box

    def set_all(self, mode):
        for c, box in self.permission_boxes.items():
            if box.currentText() != "Deny" or mode == "Ask every time":
                box.setCurrentText(mode)

    def extra(self):
        self.action = ""
        self.page("Memory", "Optional cloud memory stored in your own Supabase project.")
        self.note(
            "Connected for this session."
            if self.ui.cloud.connected()
            else "Not signed in. Memory commands work after you sign in below."
        )
        self.add("memory", "Enable cloud memory", False)
        from app.memory import MODES
        self.add("memory_mode","Save memories",MODES)
        self.add("memory_context","Use relevant memories in chat",False)
        self.note("Automatic facts saves simple study and reply preferences from chat. Review Memory permissions to control prompts. Sharing saved facts with external AI always asks.")
        self.add("semantic", "Local Ollama embeddings", False)
        self.add("days", "Keep new entries (days)", (1, 3650, 90))
        self.add("url", "Supabase URL", "")
        self.add("publishable", "Publishable key", "")
        self.email = QLineEdit()
        self.password = QLineEdit(echoMode=QLineEdit.Password)
        self.form.addRow("Email", self.email)
        self.form.addRow("Password", self.password)
        self.buttons(["Sign in", "Sign out"])
        self.note(
            "Sign in also saves settings. Use Memory in chat to search and manage saved entries."
        )
        self.page("Gmail", "Read-only inbox summaries and alerts.")
        self.add("gmail_watch", "Alert me about new mail in Brave", False)
        self.note(
            "No setup needed: keep Gmail open in a Brave tab (it can be in the background). Ronnie "
            "checks the tab's unread count every 30 seconds and alerts you when it rises. Click "
            "the alert, or say “open Gmail”, “read my emails” or “any new emails”."
        )
        self.add("client", "Desktop client JSON (advanced)", "")
        self.add("monitor", "Monitor inbox", False)
        self.add("interval", "Poll interval (seconds)", (60, 3600, 180))
        self.add("quietStart", "Quiet from (hour)", (0, 23, 22))
        self.add("quietEnd", "Until (hour)", (0, 23, 8))
        self.note(
            "Set Gmail read to This session, 24 hours or Always to enable background polling. The first poll sets a baseline."
        )
        self.buttons(["Connect Gmail", "Disconnect Gmail"])
        self.page("Activity", "The last 100 permission decisions and actions.")
        from PySide6.QtWidgets import QPlainTextEdit

        view = QPlainTextEdit(readOnly=True)
        if self.ui.gate.path.exists():
            view.setPlainText(
                "\n".join(self.ui.gate.path.read_text(encoding="utf8").splitlines()[-100:])
            )
        self.form.addRow(view)
        self.page("WhatsApp", "Draft handoff. You always paste and send yourself.")
        self.add("wa", "Enable draft handoff", False)
        self.note(
            "Use open WhatsApp and search WhatsApp Rahul. Verify contact and number yourself. Use draft Rahul: Hello to approve copying. Paste and send manually. To summarize, paste selected text after whatsapp summary."
        )

    def show_account(self, result):
        """Reflect the real ChatGPT sign-in instead of always offering a login."""
        state = (result or {}).get("state")
        color, title, detail = {
            "connected": (
                "#4ade80",
                "ChatGPT connected",
                " · ".join(
                    x
                    for x in (
                        (result or {}).get("email"),
                        ((result or {}).get("plan") or "") + " plan"
                        if (result or {}).get("plan")
                        else "",
                    )
                    if x
                )
                + "\nUses your Codex sign-in from VS Code. No API key needed.",
            ),
            "signed_out": (
                "#fb923c",
                "Not signed in",
                "Sign in with your ChatGPT account. Ronnie uses the official Codex sign-in, so no API key is needed.",
            ),
            "unavailable": (
                "#f87171",
                "ChatGPT unavailable",
                (result or {}).get("message", "Codex could not be reached."),
            ),
        }.get(state, ("#71717a", "Checking ChatGPT connection…", "This takes a few seconds."))
        self.dot.setText(f'<span style="color:{color};font-size:13pt">●</span>')
        self.card_title.setText(title)
        self.card_detail.setText(detail.strip())
        self.connect.setVisible(state in ("signed_out", "unavailable"))
        self.switch.setVisible(state == "connected")
        self.recheck.setVisible(state is not None)

    def check_again(self):
        self.show_account(None)
        self.ui.check_account(True)

    def buttons(self, labels):
        row = QHBoxLayout()
        for label in labels:
            b = QPushButton(label)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, k=label: self.perform(k))
            row.addWidget(b)
        row.addStretch()
        self.form.addRow(row)

    # ChatGPT models --------------------------------------------------------------
    def model_box(self, key, label, default):
        box = QComboBox()
        self.form.addRow(label, box)
        self.fill_models(box, self.ui.s.value(key, default))
        self.fields[key] = (lambda: box.currentData() or "Default", True)
        return box

    def fill_models(self, box, chosen):
        box.blockSignals(True)
        box.clear()
        box.addItem("Account default", "Default")
        for m in self.models:
            box.addItem(m["name"] + ("  ·  default" if m.get("default") else ""), m["id"])
        at = box.findData(chosen)
        if at < 0 and chosen and chosen != "Default":
            box.addItem(chosen, chosen)
            at = box.count() - 1
        box.setCurrentIndex(max(0, at))
        box.blockSignals(False)

    def describe_models(self, *_):
        info = {m["id"]: m for m in self.models}
        lines = []
        for title, box in (("Chat", self.chat_model), ("Live & tasks", self.codex_model)):
            m = info.get(box.currentData())
            if m and m.get("description"):
                fast = f" Fast mode: {m['fast']}." if m.get("fast") else ""
                lines.append(f"{title}: {m['description']}{fast}")
        lines.append(
            "Chat answers your questions and voice chat. Live & tasks sees your screen and "
            "plans clicks and typing."
        )
        self.codex_hint.setText("\n".join(lines))

    def load_models(self):
        """Ask Codex which models this account can use (in the background)."""
        from PySide6.QtCore import QThreadPool
        from app.providers import codex

        self.refresh.setEnabled(False)
        self.refresh.setText("Checking your account's models…")

        def work():
            try:
                result = codex.models()
            except Exception as e:
                result = str(e) or type(e).__name__
            try:
                self.found.emit(result)
            except RuntimeError:
                pass  # Settings was closed meanwhile

        QThreadPool.globalInstance().start(work)

    def show_models(self, models):
        import json

        self.refresh.setEnabled(True)
        if isinstance(models, str) or not models:
            self.refresh.setText("Couldn't read the model list. Try again")
            return
        self.refresh.setText(f"Refresh model list  ·  {len(models)} models")
        self.models = models
        self.ui.s.setValue("codexModels", json.dumps(models))
        for box in (self.chat_model, self.codex_model):
            self.fill_models(box, box.currentData())
        self.describe_models()

    def load_ollama_models(self):
        from PySide6.QtCore import QThreadPool

        def work():
            import asyncio
            from app.providers.ai import ollama_models

            try:
                names = asyncio.run(ollama_models())
            except Exception:
                names = []
            try:
                self.listed.emit(names)
            except RuntimeError:
                pass  # Settings was closed meanwhile

        QThreadPool.globalInstance().start(work)

    def show_ollama_models(self, names):
        current = self.ollama_model.currentText()
        self.ollama_model.clear()
        self.ollama_model.addItem("")
        self.ollama_model.addItems(names)
        self.ollama_model.setCurrentText(current)
        self.ollama_model.setToolTip(
            "Installed: " + ", ".join(names) if names else "Ollama isn't running or has no models."
        )

    def change_service(self, service):
        self.ai_form.setRowVisible(self.card, service == SERVICE)
        for widget in (
            self.chat_model, self.codex_model, self.codex_hint, self.fast, self.effort,
            self.speed_hint, self.refresh_row,
        ):
            self.ai_form.setRowVisible(widget, service == SERVICE)
        if service == SERVICE and self.ui.account is None:
            self.ui.check_account(True)
        if service == SERVICE and not getattr(self, "asked_models", False):
            self.asked_models = True
            self.load_models()
        if service == "Ollama" and not getattr(self, "asked_ollama", False):
            self.asked_ollama = True
            self.load_ollama_models()
        self.ai_form.setRowVisible(self.model, service == "OpenAI")
        for widget in (self.ollama_model, self.ollama_hint):
            self.ai_form.setRowVisible(widget, service == "Ollama")
        for widget in (self.key, self.forget, self.warning):
            self.ai_form.setRowVisible(widget, service == "OpenAI")

    def switch_account(self):
        if (
            QMessageBox.question(
                self,
                "Switch ChatGPT account",
                "This opens the official sign-in page. Changing the shared Codex account can also affect VS Code. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self.perform("Switch Codex")

    def perform(self, label):
        self.action = label
        self.commit()

    def page(self, title, subtitle=""):
        pane = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(pane)
        self.nav.addItem(title)
        self.tabs.addWidget(scroll)
        self.form = QFormLayout(pane)
        self.form.setContentsMargins(4, 0, 10, 8)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.form.setHorizontalSpacing(18)
        self.form.setVerticalSpacing(12)
        self.form.addRow(QLabel(title, objectName="pageTitle"))
        if subtitle:
            self.form.addRow(QLabel(subtitle, objectName="hint", wordWrap=True))

    def note(self, text):
        self.form.addRow(QLabel(text, objectName="hint", wordWrap=True))

    def add(self, k, label, d, persist=True):
        s = self.ui.s
        if isinstance(d, list):
            w = QComboBox()
            w.addItems(d)
            w.setCurrentText(s.value(k, d[0]))
            read = w.currentText
        elif isinstance(d, tuple):
            w = QSpinBox()
            w.setRange(*d[:2])
            w.setValue(s.value(k, d[2], int))
            read = w.value
        elif isinstance(d, bool):
            w = QCheckBox()
            w.setChecked(s.value(k, d, bool))
            read = w.isChecked
        else:
            w = QLineEdit(s.value(k, d))
            read = w.text
        self.form.addRow(label, w)
        self.fields[k] = (read, persist)
        return w

    def commit(self):
        try:
            from app.privacy import protect
            key = self.fields["clipKey"][0]()
            if key != "Off" and key == self.fields["commandKey"][0]():
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(self, "Shortcut in use", "Choose different Clipboard and Voice shortcuts.")
                return

            protect(self.fields["style"][0]())
            if self.provider.currentText() == "OpenAI" and self.fields["forget"][0]():
                secret("OpenAI", "")
            elif self.provider.currentText() == "OpenAI" and self.key.text():
                secret("OpenAI", self.key.text().strip())
            for k, (read, persist) in self.fields.items():
                if persist:
                    self.ui.s.setValue(k, read())
            for c, box in self.permission_boxes.items():
                if box.currentText() != self.ui.gate.mode(c):
                    self.ui.gate.grant(c, box.currentText())
            self.ui.apply()
            self.accept()
        except Exception as e:
            self.ui.error(e)
            self.reject()
