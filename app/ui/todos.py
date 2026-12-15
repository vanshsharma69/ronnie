from datetime import datetime
from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QCheckBox,
    QDateTimeEdit,
    QPushButton,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
)
from app.providers.ai import Notice


class TodoWindow(QDialog):
    def __init__(self, parent, store):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Ronnie · To-dos")
        self.resize(470, 570)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(10)
        self.setStyleSheet("""
            QListWidget, QPlainTextEdit, QDateTimeEdit {background:#1c1c21;border:1px solid #2e2e35;border-radius:9px;padding:6px}
            QListWidget::item {padding:9px;border-radius:6px}
            QListWidget::item:selected {background:#39301e;color:#fde047}
        """)
        layout.addWidget(QLabel("To-dos", objectName="pageTitle"))
        layout.addWidget(
            QLabel(
                "Keep Ronnie running in the tray for reminders.", wordWrap=True, objectName="hint"
            )
        )
        self.items = QListWidget()
        layout.addWidget(self.items, 1)
        self.items.currentRowChanged.connect(self.select)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        for label, fn in [("New", self.reset), ("Complete", self.toggle), ("Delete", self.remove)]:
            b = QPushButton(label)
            b.clicked.connect(fn)
            actions.addWidget(b)
            if label == "Complete":
                self.complete = b
            elif label == "Delete":
                self.delete = b
        self.title = QLineEdit(placeholderText="Task name")
        self.note = QPlainTextEdit(placeholderText="Optional note")
        self.note.setMaximumHeight(80)
        layout.addWidget(self.title)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.remind = QCheckBox("Remind me")
        self.when = QDateTimeEdit(calendarPopup=True)
        self.when.setDisplayFormat("dd MMM yyyy · hh:mm AP")
        self.remind.toggled.connect(self.when.setEnabled)
        row.addWidget(self.remind)
        row.addWidget(self.when, 1)
        self.submit = QPushButton(objectName="accent")
        self.submit.clicked.connect(self.save)
        layout.addWidget(self.submit)
        self.reset()

    def reset(self):
        self.items.clear()
        self.items.setWordWrap(True)
        self.rows = self.store.rows()
        for r in self.rows:
            due = datetime.fromisoformat(r["due"]) if r["due"] else None
            label = "Done" if r["done"] else "Overdue" if due and due < datetime.now() else "Open"
            stamp = due.strftime(" · %d %b %Y, %I:%M %p") if due else ""
            item = QListWidgetItem(f"{r['title']}\n{label}{stamp}")
            item.setToolTip(r["note"])
            self.items.addItem(item)
        if not self.rows:
            placeholder = QListWidgetItem("No tasks yet. Add your first task below.")
            placeholder.setFlags(Qt.NoItemFlags)
            self.items.addItem(placeholder)
        self.select(-1)
        self.title.setFocus()

    def select(self, index):
        r = self.rows[index] if 0 <= index < len(self.rows) else None
        self.key = r["id"] if r else None
        self.title.setText(r["title"] if r else "")
        self.note.setPlainText(r["note"] if r else "")
        self.complete.setText("Reopen" if r and r["done"] else "Complete")
        self.complete.setEnabled(bool(r))
        self.delete.setEnabled(bool(r))
        self.submit.setText("Save changes" if r else "Add task")
        due = r["due"] if r else None
        self.remind.setChecked(bool(due))
        self.when.setEnabled(bool(due))
        self.when.setDateTime(
            QDateTime.fromString(due, Qt.ISODate)
            if due
            else QDateTime.currentDateTime().addSecs(3600)
        )

    def toggle(self):
        self.store.toggle(self.key)
        self.reset()

    def remove(self):
        if (
            QMessageBox.question(self, "To-dos", "Delete this task and its reminder?")
            == QMessageBox.Yes
        ):
            self.store.delete(self.key)
            self.reset()

    def save(self):
        due = (
            self.when.dateTime().toPython().replace(second=0, microsecond=0)
            if self.remind.isChecked()
            else None
        )
        try:
            if due and due <= datetime.now():
                raise Notice("Choose a future time or turn off the reminder.")
            self.store.save(self.title.text(), self.note.toPlainText(), due, self.key)
        except (Notice, PermissionError) as exc:
            QMessageBox.warning(self, "To-dos", str(exc))
            return
        self.reset()
