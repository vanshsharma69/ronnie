import threading
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

import pytest
from app import agent, tasks
from app.todos import Todos, parse
from app.providers.ai import Notice
from app.providers import voice, wake

NOW = datetime(2026, 12, 15, 12)


@pytest.mark.parametrize(
    "phrase,title,due",
    [
        ("remind me tomorrow at 6 pm to call Mom", "call Mom", datetime(2026, 12, 16, 18)),
        (
            "create a task call Mom on 20 December at 15:30",
            "call Mom",
            datetime(2026, 12, 20, 15, 30),
        ),
        ("remind me to walk in 20 minutes", "walk", NOW + timedelta(minutes=20)),
        ("मुझे कल शाम पाँच बजे पानी पीना याद दिलाना", "पानी पीना", datetime(2026, 12, 16, 17)),
        ("मुझे दस मिनट बाद पानी पीना याद दिलाना", "पानी पीना", NOW + timedelta(minutes=10)),
        ("add a task read", "read", None),
    ],
)
def test_parse(phrase, title, due):
    assert parse(phrase, NOW) == (title, "", due)


def test_bad_time():
    with pytest.raises(Notice):
        parse("remind me today at 7 am to walk", NOW)


def test_lifecycle(tmp_path):
    store = Todos(tmp_path)
    store.save("Run", "shoes", NOW)
    key = store.rows()[0]["id"]
    store.toggle(key)
    assert not store.due(NOW)
    store.toggle(key)
    store.save("Walk", "hat", NOW, key)
    assert not store.due(NOW - timedelta(seconds=1))
    assert tuple(Todos(tmp_path).due(NOW)) == ("Walk", "hat")
    assert not store.due(NOW)
    store.delete(key)
    assert not store.rows()


def test_chat(tmp_path):
    cfg = dict(todos=Todos(tmp_path), provider="Ollama")
    gate = Mock(paused=False)
    reply = agent.run(
        "create a task call Mom tomorrow at 6 pm with note ask about the trip",
        cfg,
        [],
        threading.Event(),
        gate,
        None,
        None,
    )
    assert "call Mom" in reply
    assert cfg["todos"].rows()[0]["note"] == "ask about the trip"
    assert "Cancelled 1" in tasks.typed("cancel reminders", cfg, gate, threading.Event())
    assert not cfg["todos"].rows()[0]["due"]


@pytest.mark.parametrize(
    "phrase,host",
    [
        ("यूट्यूब पर पुराने गाने खोजो", "www.youtube.com"),
        ("गूगल पर दिल्ली का मौसम सर्च करो", "www.google.com"),
        ("search maps for Jaipur", "www.google.com/maps"),
        ("search GitHub for python", "github.com"),
        ("search on Brave for weather", "search.brave.com"),
    ],
)
def test_search(phrase, host):
    with patch("app.web.open_url") as op:
        tasks.typed(phrase, {}, Mock(), threading.Event())
        assert host in op.call_args.args[2]


def test_pause():
    import numpy as np

    blocks = iter([1] * 8 + [0] * 24 + [1] * 8 + [0] * 36)
    with (
        patch("sounddevice.InputStream") as stream,
        patch.object(voice, "transcribe", return_value="all") as decode,
    ):
        stream.return_value.__enter__.return_value.read.side_effect = lambda n: (
            np.full((n, 1), next(blocks), dtype=float),
            False,
        )
        assert (
            voice.listen(
                dict(mic="Default", handsfree=True), threading.Event(), threading.Event(), Mock()
            )
            == "all"
        )
        # The accepted preview includes both spoken parts and 0.8s of final silence.
        audio = decode.call_args.args[0]
        assert len(audio) == 56 * 800 and audio.sum() == 16 * 800
        assert stream.return_value.__enter__.return_value.read.call_count == 76
    assert wake.match("रोनीवाला") is None


def test_explain():
    from app.automation.windows import Target

    target = Target(1, 2, "brave.exe", (0, 0, 900, 600))
    gate = Mock()
    cfg = dict(previous=target, provider="Offline")
    with (
        patch("app.automation.windows.window_target", return_value=target),
        patch(
            "app.automation.windows.bounded", return_value=("Example", [("Button", "Find", None)])
        ),
    ):
        assert "Find" in agent.run(
            "look at my screen", cfg, [], threading.Event(), gate, Mock(), Mock()
        )
    assert gate.check.call_args.kwargs["always_ask"]
