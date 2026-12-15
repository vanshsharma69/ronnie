import threading
from unittest.mock import Mock, patch
import pytest
from app import agent, dialogue
from app.privacy import sensitive
from app.providers.ai import Notice
from app.automation.windows import Element, Target
from app.vision.screen import describe
from app.automation.control import action


@pytest.mark.parametrize(
    "command",
    [
        "Please pay via UPI",
        "type 0000 0000 0000 0000",
        "click Pay now",
        "remember the CVV is 000",
        "draft Someone: transfer money",
        "open Brave and make a payment",
        "पैसे भेजो",
        "what is my card number",
        "buy this",
        "send 200 to a friend",
        "save my wallet",
        "my OTP is 123456",
        "zero one two three four five six",
        "try १२३४५६",
        "p\u200bay now",
    ],
)
def test_financial_data_blocked_before_dispatch(command):
    assert sensitive(command)
    gate = Mock()
    with pytest.raises(Notice):
        agent.run(command, {}, [], threading.Event(), gate, None, None)
    assert not gate.mock_calls


def test_no_clipboard_control():
    with pytest.raises(Notice):
        action("click", "Paste", None, threading.Event(), None)


def test_sanitized_ui():
    t = Target(1, 1, "notepad.exe", (0, 0, 100, 100))
    labels = describe(
        t,
        [
            Element("Edit", "MenuItem", (1, 2, 4, 5), "a"),
            Element("private text", "Document", (2, 1, 3, 4), "b"),
        ],
    )
    assert labels == "MenuItem · Edit · top left"


def test_conversation_turn_taking():
    log = []
    post = Mock()
    cfg = {"provider": "Offline", "speech": True, "style": ""}

    def hear(*_):
        log.append("heard")
        return "hello" if len(log) == 1 else "stop"

    with (
        patch("app.providers.voice.listen", hear),
        patch("app.providers.voice.speak", lambda *_: log.append("spoke")),
    ):
        dialogue.talk(cfg, [], threading.Event(), threading.Event(), Mock(), post, Mock())
    assert log == ["heard", "spoke", "heard"]


def test_no_financial_transcript():
    post = Mock()
    cfg = {"provider": "Offline", "speech": True, "style": ""}
    with patch("app.providers.voice.listen", return_value="Pay 100"), pytest.raises(Notice):
        dialogue.talk(cfg, [], threading.Event(), threading.Event(), Mock(), post, Mock())
    post.assert_not_called()


@pytest.mark.parametrize(
    "prompt", ["Please open Brave browser", "Ronin, open brave", "Open, Brave.", "ब्रेव खोलो"]
)
def test_brave_intent(prompt):
    with patch("app.automation.control.launch", return_value="Open") as launcher:
        assert agent.run(prompt, {}, [], threading.Event(), Mock(), None, None) == "Open"
        assert launcher.call_args.args[0] == "brave"


@pytest.mark.parametrize(
    "heard, rest",
    [
        ("Ronnie.", ""),
        ("Hey Ronnie!", ""),
        ("Ronnie, volume up.", "volume up"),
        ("Hey, Ronny, open downloads", "open downloads"),
        ("रोनी, आवाज़ बढ़ाओ", "आवाज़ बढ़ाओ"),
        ("I told Ronnie about it", None),
        ("Ronaldo scored", None),
        ("", None),
    ],
)
def test_wake_word_match(heard, rest):
    from app.providers.wake import match

    assert match(heard) == rest


@pytest.mark.parametrize(
    "heard",
    [
        "Stop.",
        "Stop it!",
        "Cancel this task.",
        "cancel that",
        "Abort.",
        "Abort this",
        "Close this.",
        "Ronnie, stop.",
        "Hey Ronnie stop talking",
        "Stop, please.",
        "That's enough.",
        "Never mind.",
        "Ruko",
        "bas karo",
        "रुको",
        "बंद करो",
    ],
)
def test_voice_stop_phrases(heard):
    from app.providers.wake import is_stop

    assert is_stop(heard)


@pytest.mark.parametrize(
    "heard",
    [
        "",
        "I'll stop by the shop later",
        "Here is how to cancel a subscription.",
        "The bus stop is near the station.",
        "Close the window when you leave",
        "Ronnie, volume up",
        "Your timer is set for ten minutes.",
    ],
)
def test_voice_stop_ignores_sentences(heard):
    from app.providers.wake import is_stop

    assert not is_stop(heard)
