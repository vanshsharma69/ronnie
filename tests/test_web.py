import threading
from unittest.mock import Mock, patch

import pytest

from app import tasks, web


def ctx(**cfg):
    return tasks.Ctx(cfg, Mock(), threading.Event())


def web_call(said):
    """(kind, value) of the web action a phrase triggers, or None."""
    with patch.object(tasks, "web_action", side_effect=lambda c, k, v, l="": (k, v)):
        p = tasks.patterns(tasks.clean(said), ctx())
        return p() if p else None


@pytest.mark.parametrize(
    "said, expected",
    [
        ("Play Kesariya on YouTube", ("play", "kesariya")),
        ("play the song tum hi ho", ("play", "tum hi ho")),
        ("play lofi hip hop", ("play", "lofi hip hop")),
        ("youtube pe arijit singh chalao", ("play", "arijit singh")),
        ("search YouTube for python tutorial", ("youtube", "python tutorial")),
        ("search cat videos on youtube", ("youtube", "cat videos")),
        ("search google for weather in Delhi", ("google", "weather in delhi")),
        ("google best laptops 2026", ("google", "best laptops 2026")),
        ("search flights to goa", ("google", "flights to goa")),
        ("open YouTube", ("open", "https://www.youtube.com/")),
        ("Ronnie, open github", ("open", "https://github.com/")),
        ("open github.com", ("open", "https://github.com/")),
        ("go to example dot com", ("open", "https://example.com/")),
        ("instagram kholo", ("open", "https://www.instagram.com/")),
    ],
)
def test_web_phrases(said, expected):
    assert web_call(said) == expected


@pytest.mark.parametrize(
    "said",
    [
        "play",
        "play music",
        "pause music",
        "gaana chalao",
        "notepad chalao",
        "open notepad",
        "open google chrome",
        "search whatsapp rahul",
        "search emails interview",
        "show my downloads",
        "what is the weather",
    ],
)
def test_existing_commands_not_taken(said):
    assert web_call(said) is None


def test_site_urls_are_https_and_plain():
    assert web.site_url("youtube") == "https://www.youtube.com/"
    assert web.site_url("my notes") is None
    assert web.site_url("rm -rf com") is None
    assert web.google_url("a&b c") == "https://www.google.com/search?q=a%26b+c"


def test_router_runs_only_real_commands():
    from app import router

    post = Mock()
    with patch.object(router, "decide", return_value=("volume up", None)), patch.object(
        tasks, "volume", return_value="Volume 60%"
    ):
        assert router.route("too quiet", {}, Mock(), threading.Event(), post) == "Volume 60%"
    with patch.object(router, "decide", return_value=("format my disk", None)):
        assert router.route("x", {}, Mock(), threading.Event(), post) is None
    with patch.object(router, "decide", return_value=("", None)):
        assert router.route("tell me a joke", {}, Mock(), threading.Event(), post) is None
