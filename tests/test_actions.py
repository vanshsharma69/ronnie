import pytest
import threading
from app.automation.control import move, launch
from app.automation import control
from app.providers.ai import Notice
from app.integrations.whatsapp import draft
from unittest.mock import Mock


def test_no_shell():
    with pytest.raises(Notice):
        launch("cmd.exe", None, None)


def test_override(monkeypatch):
    monkeypatch.setattr(control, "guard", lambda *_: None)
    m = Mock()
    m.position.side_effect = [(10, 10), (12, 13)]
    with pytest.raises(Notice):
        move(None, (20, 30), threading.Event(), m)
    m.moveTo.assert_not_called()


def test_denied_draft():
    gate = Mock()
    gate.check.side_effect = PermissionError
    post = Mock()
    with pytest.raises(PermissionError):
        draft("Rahul: Hi", {"post": post}, gate, threading.Event())
    post.assert_not_called()


def test_emergency(monkeypatch):
    stop = threading.Event()
    stop.set()
    with pytest.raises(Notice):
        control.guard(None, stop)
