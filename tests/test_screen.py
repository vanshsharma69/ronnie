import threading
import pytest
from app.automation import windows
from app.providers.ai import Notice


def test_ambiguous():
    a = windows.Element("Save", "Button", (0, 0, 10, 10), "a")
    assert windows.find([a], "save").center == (5, 5)
    with pytest.raises(Notice):
        windows.find([a, a], "save")
    with pytest.raises(Notice):
        windows.find([a], "sav")


def test_focus_loss(monkeypatch):
    monkeypatch.setattr(windows, "current", lambda: 2)
    with pytest.raises(Notice):
        windows.require(1, threading.Event())
