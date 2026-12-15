import threading
import time
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QSettings

from app import tasks
from app.permissions import Gate


def ctx(**cfg):
    return tasks.Ctx(cfg, Mock(), threading.Event())


def plan(text, **cfg):
    return tasks.understand(text, ctx(**cfg))


def title(text):
    p = plan(text)
    assert p is not None and p.kind == "run"
    best = tasks.rank(tasks.clean(text), tasks.all_tasks({}))[0][1]
    return best.title


@pytest.mark.parametrize(
    "said, expected",
    [
        ("Turn up the volume.", "Volume up"),
        ("Ronnie, can you please turn the volume up a bit?", "Volume up"),
        ("awaz kam karo", "Volume down"),
        ("lock my laptop", "Lock the laptop"),
        ("how much battery do I have", "Battery level"),
        ("why is my laptop so slow", "What's slowing my laptop"),
        ("open downloads", "Open Downloads"),
        ("take a screenshot", "Take a screenshot"),
        ("start work", "Routine: start work"),
    ],
)
def test_clear_requests_run_directly(said, expected):
    assert title(said) == expected


def test_vague_request_offers_numbered_choices():
    p = plan("volume")
    assert p.kind == "choices"
    assert [t.title for t in p.options] == ["Volume up", "Volume down", "Mute"]
    text = tasks.choice_text(p.options)
    assert "1. Volume up" in text and "Say 1, 2 or 3." in text


def test_questions_are_not_tasks():
    assert plan("what is the capital of France") is None
    assert plan("tell me a joke") is None


def test_help_phrases():
    for said in ("What can you do?", "tum kya kar sakte ho", "show all tasks"):
        assert plan(said).kind == "help"
    assert "Volume up" in tasks.catalog({}) and "Routine: start work" in tasks.catalog({})


@pytest.mark.parametrize(
    "said, index",
    [
        ("1", 0),
        ("the first one", 0),
        ("the second one", 1),
        ("number two", 1),
        ("do", 1),
        ("teesra", 2),
        ("third", 2),
        ("volume down", 1),
    ],
)
def test_pick_choice(said, index):
    options = tasks.TASKS[:3]
    assert tasks.pick(said, options) is options[index]


def test_cancel_words():
    assert tasks.is_cancel("Never mind.") and tasks.is_cancel("rehne do")
    assert not tasks.is_cancel("volume up")


def test_values_are_parsed():
    assert tasks.duration("set a timer for 10 minutes") == 600
    assert tasks.duration("1 hour 20 min") == 4800
    assert tasks.duration("half an hour") == 1800
    assert tasks.duration("ten minutes") == 600
    assert 0 < tasks.clock("at 5 pm") <= 86400
    assert tasks.clock("call mom") is None


def test_maths_and_units():
    assert tasks.evaluate("15% of 2400") == 360
    assert tasks.evaluate("12 times 7") == 84
    assert tasks.evaluate("2 ** 1000") is None
    assert tasks.evaluate("__import__('os')") is None
    assert tasks.evaluate("hello") is None
    assert "1.553 miles" in tasks.convert(None, 2.5, "km", "miles")
    assert "86 f" in tasks.convert(None, 30, "c", "f")
    assert plan("what is 12 * 7").call() == "That's 84."
    assert plan("convert 2.5 km to miles").call().startswith("2.5 km is 1.553")


def test_timer_and_reminder_schedule(monkeypatch):
    added = []
    monkeypatch.setattr(tasks.SCHEDULER, "add", lambda *a, **k: added.append(a))
    assert plan("set a timer for 10 minutes").call() == "Timer set for 10 minutes."
    assert "call mom" in plan("remind me in 20 minutes to call mom").call()
    assert added[0][0] == 600 and added[1][0] == 1200 and "call mom" in added[1][1]


def test_scheduler_fires_and_cancels():
    s = tasks.Scheduler()
    fired = []
    s.alert = fired.append
    s.add(0.05, "done", "Timer")
    s.add(60, "later", "Reminder: x")
    time.sleep(0.3)
    assert fired == ["done"] and len(s.describe()) == 1
    assert s.cancel("") == 1 and s.describe() == []


def test_notes(tmp_path):
    c = tasks.Ctx({}, Mock(), threading.Event(), tmp_path)
    assert tasks.understand("note call the plumber", c).call() == "Noted: call the plumber"
    assert "call the plumber" in tasks.show_notes(c)


