"""The timeline only keeps the visible page in memory."""

import datetime as dt
import threading

from PySide6.QtCore import Qt, Signal, QThreadPool, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QDialogButtonBox,
    QCheckBox,
    QWidget,
)
from app.memory import Store, group, CATEGORIES, DATES, PAGE, unsafe
from app.providers.ai import Notice


def combo(items, label):
    box = QComboBox()
    box.setAccessibleName(label)
    box.addItems(items)
    return box


def line(parent):
    layout = QHBoxLayout()
    parent.addLayout(layout)
    return layout


def button(row, text, callback, primary=False):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(callback)
    row.addWidget(b)
    return b


class Timeline(QDialog):
    result = Signal(object, str)

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.stop = threading.Event()
        self.finished.connect(lambda _: self.stop.set())
        self.settings_requested = False
        self.offset = 0
        self.result.connect(self.loaded)
        self.setWindowTitle("Ronnie · Memory")
        self.resize(710, 570)
        self.setStyleSheet("""
        QDialog {background:#111115;color:#fafafa}
        QLabel {color:#e4e4e7}
        QLabel#muted {color:#b0b0bb}
        QListWidget {background:#111115;border:0;outline:none}
        QListWidget::item {background:#202026;color:#f4f4f5;padding:10px;border-radius:8px;margin:2px;border:1px solid #303038}
        QListWidget::item:selected {background:#312b1d;border:1px solid #eab940}
        QListWidget::item:disabled {background:transparent;color:#fcd34d;border:0;padding:4px}
        QPushButton#primary {background:#facc15;color:#18181b}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)
        head = line(root)
        head.addWidget(QLabel("Memory", objectName="title"))
        head.addStretch()
        button(head, "Settings", self.settings)
        self.content = QWidget()
        root.addWidget(self.content, 1)
        body = QVBoxLayout(self.content)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)
        search = line(body)
        self.query = QLineEdit(placeholderText="Search saved memories…")
        self.query.setClearButtonEnabled(True)
        self.query.returnPressed.connect(self.refresh)
        search.addWidget(self.query, 1)
        button(search, "Refresh", self.refresh)
        self.add = button(search, "+ Add memory", lambda: self.editor(None), True)
        filters = line(body)
        self.view = combo(["Recent", "Pinned", "Archived"], "View")
        self.category = combo(["All categories", *CATEGORIES], "Category")
        self.date = combo(["All dates", *DATES], "Date")
        for box in (self.view, self.category, self.date):
            filters.addWidget(box, 1)
            box.currentIndexChanged.connect(self.refresh)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setSpacing(2)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self.selection)
        self.list.itemDoubleClicked.connect(lambda *_: self.editor(self.current()))
        body.addWidget(self.list, 1)
        actions = line(body)
        self.edit = button(actions, "Edit", lambda: self.editor(self.current()))
        self.pin = button(actions, "Pin", lambda: self.change("pinned"))
        self.archive = button(actions, "Archive", lambda: self.change("archived"))
        self.delete = button(actions, "Delete", self.remove)
        actions.addStretch()
        self.prev = button(actions, "Previous", lambda: self.page(-PAGE))
        self.next = button(actions, "Next", lambda: self.page(PAGE))
        foot = line(root)
        self.status = QLabel(objectName="muted", wordWrap=True)
        self.status.setTextFormat(Qt.PlainText)
        foot.addWidget(self.status, 1)
        button(foot, "Close", self.reject)
        self.selection()
        QTimer.singleShot(0, self.refresh)

    def settings(self):
        self.settings_requested = True
        self.accept()

    def page(self, delta):
        self.offset = max(0, self.offset + delta)
        self.load()

    def refresh(self, *_):
        self.offset = 0
        self.load()

    def current(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def selection(self, *_):
        row = self.current()
        p = row["payload"] if row else {}
        for b in (self.edit, self.pin, self.archive, self.delete):
            b.setEnabled(bool(row))
        self.pin.setText("Unpin" if p.get("pinned") else "Pin")
        self.archive.setText("Restore" if p.get("archived") else "Archive")

    def load(self, action=None, detail="Read your memory timeline"):
        if self.stop.is_set() or not self.content.isEnabled():
            return
        s = self.panel.s
        cfg = dict(
            memory=s.value("memory", False, bool),
            cloud=self.panel.cloud,
            days=s.value("days", 90, int),
            semantic=s.value("semantic", False, bool),
        )
        connected = cfg["memory"] and cfg["cloud"].connected()
        self.add.setEnabled(connected)
        self.prev.setEnabled(False)
        self.next.setEnabled(False)
        if not connected:
            self.list.clear()
            self.status.setText(
                "Disconnected · Open Settings to enable memory and sign in to Supabase."
            )
            return
        self.status.setText("Working…")
        self.content.setEnabled(False)
        args = (
            self.query.text().strip(),
            self.category.currentText() if self.category.currentIndex() else "",
            self.date.currentText() if self.date.currentIndex() else "",
            self.view.currentText(),
            self.offset,
            PAGE + 1,
        )
        gate = self.panel.gate
        stop = self.stop

        def work():
            rows = None
            message = ""
            try:
                store = Store(cfg, gate, stop)
                store.permission(detail)
                if action:
                    message = action(store)
                rows = store.rows(*args)
            except PermissionError:
                message = "Cancelled. Refresh to try again."
            except Notice as e:
                message = (message + " " + str(e)).strip()
            except Exception:
                message = "Unable to confirm changes. Check Supabase and refresh."
            if not stop.is_set():
                self.result.emit(rows, message)

        QThreadPool.globalInstance().start(work)

    def loaded(self, rows, message):
        self.content.setEnabled(True)
        self.list.clear()
        if rows is None:
            self.status.setText(message)
            return
        last = None
        for r in rows[:PAGE]:
            p = r["payload"]
            when = dt.datetime.fromisoformat(r["created_at"]).astimezone()
            section = group(when.date())
            if section != last:
                heading = QListWidgetItem(section, self.list)
                heading.setFlags(Qt.NoItemFlags)
                last = section
            meta = f"{'★  ' if p.get('pinned') else ''}{p.get('category', 'Notes')}   ·   {when:%d %b %Y, %H:%M}   ·   {p.get('source', 'Chat')}"
            item = QListWidgetItem(
                meta + "\n" + p["text"][:240] + ("…" if len(p["text"]) > 240 else ""), self.list
            )
            item.setData(Qt.UserRole, r)
        self.prev.setEnabled(self.offset > 0)
        self.next.setEnabled(len(rows) > PAGE)
        count = (
            f"Page {self.offset // PAGE + 1}  ·  {min(PAGE, len(rows))} shown"
            if rows
            else "No matches. Try another filter or add a memory."
        )
        self.status.setText("Supabase connected  ·  " + count + "  " + message)
        self.selection()

    def remove(self):
        row = self.current()
        if row:
            self.load(lambda store: store.delete([row]), "Review a memory for deletion")

    def change(self, field):
        row = self.current()
        p = row["payload"]
        self.load(
            lambda store: store.save(
                p["text"], p.get("category", "Notes"), row, **{field: not p.get(field)}
            ),
            "Change " + field + " status\n" + p["text"],
        )

    def editor(self, row):
        p = row["payload"] if row else {}
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit memory" if row else "Add memory")
        dlg.resize(470, 300)
        layout = QVBoxLayout(dlg)
        box = combo(CATEGORIES, "Category")
        box.setCurrentText(p.get("category", "Notes"))
        layout.addWidget(box)
        entry = QPlainTextEdit()
        entry.setPlainText(p.get("text", ""))
        entry.setPlaceholderText("What would you like Ronnie to remember?")
        layout.addWidget(entry)
        pin = QCheckBox("Keep pinned")
        pin.setChecked(bool(p.get("pinned")))
        layout.addWidget(pin)
        hint = QLabel("Use up to 2,000 characters. Leave out sensitive details.", wordWrap=True)
        layout.addWidget(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        def validate():
            value = entry.toPlainText()
            buttons.button(QDialogButtonBox.Save).setEnabled(
                len(value) <= 2000 and not unsafe(value)
            )

        entry.textChanged.connect(validate)
        validate()
        if dlg.exec():
            value, category, pinned = entry.toPlainText(), box.currentText(), pin.isChecked()
            self.load(
                lambda store: store.save(value, category, row, "Timeline", pinned=pinned),
                "Save to Supabase\n" + value,
            )
        dlg.deleteLater()
