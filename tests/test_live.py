import asyncio
import threading
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from app import live, tasks
from app.providers.codex import SERVICE


@pytest.mark.parametrize("said", ["stop", "Stop.", "end live mode", "Ronnie, stop", "close the conversation", "bye", "bas karo", "बस"])
def test_end_phrases(said):
    assert live.is_end(said)


@pytest.mark.parametrize("said", ["stop the music", "what's the bus stop", "close notepad", "explain this"])
def test_not_end_phrases(said):
    assert not live.is_end(said)


@pytest.mark.parametrize(
    "title, names, private",
    [
        ("Checkout - Amazon.in", [], True),
        ("Sign in", ["Email", "Password"], True),
        ("HDFC NetBanking", ["Customer ID"], True),
        ("Pay", ["Card number", "CVV"], True),
        ("Companion project - Visual Studio Code", ["Run", "Debug", "Launchpad"], False),
        ("Taj Mahal - Wikipedia", ["Search Wikipedia"], False),
    ],
)
def test_private_page(title, names, private):
    assert live.private_page(title, names) == private


def run_session(script, replies, provider="Ollama", private=False, local=None, remote=None):
    """Drive a live session with scripted speech. `replies`: what the AI answers, in order.
    `local`: Ronnie commands as {phrase: result}; anything else is not a command."""
    said = iter(script)
    spoken, posts, agent_calls, brains = [], [], [], []
    cfg = dict(provider=provider, model="", style="", speech=True, mic="Default", language="Auto",
               folder=Path("."), routines="", client="", remote=remote)
    gate = Mock()

    async def think_ollama(cfg, *a):
        brains.append("Ollama")
        return replies.pop(0)

    async def think_codex(server, *a, **kw):
        brains.append("ChatGPT")
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    async def codex(self):
        return object()

    def agent_run(task, cfg, gate_, stop, post, status, steps=None):
        gate_.check("Agent control", "x", stop)  # must be pre-approved for the session
        agent_calls.append((task, cfg["provider"]))
        return "Done it."

    real_understand = tasks.understand

    def understand(words, ctx, *a, **k):
        if local and tasks.clean(words) in local:
            value = local[tasks.clean(words)]
            return tasks.Plan("run", value if callable(value) else (lambda: value), score=1.0, explicit=True)
        if local is None:
            return None
        return real_understand(words, ctx, *a, **k) if tasks.clean(words).startswith("switch to") else None

    with patch.object(live.voice, "listen", lambda *a: next(said, "stop")), patch.object(
        live.voice, "speak", lambda text, *a: spoken.append(text)
    ), patch.object(live, "screen_text", return_value=("Window", "[1] Button \"Save\"", private)), patch.object(
        live, "_think_ollama", think_ollama
    ), patch.object(live, "_think_codex", think_codex), patch.object(live.Session, "codex", codex), patch.object(
        live.agent_mode, "run", agent_run
    ), patch.object(tasks, "understand", understand):
        session = live.Session(cfg, gate, threading.Event(), threading.Event(), lambda k, v: posts.append((k, v)), lambda s: None)
        out = asyncio.run(session.run())
    return dict(out=out, spoken=spoken, gate=gate, agent=agent_calls, brains=brains, posts=posts)


def test_conversation_keeps_going_through_silence_until_stop():
    r = run_session(
        ["what's this", "", "", "and this?", "stop"],
        [{"say": "It's VS Code.", "do": ""}, {"say": "That's the Save button.", "do": ""}],
    )
    assert r["out"] == "Live mode ended."
    assert r["spoken"][1:] == ["It's VS Code.", "That's the Save button.", "Okay, ending live mode."]


def test_actions_ask_once_per_session_and_use_own_words_with_ollama():
    r = run_session(
        ["save it for me", "now close it", "stop"],
        [{"say": "Saving.", "do": "click save"}, {"say": "Closing.", "do": "close the app"}],
    )
    assert [t for t, _ in r["agent"]] == ["save it for me", "now close it"]
    assert len([c for c in r["gate"].check.call_args_list if c.args[0] == "Agent control"]) == 1


def test_declining_control_keeps_the_conversation_going():
    said = iter(["save it for me", "what's this", "stop"])
    r = None
    gate_calls = []

    def check(category, *a, **k):
        gate_calls.append(category)
        if category == "Agent control":
            raise PermissionError

    with patch.object(live.voice, "listen", lambda *a: next(said, "stop")), patch.object(
        live.voice, "speak", lambda *a: None
    ), patch.object(live, "screen_text", return_value=("W", "x", False)), patch.object(
        live, "_think_ollama", side_effect=[{"say": "Saving.", "do": "save"}, {"say": "It's Notepad.", "do": ""}]
    ):
        gate = Mock()
        gate.check.side_effect = check
        out = asyncio.run(live.Session(dict(provider="Ollama"), gate, threading.Event(), threading.Event(), lambda *a: None, lambda s: None).run())
    assert out == "Live mode ended."


