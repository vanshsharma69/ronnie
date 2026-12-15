import threading
import pytest
from PySide6.QtCore import QSettings
from app.permissions import Gate, CATEGORIES
from app.agent import run


@pytest.fixture
def gate(tmp_path):
    return Gate(QSettings(str(tmp_path / "test.ini"), QSettings.IniFormat), tmp_path / "audit")


@pytest.mark.parametrize("name", CATEGORIES)
def test_deny(gate, name):
    gate.settings.setValue("permission/" + name, "Deny")
    with pytest.raises(PermissionError):
        gate.check(name, "sensitive payload", threading.Event())
    assert "payload" not in gate.path.read_text()


def test_fresh(gate):
    """Ask every time asks every time; a "This session" left over from an earlier run
    (not granted during this one) asks too."""
    seen = []

    def yes(req, done, result):
        seen.append(req)
        result.append(True)
        done.set()

    gate.prompt.connect(yes)
    gate.settings.setValue("permission/Mouse click", "Ask every time")
    gate.settings.setValue("permission/Microphone", "This session")
    for name in ["Mouse click", "Microphone"]:
        for target in ["a", "b"]:
            gate.check(name, target, threading.Event())
    assert [r.detail for r in seen] == ["a", "b", "a", "b"]


def test_stop(gate):
    stop = threading.Event()
    stop.set()
    with pytest.raises(PermissionError):
        gate.check("Launch app", "Bad", stop)


def test_local(gate):
    assert "Namaste" in run(
        "hello", {"provider": "Offline"}, [], threading.Event(), gate, None, None
    )