def test_routines_parse_and_run(monkeypatch):
    cfg = dict(routines="morning: volume up; battery\nbad line\n")
    assert tasks.routines(cfg) == {"morning": ["volume up", "battery"]}
    monkeypatch.setattr(tasks, "volume", lambda c, *a, **k: "Volume up.")
    monkeypatch.setattr(tasks, "battery", lambda c: "Battery is at 80%.")
    for t in tasks.TASKS:
        if t.key == "vol_up":
            monkeypatch.setattr(t, "run", lambda c: tasks.volume(c, 10))
        if t.key == "battery":
            monkeypatch.setattr(t, "run", lambda c: tasks.battery(c))
    out = tasks.understand("morning", tasks.Ctx(cfg, Mock(), threading.Event())).call()
    assert "Done: Volume up." in out and "Done: Battery is at 80%." in out


def test_typed_chat_is_not_hijacked():
    cfg = dict(provider="ChatGPT via Codex")
    assert (
        tasks.typed("how do I make my battery last longer", cfg, Mock(), threading.Event()) is None
    )
    assert tasks.typed("volume", cfg, Mock(), threading.Event()) is None
    offline = tasks.typed("volume", dict(provider="Offline"), Mock(), threading.Event())
    assert isinstance(offline, tasks.Choices) and len(offline.options) == 3


def test_voice_flow_choices_then_number(monkeypatch):
    heard = iter(["volume", "the second one"])
    posts, spoken = [], []
    ran = []
    for t in tasks.TASKS:
        if t.key == "vol_down":
            monkeypatch.setattr(t, "run", lambda c: ran.append("down") or "Volume down.")
    tasks.converse(
        ctx(),
        lambda: next(heard),
        spoken.append,
        lambda k, v=None: posts.append((k, v)),
        lambda words: "AI",
    )
    assert ran == ["down"]
    assert [k for k, _ in posts] == ["heard", "choices", "heard", "reply"]
    assert spoken[0].startswith("Did you mean Volume up, Volume down or Mute")
    assert spoken[-1] == "Volume down."


def test_voice_flow_help_then_task_and_fallback():
    heard = iter(["what can you do", "what is the capital of France"])
    posts = []
    tasks.converse(
        ctx(),
        lambda: next(heard),
        lambda _: None,
        lambda k, v=None: posts.append((k, v)),
        lambda words: "Paris",
    )
    assert posts[1][0] == "catalog"
    assert posts[-1] == ("reply", ("what is the capital of France", "Paris"))


def test_shortcut_press_counts_as_microphone_consent(tmp_path):
    gate = Gate(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat), tmp_path / "log")
    gate.check("Microphone", "Listen once", threading.Event(), pressed=True)
    gate.settings.setValue("permission/Microphone", "Deny")
    with pytest.raises(PermissionError):
        gate.check("Microphone", "Listen once", threading.Event(), pressed=True)


def test_blocked_apps_and_risky_files():
    assert "command prompt" in tasks.BLOCKED_APPS
    assert ".exe" in tasks.RISKY and ".bat" in tasks.RISKY


@pytest.mark.parametrize(
    "said, provider",
    [
        ("Switch to Ollama.", "Ollama"),
        ("Ronnie, switch to Ollama", "Ollama"),
        ("use olama", "Ollama"),
        ("change the AI to local model", "Ollama"),
        ("ollama use karo", "Ollama"),
        ("Switch back to ChatGPT.", "ChatGPT via Codex"),
        ("go back to chat GPT please", "ChatGPT via Codex"),
        ("use chat-gpt", "ChatGPT via Codex"),
        ("switch to offline mode", "Offline"),
        ("switch to OpenAI", "OpenAI"),
    ],
)
def test_spoken_ai_switch(said, provider):
    from app.providers.codex import SERVICE

    hook = Mock()
    p = tasks.understand(said, tasks.Ctx({"remote": hook}, Mock(), threading.Event()))
    assert p is not None and p.kind == "run"
    reply = p.call()
    expected = SERVICE if provider == "ChatGPT via Codex" else provider
    hook.assert_called_once_with("provider", expected)
    assert reply.startswith("Switched to")


@pytest.mark.parametrize("said", ["what is a llama", "tell me about chatgpt", "is ollama free"])
def test_ai_switch_not_triggered_by_questions(said):
    p = tasks.patterns(tasks.clean(said), tasks.Ctx({"remote": Mock()}, Mock(), threading.Event()))
    assert p is None


def test_which_ai():
    p = plan("which AI are you using", provider="Ollama", model="llama3.2")
    assert p.call() == "I'm using Ollama (llama3.2)."