def test_codex_keeps_its_task_rewrite():
    r = run_session(["save it", "stop"], [{"say": "Saving.", "do": "click the Save button in Notepad"}], provider=SERVICE)
    assert r["agent"] == [("click the Save button in Notepad", SERVICE)]


def test_private_reply_is_not_read_aloud():
    r = run_session(["read it"], [{"say": "Your card number is 4111 1111 1111 1111", "do": ""}])
    assert all("4111" not in s for s in r["spoken"])


def test_switch_brain_mid_session():
    hook = Mock()
    r = run_session(
        ["what's this", "switch to ChatGPT", "and now?", "switch to Ollama", "and this?", "stop"],
        [{"say": "One.", "do": ""}, {"say": "Two.", "do": ""}, {"say": "Three.", "do": ""}],
        local={}, remote=hook,
    )
    assert r["brains"] == ["Ollama", "ChatGPT", "Ollama"]
    assert "Switched to ChatGPT. Carry on." in r["spoken"] and "Switched to Ollama. Carry on." in r["spoken"]
    hook.assert_any_call("provider", SERVICE)  # the app's setting follows too
    screen_prompts = [c for c in r["gate"].check.call_args_list if c.args[0] == "External screen"]
    assert len(screen_prompts) == 1  # sharing the screen with ChatGPT is asked when switching to it


def test_agent_uses_the_current_brain_after_switching():
    r = run_session(
        ["switch to ChatGPT", "save it", "stop"],
        [{"say": "Saving.", "do": "click Save"}],
        local={},
    )
    assert r["agent"] == [("click Save", SERVICE)]


def test_chatgpt_limit_falls_back_to_ollama():
    from app.providers.ai import Notice

    r = run_session(
        ["what's this", "and this?", "stop"],
        [Notice("ChatGPT usage limit reached for now."), {"say": "Answer from Ollama.", "do": ""}, {"say": "Still Ollama.", "do": ""}],
        provider=SERVICE,
    )
    assert r["brains"] == ["ChatGPT", "Ollama", "Ollama"]
    assert "Answer from Ollama." in r["spoken"]


def test_pause_and_resume():
    r = run_session(
        ["pause", "what's this", "tell me anyway", "resume", "what's this", "stop"],
        [{"say": "It's Notepad.", "do": ""}],
    )
    assert r["brains"] == ["Ollama"]  # nothing was looked at or sent while paused
    assert any("Paused" in s for s in r["spoken"]) and any("I'm back" in s for s in r["spoken"])


def test_local_commands_skip_the_ai():
    r = run_session(["volume up", "stop"], [], local={"volume up": "Volume 60%."})
    assert r["brains"] == [] and "Volume 60%." in r["spoken"]


def test_pointing_words_go_to_the_ai():
    r = run_session(["search this on google", "stop"], [{"say": "Searching for it.", "do": ""}], local={"search this on google": "WRONG"})
    assert r["brains"] == ["Ollama"] and "WRONG" not in r["spoken"]


def test_youtube_choices_inside_live_mode():
    picked = []
    options = tuple(tasks.Task(f"yt{i}", f"Song {i}", "YouTube", (f"song {i}",), lambda c, i=i: (picked.append(i), f"Playing Song {i}.")[1]) for i in (1, 2))
    choices = tasks.Choices("Which one should I play?\n1. Song 1\n2. Song 2")
    choices.options = options
    r = run_session(["play arijit singh songs", "2", "stop"], [], local={"play arijit singh songs": choices})
    assert picked == [2] and "Playing Song 2." in r["spoken"]


def test_codex_attaches_screenshot_but_not_on_private_pages():
    server = Mock()
    seen = []

    async def chat(message, style, history, emit, image, **kw):
        seen.append(image)
        return '{"say": "ok", "do": ""}'

    server.chat = chat
    with patch.object(live, "screenshot", return_value="PNGDATA"):
        asyncio.run(live._think_codex(server, "what is this", [], "T", "x", False))
        asyncio.run(live._think_codex(server, "what is this", [], "Checkout", "x", True))
    assert seen == ["PNGDATA", None]


def test_live_needs_a_brain():
    from app.providers.ai import Notice

    with pytest.raises(Notice):
        live.run(dict(provider="Offline"), Mock(), threading.Event(), threading.Event(), Mock(), Mock())


@pytest.mark.parametrize("said", ["start live mode", "go live", "live mode", "watch my screen and help me", "share my screen"])
def test_voice_starts_live_mode(said):
    hook = Mock()
    p = tasks.understand(said, tasks.Ctx({"remote": hook}, Mock(), threading.Event()))
    assert p is not None and p.kind == "run"
    p.call()
    hook.assert_called_once_with("live", None)


