"""The permission prompt: allow once, or remember the answer for a while."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from app.permissions import ALWAYS, ASKING, CAREFUL, DAY, SESSION

STYLE = """
QDialog {background:#131316}
QLabel#head {font:600 12pt "Segoe UI";color:#fafafa}
QLabel#what {color:#a1a1aa;font:9pt "Segoe UI"}
QLabel#remember {color:#8e8e99;font:9pt "Segoe UI"}
QLabel#warn {color:#fca5a5;font:9pt "Segoe UI"}
QLabel#detail {color:#e4e4e7;font:10pt "Segoe UI";background:#1a1a1f;border:1px solid #26262c;
               border-radius:10px;padding:10px}
QPushButton#grant {background:#1c1c21;border:1px solid #2e2e35;border-radius:14px;
                   padding:6px 12px;color:#d4d4d8;font-size:9pt}
QPushButton#grant:hover {border-color:#a68a1f;color:#fde047}
"""


class Consent(QDialog):
    """`choice` after exec(): None (denied), "once", or a mode from permissions.MODES."""

    def __init__(self, request, parent=None, seconds=59):
        super().__init__(parent, Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setWindowTitle("Ronnie · " + request.category)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(430)
        self.choice = None
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 16)
        box.setSpacing(10)
        verb = ASKING.get(request.category, request.category.lower())
        box.addWidget(QLabel(f"Allow Ronnie to {verb}?", objectName="head", wordWrap=True))
        box.addWidget(QLabel("Permission · " + request.category, objectName="what"))
        detail = request.detail.strip()
        if len(detail) < 420 and detail.count("\n") < 9:
            label = QLabel(detail, objectName="detail", wordWrap=True)
            label.setTextFormat(Qt.PlainText)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            box.addWidget(label)
        else:
            view = QPlainTextEdit(detail, readOnly=True)
            view.setMinimumHeight(160)
            box.addWidget(view)
        buttons = QHBoxLayout()
        buttons.addStretch()
        deny = QPushButton("Don't allow", objectName="subtle")
        deny.clicked.connect(self.reject)
        once = QPushButton("Allow once", objectName="accent")
        once.clicked.connect(lambda: self.pick("once"))
        for b in (deny, once):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumWidth(104)
            buttons.addWidget(b)
        if request.grantable:
            line = QFrame(objectName="divider")
            line.setFixedHeight(1)
            box.addWidget(line)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addWidget(QLabel("Don't ask again:", objectName="remember"))
            for text, mode in (("This session", SESSION), ("24 hours", DAY), ("Always", ALWAYS)):
                b = QPushButton(text, objectName="grant")
                b.setCursor(Qt.PointingHandCursor)
                b.setToolTip(
                    {
                        SESSION: "Allowed until Ronnie quits",
                        DAY: "Allowed for the next 24 hours",
                        ALWAYS: "Allowed until you change it in Settings → Permissions",
                    }[mode]
                )
                b.clicked.connect(lambda _=False, m=mode: self.pick(m))
                row.addWidget(b)
            row.addStretch()
            box.addLayout(row)
            if request.category in CAREFUL:
                box.addWidget(
                    QLabel(
                        "Careful: remembering this lets Ronnie do it without asking.",
                        objectName="warn",
                        wordWrap=True,
                    )
                )
        else:
            box.addWidget(
                QLabel(
                    "This one always asks, because it can delete or change things.",
                    objectName="warn",
                    wordWrap=True,
                )
            )
        box.addLayout(buttons)
        deny.setDefault(True)  # Enter never approves by accident
        deny.setFocus()
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.reject)
        self.timer.start(seconds * 1000)

    def pick(self, choice):
        self.choice = choice
        self.accept()
