import threading
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from app import agent, brain
from app.providers.codex import SERVICE


@pytest.mark.parametrize(
    "reply, expected",
    [
        ('{"command": "volume up"}', {"command": "volume up"}),
        ('```json\n{"command": "agent"}\n```', {"command": "agent"}),
        ('Sure! Here is the plan:\n{"steps": [{"action": "say", "arg": "hi"}]}\nDone.', {"steps": [{"action": "say", "arg": "hi"}]}),
        ("I can't help with that.", {}),
        ("", {}),
    ],
)
def test_parse_codex_replies(reply, expected):
    assert brain.parse(reply) == expected


def test_ask_json_uses_the_selected_brain():
    def fake_codex(system, prompt, stop, *a):
        return {"command": "from codex"}

    async def fake_ollama(system, prompt, model):
        return {"command": "from ollama"}

    with patch.object(brain, "_codex_json", fake_codex), patch.object(brain, "ollama_json", fake_ollama):
        assert brain.ask_json("s", "p", {"provider": SERVICE}) == {"command": "from codex"}
        assert brain.ask_json("s", "p", {"provider": "Ollama"}) == {"command": "from ollama"}
    with pytest.raises(Exception):
        brain.ask_json("s", "p", {"provider": "Offline"})


def cfg(provider):
    return dict(provider=provider, model="", style="", post=lambda *a: None, emergency=True,
                routines="", folder=Path("."), client="", gmail=None, cloud=None, remote=None)


def test_codex_routes_action_requests_after_one_approval():
    gate = Mock()
    with patch("app.router.route", return_value="I wrote it.") as route:
        out = agent.run("open notepad and write a poem", cfg(SERVICE), [], threading.Event(), gate, None, None)
    assert out == "I wrote it."
    route.assert_called_once()
    assert [c.args[0] for c in gate.check.call_args_list] == ["External AI"]


def test_codex_questions_skip_the_router():
    with patch("app.router.route") as route, patch.object(agent, "answer", return_value="Paris."), patch.object(
        agent.asyncio, "run", side_effect=lambda c: (c.close(), "Paris.")[1]
    ):
        out = agent.run("what is the capital of france", cfg(SERVICE), [], threading.Event(), Mock(), None, None)
    route.assert_not_called()
    assert out == "Paris."


def test_codex_unusable_plan_falls_back_to_chat():
    from app.providers.ai import Notice

    with patch("app.router.route", side_effect=Notice("bad json")), patch.object(
        agent, "answer", return_value="Here's how."
    ), patch.object(agent.asyncio, "run", side_effect=lambda c: (c.close(), "Here's how.")[1]):
        out = agent.run("open notepad and write a poem", cfg(SERVICE), [], threading.Event(), Mock(), None, None)
    assert out == "Here's how."


def test_ollama_routes_every_message():
    with patch("app.router.route", return_value=None) as route, patch.object(agent, "answer"), patch.object(
        agent.asyncio, "run", side_effect=lambda c: (c.close(), "hello")[1]
    ):
        agent.run("hi there", cfg("Ollama"), [], threading.Event(), Mock(), None, None)
    route.assert_called_once()
