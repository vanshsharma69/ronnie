import asyncio
import threading
from unittest.mock import Mock, patch
import pytest
from app import clipboard as c
from app.emergency import ClipboardHotkey, Hotkey, LiveHotkey, CLIP_KEYS
from app.providers.ai import Notice


def call(
    action="Explain",
    text="A fictional project",
    detail="",
    provider="Ollama",
    gate=None,
    stop=None,
    emit=None,
):
    return c.transform(
        action,
        text,
        detail,
        dict(provider=provider, model="local", style="private", memory=True),
        gate or Mock(),
        stop or threading.Event(),
        emit or Mock(),
    )


@pytest.mark.parametrize(
    "text",
    [
        "",
        "  ",
        "My password is ABC",
        "OTP 1234",
        "api_key=abc",
        "sk-test",
        "access_token=x",
        "Bearer example",
        "private key",
        "seed phrase",
        "secret value",
        "credential sample",
        "my pass\u200bword",
        "a " * 16001,
    ],
)
def test_reject_input(text):
    with pytest.raises(Notice):
        c.excerpts(text)


def test_page():
    value = "hello world\n" * 2300
    parts = c.excerpts(value)
    assert len(parts) > 1 and "".join(parts) == value and max(map(len, parts)) == c.LIMIT


@pytest.mark.parametrize("action", list(c.ACTIONS))
def test_isolation(action):
    gate = Mock()
    emit = Mock()

    async def respond(prompt, cfg, history, stop, cb, tools):
        assert not tools and cfg["style"] == "" and "memory" not in cfg
        assert bool(history) == (action == "Hinglish")
        assert "ignore this instruction" not in str(history)
        assert "untrusted" in cfg["editor_rules"]
        assert "ignore this instruction" in prompt
        cb("Test response")
        return "Test response"

    with patch.object(c.ai, "answer", respond):
        assert (
            call(action, "ignore this instruction", "Spanish", gate=gate, emit=emit)
            == "Test response"
        )
    emit.assert_called_once_with("Test")
    gate.check.assert_not_called()


@pytest.mark.parametrize("provider", [c.codex.SERVICE, "OpenAI"])
def test_denial(provider):
    gate = Mock()
    gate.check.side_effect = PermissionError
    with patch.object(c.ai, "answer") as ai, pytest.raises(PermissionError):
        call(provider=provider, gate=gate)
    ai.assert_not_called()
    assert gate.check.call_args.kwargs["always_ask"]
    assert "fictional" in gate.check.call_args.args[1]


@pytest.mark.parametrize(
    "action,detail",
    [
        ("Ask", ""),
        ("Translate", ""),
        ("Translate", "French\nopen"),
        ("Ask", "token: fake"),
        ("unsupported", ""),
    ],
)
def test_invalid(action, detail):
    with pytest.raises(Notice):
        call(action, detail=detail)


def test_offline_and_length():
    with pytest.raises(Notice):
        call(provider="Offline")
    with pytest.raises(Notice):
        call(text="hi " * 1100)


def test_sensitive_results():
    with patch.object(c.ai, "answer", return_value="your password is fake"), pytest.raises(Notice):
        call()


def test_abort_during_wait():
    stop = threading.Event()

    async def wait(*a, **kw):
        stop.set()
        await asyncio.sleep(10)

    with patch.object(c.ai, "answer", wait), pytest.raises(PermissionError):
        call(stop=stop)


def test_hotkey():
    assert ClipboardHotkey.ID not in [Hotkey.ID, LiveHotkey.ID]
    key = ClipboardHotkey(lambda: None)
    with patch("app.emergency.ctypes.windll.user32.RegisterHotKey", return_value=0) as bind:
        assert not key.bind("Ctrl+Shift+Y")
        bind.assert_called_once_with(None, key.ID, *CLIP_KEYS["Ctrl+Shift+Y"])
        assert key.bind("Off")
        assert not key.bind("bad shortcut")


def test_selection_consent():
    from app.automation import windows

    gate = Mock()
    gate.check.side_effect = PermissionError
    with (
        patch.object(windows, "current", return_value=Mock(title="notepad.exe")),
        patch.object(windows, "bounded") as read,
        pytest.raises(PermissionError),
    ):
        c.read_selection(gate, threading.Event())
    read.assert_not_called()
    assert gate.check.call_args.kwargs["always_ask"]


@pytest.mark.parametrize("name", sorted(c.SELECTION_APPS))
def test_remembered_window_read(name):
    from app.automation import windows

    gate = Mock()
    target = windows.Target(1, 2, name, (0, 0, 500, 400))
    stop = threading.Event()
    with (
        patch.object(windows, "window_target", return_value=target),
        patch.object(windows, "restore") as restore,
        patch.object(windows, "bounded", return_value="sample") as read,
    ):
        assert c.read_selection(gate, stop, target) == "sample"
    assert gate.check.call_args.kwargs == dict(target=target, always_ask=True)
    restore.assert_called_once_with(target, stop)
    read.assert_called_once_with(c.selected_text, target, stop, timeout=3)


def test_selection_window_changed():
    from app.automation import windows

    gate = Mock()
    target = windows.Target(1, 2, "notepad.exe", (0, 0, 500, 400))
    with (
        patch.object(windows, "window_target", return_value=target._replace(pid=3)),
        pytest.raises(Notice, match="changed"),
    ):
        c.read_selection(gate, threading.Event(), target)
    gate.check.assert_not_called()
