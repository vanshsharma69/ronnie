import threading
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import pytest

from app import tasks, web


SITE_HOSTS = {
    "youtube": "www.youtube.com",
    "youtube music": "music.youtube.com",
    "google": "www.google.com",
    "google maps": "maps.google.com",
    "maps": "maps.google.com",
    "google drive": "drive.google.com",
    "drive": "drive.google.com",
    "google docs": "docs.google.com",
    "google sheets": "sheets.google.com",
    "google calendar": "calendar.google.com",
    "calendar": "calendar.google.com",
    "google translate": "translate.google.com",
    "translate": "translate.google.com",
    "chatgpt": "chatgpt.com",
    "chat gpt": "chatgpt.com",
    "claude": "claude.ai",
    "github": "github.com",
    "stack overflow": "stackoverflow.com",
    "stackoverflow": "stackoverflow.com",
    "wikipedia": "www.wikipedia.org",
    "instagram": "www.instagram.com",
    "facebook": "www.facebook.com",
    "twitter": "x.com",
    "x": "x.com",
    "linkedin": "www.linkedin.com",
    "reddit": "www.reddit.com",
    "netflix": "www.netflix.com",
    "prime video": "www.primevideo.com",
    "hotstar": "www.hotstar.com",
    "jiohotstar": "www.hotstar.com",
    "spotify": "open.spotify.com",
    "amazon": "www.amazon.in",
    "flipkart": "www.flipkart.com",
    "news": "news.google.com",
    "google news": "news.google.com",
    "weather": "www.google.com",
}


@pytest.mark.parametrize("name", sorted(web.SITES.keys() | SITE_HOSTS.keys()))
def test_site_shortcut_uses_expected_https_host(name):
    url = urlsplit(web.SITES[name])
    assert url.scheme == "https"
    assert url.netloc == SITE_HOSTS[name]


def ctx(**cfg):
    return tasks.Ctx(cfg, Mock(), threading.Event())


def web_call(said):
    """(kind, value) of the web action a phrase triggers, or None."""

    def fake_web_action(ctx_, kind, value, label=""):
        return (kind, value)

    with patch.object(tasks, "web_action", side_effect=fake_web_action):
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


def test_youtube_results_are_read_from_the_browser_not_downloaded():
    import inspect
    from app import web

    source = inspect.getsource(web)
    assert "httpx" not in source and "User-Agent" not in source  # no scraping (YouTube ToS)


def test_screen_reader_length_is_stripped_from_titles():
    from app import web

    assert web._LENGTH.sub("", "Kesariya | Pritam 4 minutes, 28 seconds") == "Kesariya | Pritam"
    assert web._LENGTH.sub("", "Mix 1 hour, 2 minutes") == "Mix"
    assert web._WATCH.search("https://www.youtube.com/watch?v=BddP6PYo2gs")[1] == "BddP6PYo2gs"
    assert not web._WATCH.search("https://www.youtube.com/watch?v=BddP6PYo2gs&list=RD123")


def test_url_typed_into_tab_escapes_send_keys_modifiers():
    from app import web

    typed = web.literal_keys("https://www.youtube.com/results?search_query=arijit+singh+songs")
    assert typed.endswith("arijit{+}singh{+}songs")
    assert web.literal_keys("a(b)%") == "a{(}b{)}{%}"


def test_results_skip_sponsored_buttons_and_keep_full_titles():
    from unittest.mock import MagicMock, patch
    from app import web

    def link(text, video):
        item = MagicMock()
        item.window_text.return_value = text
        item.iface_value.CurrentValue = f"https://www.youtube.com/watch?v={video}"
        return item

    window = MagicMock()
    window.window_text.return_value = "lofi music - YouTube - Microsoft Edge"
    window.descendants.return_value = [
        link("Watch", "adadadadada"),
        link("Watch", "aaaaaaaaaaa"),
        link("Lofi beats 2 hours, 1 minute", "aaaaaaaaaaa"),
        link("Rain sounds", "bbbbbbbbbbb"),
    ]
    with patch.object(web, "_browser_windows", return_value=[1]), patch(
        "pywinauto.Desktop"
    ) as desktop:
        desktop.return_value.window.return_value = window
        assert web._read_results("lofi music", 5) == [
            ("aaaaaaaaaaa", "Lofi beats"),
            ("bbbbbbbbbbb", "Rain sounds"),
        ]
        assert web._read_results("something else", 5) == []  # another tab's results
