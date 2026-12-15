"""User-invoked clipboard assistant. Embedded in the chat window."""

import threading
import time

from PySide6.QtCore import Qt, Signal, QThreadPool, QTimer, QSignalBlocker
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QSizePolicy,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QHBoxLayout,
    QVBoxLayout,
    QGridLayout,
    QComboBox,
    QMessageBox,
)

from app import clipboard as service
from app.providers.ai import Notice


def button(text, slot, style=""):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoDefault(False)
    b.clicked.connect(slot)
    if style:
        b.setObjectName(style)
    return b


def line(parent, *widgets):
    row = QHBoxLayout()
    row.setSpacing(6)
    for item in widgets:
        if item is None:
            row.addStretch()
        else:
            row.addWidget(item)
    parent.addLayout(row)
    return row


def field(name):
    w = QPlainTextEdit(readOnly=True)
    w.setAccessibleName(name)
    w.setMinimumHeight(50)
    return w


class Assistant(QWidget):
    update_ready = Signal(object, str, str)

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.setStyleSheet("""
        QPlainTextEdit {font:10pt "Segoe UI";padding:6px;color:#eeeef1;background:#1b1b21;border:1px solid #303038}
        QPushButton {padding:5px 6px;font-size:9pt}
        QPushButton#task {background:#202026;border-radius:7px;border:1px solid #313139}
        QPushButton#task:hover,QPushButton#task:focus {background:#332e21;border-color:#d4a72b;color:#fde68a}
        QPushButton:disabled {color:#797982}
        QLabel#service {color:#fcd34d;background:#30291b;border-radius:8px;padding:5px 9px}
        """)
        self.stop = None
        self.timeout = QTimer(self, singleShot=True)
        self.timeout.timeout.connect(self.cancel)
        self.parts = []
        self.last = None
        self.to_chat = ""
        self.draft = None
        self.update_ready.connect(self.receive)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)
        self.badge = QLabel(panel.s.value("provider", "Offline"), objectName="service")
        self.badge.setTextFormat(Qt.PlainText)
        self.pages = QComboBox()
        self.pages.setAccessibleName("Excerpt")
        self.pages.currentIndexChanged.connect(self.page)
        line(root, QLabel("Clipboard", objectName="title"), self.pages, None, self.badge)
        self.controls = QWidget()
        controls = QVBoxLayout(self.controls)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(7)
        self.read = button("Paste", self.paste)
        self.select = button("Read selected text", self.read_selection)
        self.select.setToolTip(service.SELECTION_HINT)
        self.copy_input = button("Copy", self.copy_text)
        self.write = button("Write", self.write_text)
        line(controls, self.write, self.copy_input, self.read, None, self.select)
        self.preview = field("Text to process")
        self.preview.setReadOnly(False)
        self.preview.setFixedHeight(82)
        self.preview.setPlaceholderText("Write or paste text here…")
        self.preview.textChanged.connect(self.edited)
        controls.addWidget(self.preview)
        self.action_area = QWidget()
        tasks = QVBoxLayout(self.action_area)
        tasks.setContentsMargins(0, 0, 0, 0)
        grid = QGridLayout()
        grid.setSpacing(5)
        tasks.addLayout(grid)
        self.actions = {}
        for i, name in enumerate(list(service.ACTIONS)[:12]):
            b = button(name, lambda checked=False, n=name: self.run(n), "task")
            b.setToolTip(service.ACTIONS[name])
            self.actions[name] = b
            grid.addWidget(b, i // 4, i % 4)
        self.custom = QComboBox()
        self.custom.addItems(["Ask", "Translate"])
        self.custom.setAccessibleName("Custom action")
        self.detail = QLineEdit(placeholderText="Ask about this excerpt…")
        self.detail.setMaxLength(300)
        self.custom.currentIndexChanged.connect(self.change_mode)
        self.detail.returnPressed.connect(self.custom_run)
        line(tasks, self.custom, self.detail, button("Go", self.custom_run, "accent")).setStretch(
            1, 1
        )
        controls.addWidget(self.action_area)
        root.addWidget(self.controls)
        self.status = QLabel("Ready", wordWrap=True, objectName="hint")
        self.status.setTextFormat(Qt.PlainText)
        self.cancel_btn = button("Cancel", self.cancel)
        self.cancel_btn.hide()
        line(root, self.status, None, self.cancel_btn).setStretch(0, 1)
        self.output = field("Result")
        self.output.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.output.setPlaceholderText("Choose an action to see the result here.")
        root.addWidget(self.output, 1)
        self.again = button("Regenerate", self.regenerate)
        self.chat = button("Open in chat", self.open_chat)
        self.copy = button("Copy result", self.copy_result, "accent")
        self.replace = button("Replace draft", self.replace_draft)
        self.replace.hide()
        line(root, self.replace, None, self.again, self.chat, self.copy)
        self.clear_result()
        if not self.local_selection():
            self.read_clipboard()

    def reject(self):
        self.panel.close_clipboard()

    def local_selection(self):
        entry = self.panel.entry
        cursor = self.panel.log.textCursor()
        if entry.hasSelectedText():
            self.draft = (entry.text(), entry.selectionStart(), entry.selectedText())
            self.load(entry.selectedText(), "Ronnie draft")
        elif cursor.hasSelection():
            self.draft = None
            self.load(cursor.selection().toPlainText(), "Chat")
        else:
            return False
        return True

    def write_text(self):
        self.preview.setFocus()
        self.preview.selectAll()

    def copy_text(self):
        cursor = self.preview.textCursor()
        text = cursor.selection().toPlainText() if cursor.hasSelection() else self.preview.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status.setText("Text copied.")

    def paste(self):
        text = QApplication.clipboard().text()
        try:
            service.excerpts(text)
        except Notice as exc:
            self.status.setText(str(exc))
            return
        if not self.preview.toPlainText() or (self.source == "Clipboard" and "".join(self.parts) == text):
            self.read_clipboard()
        else:
            self.preview.insertPlainText(text)
        self.preview.setFocus()

    def edited(self):
        text = self.preview.toPlainText()
        self.last = None
        self.clear_result()
        self.source = "Edited"
        if self.parts:
            self.parts[self.pages.currentIndex()] = text
        else:
            self.parts = [text]
            with QSignalBlocker(self.pages):
                self.pages.addItem("Part 1 of 1")
        self.action_area.setEnabled(False)
        try:
            service.excerpts("".join(self.parts))
            if len(text) > service.LIMIT:
                raise Notice("Shorten this part to 3,200 characters.")
            self.action_area.setEnabled(bool(text.strip()))
            self.status.setText(f"{len(text):,} / 3,200 characters")
        except Notice as exc:
            self.status.setText(str(exc))

    def change_mode(self, index):
        self.detail.clear()
        self.detail.setPlaceholderText(
            "Language, e.g. Spanish" if index else "Ask about this excerpt…"
        )

    def clear_result(self):
        self.output.clear()
        self.copy.setEnabled(False)
        self.chat.setEnabled(False)
        self.again.setEnabled(False)
        self.replace.hide()

    def read_clipboard(self):
        self.draft = None
        self.load(QApplication.clipboard().text(), "Clipboard")

    def load(self, text, source):
        self.last = None
        self.clear_result()
        with QSignalBlocker(self.preview):
            self.preview.clear()
        self.detail.clear()
        self.parts = []
        self.pages.clear()
        self.pages.hide()
        self.action_area.setEnabled(False)
        self.source = source
        try:
            self.parts = service.excerpts(text)
        except Notice as exc:
            self.status.setText(str(exc))
            return
        self.pages.addItems([f"Part {i + 1} of {len(self.parts)}" for i in range(len(self.parts))])
        self.pages.setVisible(len(self.parts) > 1)
        self.page(0)

    def page(self, index):
        if index < 0 or not self.parts:
            return
        self.clear_result()
        self.last = None
        part = self.parts[index]
        with QSignalBlocker(self.preview):
            self.preview.setPlainText(part)
        self.status.setText(
            f"{self.source} · {len(part):,} characters · Only the displayed excerpt will be processed."
        )
        self.action_area.setEnabled(True)

    def read_selection(self):
        cursor = self.preview.textCursor()
        if cursor.hasSelection():
            self.draft = None
            self.load(cursor.selection().toPlainText(), "Selection")
            return
        if self.draft and self.panel.entry.text() == self.draft[0]:
            self.load(self.draft[2], "Ronnie draft")
            return
        target = self.panel.selection_target
        if not target or target.title not in service.SELECTION_APPS:
            if not self.local_selection():
                self.status.setText(service.SELECTION_HINT)
            return
        gate = self.panel.gate
        self.start(
            f"Reading selection in {target.title}…",
            lambda stop, emit: service.read_selection(gate, stop, target),
            "selection",
        )

    def custom_run(self):
        self.run(self.custom.currentText(), self.detail.text())

    def regenerate(self):
        if self.last:
            self.run(*self.last)

    def run(self, action, detail=""):
        if self.stop or not self.parts:
            return
        text = self.parts[self.pages.currentIndex()]
        self.last = (action, detail)
        picker = self.panel.model_picker
        cfg = dict(provider=picker.provider, model=picker.box.currentText().strip())
        gate = self.panel.gate
        self.start(
            action + " · Working…",
            lambda stop, emit: service.transform(action, text, detail, cfg, gate, stop, emit),
            "result",
        )

    def start(self, message, fn, kind):
        if self.stop or self.panel.gate.paused:
            return
        self.clear_result()
        self.stop = token = threading.Event()
        self.status.setText(message)
        self.pages.setEnabled(False)
        self.panel.model_picker.setEnabled(False)
        self.controls.setEnabled(False)
        self.cancel_btn.show()
        self.start_time = time.monotonic()

        def post(event, value):
            if not token.is_set():
                self.update_ready.emit(token, event, value)

        def work():
            try:
                value = fn(token, lambda v: post("stream", v))
                post(kind, value)
            except PermissionError:
                post("error", "Permission declined or cancelled.")
            except Notice as exc:
                post("error", str(exc))
            except Exception:
                post("error", "Request failed. Check the selected service and retry.")

        QThreadPool.globalInstance().start(work)
        self.timeout.start(120000)

    def idle(self):
        self.timeout.stop()
        self.stop = None
        self.pages.setEnabled(True)
        self.panel.model_picker.setEnabled(True)
        self.controls.setEnabled(True)
        self.cancel_btn.hide()
        self.again.setEnabled(bool(self.last))

    def cancel(self, *_):
        if self.stop:
            self.stop.set()
            self.output.clear()
            self.idle()
            self.status.setText("Cancelled.")

    def receive(self, token, kind, value):
        if self.stop is not token or token.is_set():
            return
        if kind == "stream":
            self.output.setPlainText(value)
            self.output.moveCursor(QTextCursor.End)
            return
        self.idle()
        if kind == "error":
            self.output.clear()
            self.status.setText(value)
        elif kind == "selection":
            self.draft = None
            self.load(value, "Selection")
        else:
            self.output.setPlainText(value)
            self.output.moveCursor(QTextCursor.Start)
            self.status.setText(f"{self.last[0]} · {time.monotonic() - self.start_time:.1f} s")
            self.copy.setEnabled(True)
            self.chat.setEnabled(True)
            self.replace.setVisible(bool(self.draft and len(self.parts) == 1 and "\n" not in value))
        self.panel.raise_()
        self.panel.activateWindow()

    def copy_result(self):
        QApplication.clipboard().setText(self.output.toPlainText())
        self.status.setText("Result copied.")

    def open_chat(self):
        self.to_chat = self.output.toPlainText()
        self.reject()

    def replace_draft(self):
        entry = self.panel.entry
        value = self.output.toPlainText()
        if not self.draft or not value:
            return
        original, start, selection = self.draft
        if (
            len((original + value).encode("utf-16-le")) - len(selection.encode("utf-16-le"))
            > 2 * entry.maxLength()
        ):
            self.status.setText("Too long for a chat draft. Use Copy result.")
            return
        if (
            QMessageBox.question(
                self, "Replace selection?", "Replace the selected text in Ronnie’s unsent draft?"
            )
            != QMessageBox.Yes
        ):
            return
        if (
            self.panel.gate.paused
            or entry.text() != original
            or (entry.hasSelectedText() and (
                entry.selectionStart() != start or entry.selectedText() != selection
            ))
        ):
            self.status.setText("Draft selection changed. No text replaced.")
            return
        entry.setSelection(start, len(selection.encode("utf-16-le")) // 2)
        entry.insert(value)
        self.reject()