def test_what_time_is_it_stays_local():
    r = run_session(["what time is it", "stop"], [], local={"what time is it": "10:42 PM"})
    assert r["brains"] == [] and "10:42 PM" in r["spoken"]


def test_esc_aborts_the_turn_but_keeps_listening():
    turn = threading.Event()
    said = iter(["what's this", "and now?", "stop"])
    spoken = []

    async def slow_think(*a):  # ChatGPT taking its time; Esc arrives meanwhile
        turn.set()
        await asyncio.sleep(5)
        return {"say": "too late", "do": ""}

    async def quick_think(*a):
        return {"say": "Here you go.", "do": ""}

    thinks = iter([slow_think, quick_think])
    with patch.object(live.voice, "listen", lambda *a: next(said, "stop")), patch.object(
        live.voice, "speak", lambda text, *a: spoken.append(text)
    ), patch.object(live, "screen_text", return_value=("W", "x", False)), patch.object(
        live, "_think_ollama", lambda *a: next(thinks)(*a)
    ):
        cfg = dict(provider="Ollama", live_turn=turn)
        out = asyncio.run(live.Session(cfg, Mock(), threading.Event(), threading.Event(), lambda *a: None, lambda s: None).run())
    assert out == "Live mode ended."
    assert "too late" not in spoken and "Here you go." in spoken


def test_either_event():
    a, b = threading.Event(), threading.Event()
    e = live.Either(a, b)
    assert not e.is_set() and not e.wait(0.05)
    b.set()
    assert e.is_set() and e.wait(0.05)


def fake_panel(busy=True, live_on=False, listening=False):
    from types import SimpleNamespace
    from app.ui.overlay import State

    return SimpleNamespace(
        busy=busy, live_on=live_on, current=State.LISTEN if listening else State.THINK,
        esc_down=False, esc_last=0.0, live_turn=threading.Event(), cancel=Mock(), pet=Mock(),
    )


def press_esc(panel, times=1):
    import ctypes
    from app.main import Panel

    for _ in range(times):
        with patch.object(ctypes.windll.user32, "GetAsyncKeyState", return_value=0x8000):
            Panel.watch_esc(panel)
        with patch.object(ctypes.windll.user32, "GetAsyncKeyState", return_value=0):
            Panel.watch_esc(panel)


def test_esc_cancels_a_task():
    panel = fake_panel()
    press_esc(panel)
    panel.cancel.assert_called_once()


def test_esc_does_nothing_when_idle():
    panel = fake_panel(busy=False)
    press_esc(panel)
    panel.cancel.assert_not_called()


def test_esc_in_live_mode_stops_turn_then_double_ends():
    panel = fake_panel(live_on=True)
    press_esc(panel)
    assert panel.live_turn.is_set() and not panel.cancel.called
    press_esc(panel)  # second press within 0.8 s
    panel.cancel.assert_called_once()


def test_esc_while_live_is_listening_is_ignored():
    panel = fake_panel(live_on=True, listening=True)
    press_esc(panel)
    assert not panel.live_turn.is_set() and not panel.cancel.called


def test_agents_own_esc_is_ignored():
    import time
    from app import agent_mode

    panel = fake_panel()
    agent_mode.SYNTHETIC["esc"] = time.monotonic()
    press_esc(panel)
    panel.cancel.assert_not_called()
    agent_mode.SYNTHETIC["esc"] = 0.0


def test_codex_steps_reach_the_agent_and_speech_never_overlaps():
    import time as _time

    active, overlaps, got = [0], [], []

    def speak(text, *a):
        active[0] += 1
        if active[0] > 1:
            overlaps.append(text)
        _time.sleep(0.05)
        active[0] -= 1

    def agent_run(task, cfg, gate, stop, post, status, steps=None):
        got.append(steps)
        return "Done."

    async def think(*a, **k):
        return {"say": "On it.", "do": "type hi", "steps": [{"action": "type", "arg": "hi"}]}

    said = iter(["type hi for me", "stop"])
    with patch.object(live.voice, "listen", lambda *a: next(said, "stop")), patch.object(live.voice, "speak", speak), patch.object(
        live, "screen_text", return_value=("W", "x", False)
    ), patch.object(live, "screenshot", return_value=None), patch.object(live, "_think_codex", think), patch.object(
        live.Session, "codex", lambda self: asyncio.sleep(0)
    ), patch.object(live.agent_mode, "run", agent_run):
        asyncio.run(live.Session(dict(provider=SERVICE), Mock(), threading.Event(), threading.Event(), lambda *a: None, lambda s: None).run())
    assert got == [[{"action": "type", "arg": "hi"}]]
    assert overlaps == []
