"""Chat and Clipboard share the active service's model preference."""
import asyncio

from PySide6.QtCore import QSignalBlocker, QThreadPool, Signal
from PySide6.QtWidgets import QWidget, QComboBox, QLabel, QHBoxLayout, QPushButton
from app.providers import ai, codex


def cached_models(settings):
    import json

    try:
        models = json.loads(settings.value("codexModels", "[]") or "[]")
    except ValueError:
        models = []
    if not models:
        from app.providers.codex import FAST_MODELS

        models = [dict(id=m, name=m, description="", fast="") for m in FAST_MODELS if m != "Default"]
    return models


class ModelPicker(QWidget):
    listed = Signal(list)

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("Model"))
        self.box = QComboBox()
        self.box.setAccessibleName("Chat and clipboard model")
        self.box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.box.setMinimumContentsLength(6)
        self.box.activated.connect(self.save)
        self.listed.connect(self.add_local)
        row.addWidget(self.box, 1)
        self.setup = QPushButton("Choose AI service", objectName="chip")
        self.setup.clicked.connect(panel.configure)
        row.addWidget(self.setup, 1)

    def refresh(self):
        settings = self.panel.s
        provider = settings.value("provider", "Offline")
        self.provider = provider
        self.box.setVisible(provider != "Offline")
        self.setup.setVisible(provider == "Offline")
        with QSignalBlocker(self.box):
            self.box.clear()
            self.box.setEditable(provider in ("Ollama", "OpenAI"))
            if provider == codex.SERVICE:
                self.key = "codexChatModel"
                self.box.addItems(["Default"] + [m["id"] for m in cached_models(settings)])
                default = "gpt-6.2-sol"
            elif provider == "Ollama":
                self.key = "ollama_model"
                self.box.addItem("")
                default = ""
                QThreadPool.globalInstance().start(self.load_local)
            elif provider == "OpenAI":
                self.key = "model"
                default = "gpt-4.1-mini"
                self.box.addItems([default, "gpt-4.1", "gpt-4.1-nano"])
            else:
                return
            chosen = settings.value(self.key, default)
            if self.box.findText(chosen) < 0:
                self.box.addItem(chosen)
            self.box.setCurrentText(chosen)
            if self.box.isEditable():
                edit = self.box.lineEdit()
                edit.setPlaceholderText("First installed" if provider == "Ollama" else default)
                edit.editingFinished.connect(self.save)

    def load_local(self):
        try:
            names = asyncio.run(ai.ollama_models())
        except Exception:
            names = []
        self.listed.emit(names)

    def add_local(self, names):
        if self.provider == "Ollama":
            for name in names:
                if self.box.findText(name) < 0:
                    self.box.addItem(name)

    def save(self):
        if self.provider == "Offline":
            return
        value = self.box.currentText().strip()
        if not value and self.provider == "OpenAI":
            value = "gpt-4.1-mini"
            self.box.setCurrentText(value)
        self.panel.s.setValue(self.key, value)
        self.panel.configure_ai()
