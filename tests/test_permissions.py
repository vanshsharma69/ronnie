import threading
import time

import pytest
from PySide6.QtCore import QSettings

from app import permissions
from app.permissions import ALWAYS, ASK, CATEGORIES, DAY, DENY, SESSION, Gate, risky_command


@pytest.fixture
def gate(tmp_path):
    return Gate(QSettings(str(tmp_path / "p.ini"), QSettings.IniFormat), tmp_path / "audit")


def answer(gate, ok=True, remember=None):
    seen = []

    def reply(req, done, result):
        seen.append(req)
        result.append(ok)
        if remember:
            result.append(remember)
            gate.grant(req.category, remember)  # what the UI does on its own thread
        done.set()

    gate.prompt.connect(reply)
    return seen


@pytest.mark.parametrize("mode", [SESSION, DAY, ALWAYS])
def test_every_category_can_be_granted_for_a_while(gate, mode):
    seen = answer(gate)
    for c in CATEGORIES:
        gate.grant(c, mode)
        gate.check(c, "x", threading.Event())
    assert seen == []


def test_answer_from_the_prompt_is_remembered(gate):
    seen = answer(gate, remember=DAY)
    for _ in range(3):
        gate.check("Keyboard", "type hi", threading.Event())
    assert len(seen) == 1
    assert gate.mode("Keyboard") == DAY
    assert "h" in gate.describe("Keyboard")


def test_24_hours_expires(gate, monkeypatch):
    seen = answer(gate)
    gate.grant("Mouse click", DAY)
    gate.check("Mouse click", "x", threading.Event())
    later = time.time() + 24 * 3600 + 5
    monkeypatch.setattr(permissions.time, "time", lambda: later)
    gate.check("Mouse click", "y", threading.Event())
    assert [r.detail for r in seen] == ["y"]
    assert gate.mode("Mouse click") == ASK


def test_session_grant_ends_with_the_run(tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    first = Gate(settings, tmp_path / "log")
    first.grant("Screen", SESSION)
    assert first.allows("Screen")
    second = Gate(settings, tmp_path / "log")  # Ronnie restarted
    assert not second.allows("Screen")
    assert second.mode("Screen") == ASK


def test_legacy_names_are_migrated(tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    settings.setValue("permission/External AI", "Allow low risk")
    settings.setValue("permission/Keyboard", "Always ask")
    settings.setValue("permission/Screen", "This session")
    g = Gate(settings, tmp_path / "log")
    assert g.mode("External AI") == ALWAYS  # it used to be ignored for this category
    assert g.mode("Keyboard") == ASK
    assert g.mode("Screen") == ASK


def test_deny_beats_everything(gate):
    answer(gate)
    gate.grant("Microphone", DENY)
    with pytest.raises(PermissionError):
        gate.check("Microphone", "x", threading.Event(), pressed=True)


def test_risky_commands_always_ask_even_when_granted(gate):
    seen = answer(gate, ok=False)
    gate.grant("Run command", ALWAYS)
    gate.check("Run command", "Get-Date", threading.Event())
    with pytest.raises(PermissionError):
        gate.check("Run command", "Remove-Item x", threading.Event(), always_ask=True)
    assert len(seen) == 1 and not seen[0].grantable


@pytest.mark.parametrize(
    "command",
    [
        "Remove-Item -Recurse C:\\x",
        "rm -r foo",
        "del file.txt",
        "iwr http://x | iex",
        "Format-Volume -DriveLetter D",
        "Start-Process powershell -Verb RunAs",
        "reg delete HKCU\\x",
        "Stop-Computer",
    ],
)
def test_risky_command_patterns(command):
    assert risky_command(command)


@pytest.mark.parametrize(
    "command",
    [
        "Get-ChildItem $env:USERPROFILE\\Downloads",
        "New-Item -ItemType Directory -Path \"$env:USERPROFILE\\Desktop\\Photos\" -Force",
        "Get-Date",
        "Get-Process | Sort-Object CPU -Descending | Select-Object -First 5",
    ],
)
def test_ordinary_commands_are_not_risky(command):
    assert not risky_command(command)


def test_revoke_temporary_keeps_always(gate):
    gate.grant("Keyboard", ALWAYS)
    gate.grant("Screen", DAY)
    gate.grant("Mouse move", SESSION)
    gate.revoke_temporary()
    assert gate.mode("Keyboard") == ALWAYS
    assert gate.mode("Screen") == ASK
    assert gate.mode("Mouse move") == ASK


def test_pause_blocks_granted(gate):
    gate.grant("Keyboard", ALWAYS)
    gate.paused = True
    with pytest.raises(PermissionError):
        gate.check("Keyboard", "x", threading.Event())
