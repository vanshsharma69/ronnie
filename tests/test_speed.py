"""The fast paths: one warm Codex connection, early speech in live mode, screen mapping."""

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app import live
from app.providers import codex
from app.providers.ai import Notice


class FakeServer:
    def __init__(self, n):
        self.n = n
        self.p = SimpleNamespace(returncode=None)
        self.stop = None

    async def chat(self, prompt, *a, **k):
        return f"{prompt} from server {self.n}"


@pytest.fixture
def warm(monkeypatch):
    opened = []

    @asynccontextmanager
    async def connect(stop):
        server = FakeServer(len(opened) + 1)
        opened.append(server)
        yield server

    monkeypatch.setattr(codex, "connect", connect)
    w = codex.Warm()
    yield w, opened
    w.close()


def test_one_connection_serves_many_requests(warm):
    w, opened = warm
    stop = threading.Event()
    assert w.run(lambda s: s.chat("a"), stop) == "a from server 1"
    assert w.run(lambda s: s.chat("b"), stop) == "b from server 1"
    assert len(opened) == 1


def test_a_dead_connection_is_replaced_and_the_request_retried(warm):
    w, opened = warm
    stop = threading.Event()
    w.run(lambda s: s.chat("a"), stop)
    calls = []

    async def flaky(s):
        calls.append(s.n)
        if s.n == 1:
            raise Notice("Codex closed. Check the VS Code extension and your sign-in.")
        return "ok"

    assert w.run(flaky, stop) == "ok"
    assert calls == [1, 2] and len(opened) == 2


def test_stop_interrupts_quickly(warm):
    w, _ = warm
    stop = threading.Event()

    async def slow(s):
        await asyncio.sleep(10)

    threading.Timer(0.2, stop.set).start()
    started = time.monotonic()
    with pytest.raises(PermissionError):
        w.run(slow, stop)
    assert time.monotonic() - started < 2


def test_timeout_is_a_friendly_notice(warm):
    w, _ = warm

    async def slow(s):
        await asyncio.sleep(5)

    with pytest.raises(Notice, match="too long"):
        w.run(slow, threading.Event(), timeout=0.3)


def test_prefs_choose_models_and_fast_tier():
    codex.configure(chat_model="gpt-6.2-sol", task_model="gpt-6.1-terra", fast=True, effort="low")
    assert codex._tier() == {"serviceTier": "priority"}
    codex.configure(fast=False)
    assert codex._tier() == {}
    codex.configure(fast=True)
    assert codex._model("Default") is None and codex._model("gpt-6.1-terra") == "gpt-6.1-terra"


def test_reply_uses_the_chat_model(monkeypatch):
    seen = {}

    class Server:
        async def chat(self, prompt, style, history, emit, image, reuse=False, model=None, **k):
            seen.update(model=model, reuse=reuse)
            return "hi"

    async def arun(fn, stop, timeout=95):
        return await fn(Server())

    monkeypatch.setattr(codex.WARM, "arun", arun)
    codex.configure(chat_model="gpt-6.2-sol")
    out = asyncio.run(
        codex.reply("hello", dict(style="", ordinary_chat=True), [], threading.Event(), print, None)
    )
    assert out == "hi" and seen == dict(model="gpt-6.2-sol", reuse=True)


# Live mode speaks as the answer streams in ---------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ('{"say": "Hello th', ("Hello th", False)),
        ('{"say": "Hello there.", "do": ""}', ("Hello there.", True)),
        ('{"say": "He said \\"hi\\" ', ('He said "hi" ', False)),
        ('{"say": "नमस्ते। आप', ("नमस्ते। आप", False)),
        ('{"say": "Line\\u00', ("Line", False)),
        ('{"do": "x"}', ("", False)),
    ],
)
def test_partial_say(text, expected):
    assert live.partial_say(text) == expected


def run_early(chunks, final):
    async def go():
        early = live.Early(asyncio.get_running_loop())
        for c in chunks:
            early.feed(c)
        early.finish(final)
        out = []
        while (item := await early.queue.get()) is not None:
            out.append(item)
        return out

    return asyncio.run(go())


def test_early_speech_sentence_by_sentence():
    reply = '{"say": "Sure. I can see Notepad. Want me to type?", "do": ""}'
    chunks = [reply[:n] for n in range(5, len(reply) + 1, 7)]
    spoken = run_early(chunks, "Sure. I can see Notepad. Want me to type?")
    assert spoken[0] == "Sure."
    assert " ".join(spoken) == "Sure. I can see Notepad. Want me to type?"


def test_early_speech_never_speaks_private_details():
    text = '{"say": "Okay. Your card number is 4111 1111 1111 1111. Done.", "do": ""}'
    replaced = "That looks like private payment or password information, so I won't read it out."
    spoken = run_early([text], replaced)
    assert all("4111" not in s for s in spoken)
    assert spoken[-1] == replaced


def test_early_speech_when_nothing_streamed():
    assert run_early([], "Hi.") == ["Hi."]


# Clicking a spot on the screenshot -----------------------------------------------


def test_screenshot_point_maps_to_the_screen():
    live.SHOT.clear()
    live.SHOT.update(left=1920, top=0, width=2560, height=1440, image_width=1280, image_height=720)
    assert live.to_screen(640, 360) == (1920 + 1280, 720)
    assert live.to_screen(99999, -5) == (1920 + 2558, 0)  # clamped to the image


def test_screenshot_point_needs_a_screenshot():
    live.SHOT.clear()
    with pytest.raises(Notice):
        live.to_screen(1, 1)


@pytest.mark.parametrize("arg", ["640,360", "(640, 360)", "640 360", " 640.5,360 "])
def test_point_formats(arg):
    from app.agent_mode import _point

    x, y = _point(arg)
    assert round(x) in (640, 641) and y == 360


def test_bad_point_is_refused():
    from app.agent_mode import _point

    with pytest.raises(Notice):
        _point("the save button")


def test_a_hung_window_does_not_freeze_live_mode(monkeypatch):
    """A single UI Automation call can block forever; live mode must carry on without it."""
    from app import agent_mode

    def hangs(*a):
        time.sleep(30)

    monkeypatch.setattr(agent_mode, "read_screen", hangs)
    monkeypatch.setattr(agent_mode, "front_title", lambda: "Some App")
    started = time.monotonic()
    title, text, private = live.screen_text(0.3)
    assert time.monotonic() - started < 3
    assert title == "Some App" and "couldn't be read" in text and not private


def test_a_hung_window_fails_one_agent_step_not_the_task(monkeypatch):
    from app import agent_mode

    monkeypatch.setattr(agent_mode, "read_screen", lambda *a: time.sleep(30))
    monkeypatch.setattr(agent_mode, "front_title", lambda: "Frozen")
    started = time.monotonic()
    assert agent_mode.read_screen_safe(10, 0.2) == ("Frozen", [])
    assert time.monotonic() - started < 3


def test_account_read_retries_a_blip():
    from unittest.mock import AsyncMock

    s = codex.Server(SimpleNamespace(), threading.Event())
    s.call = AsyncMock(side_effect=[Notice("blip"), {"account": {"type": "chatgpt", "planType": "plus"}}])
    assert asyncio.run(s.account())["planType"] == "plus"
    assert s.call.await_count == 2
