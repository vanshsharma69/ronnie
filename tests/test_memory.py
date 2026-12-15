"""In-process Supabase stand-in. Does not exercise PostgreSQL or RLS."""

from datetime import date, datetime, timezone
from threading import Event
from unittest.mock import Mock
import re
import uuid
import httpx
import pytest

from app import memory as m, agent, tasks
from app.integrations.cloud import Cloud
from app.providers.ai import Notice


class Records:
    def __init__(self):
        self.data = []
        self.calls = []

    def connected(self):
        return True

    def call(self, method, path, body=None, **params):
        self.calls.append((method, params))
        if path == "memory_embeddings":
            return []
        assert path == "memories"
        if method == "POST":
            row = dict(
                id=str(uuid.uuid4()), created_at=datetime.now(timezone.utc).isoformat(), **body
            )
            self.data.insert(0, row)
            return [row]
        rows = list(self.data)
        for k, v in params.items():
            if k.startswith("payload->>"):
                name = k.split(">>")[1]

                def matches(row):
                    value = str(row["payload"].get(name, "")).lower()
                    if v == "is.null":
                        return not value
                    if v.startswith("ilike."):
                        return bool(re.fullmatch(v[6:].replace("*", ".*").lower(), value, re.S))
                    return value != "true" if v == "isdistinct.true" else value == v[3:].lower()

                rows = list(filter(matches, rows))
            if k == "id":
                rows = [r for r in rows if r["id"] in v]
        if method == "PATCH":
            for r in rows:
                r.update(body)
        if method == "DELETE":
            for r in rows:
                self.data.remove(r)
        offset = params.get("offset", 0)
        return rows[offset : offset + params.get("limit", 30)]


@pytest.fixture
def store():
    return m.Store(
        dict(cloud=Records(), memory=True, provider="Ollama"), Mock(paused=False), Event()
    )


def run(s, text, history=()):
    return agent.run(text, s.cfg, history, s.stop, s.gate, None, None)


def test_preference(store):
    run(store, "Remember that I prefer short answers.")
    assert "Already" in run(store, "remember I prefer short answers")
    run(store, "Yaad rakhna mujhe long answers pasand hai.")
    assert len(store.cloud.data) == 1
    assert "long answers" in run(store, "What do you remember about me?")
    assert any(c.kwargs.get("always_ask") for c in store.gate.check.call_args_list)
    run(store, "Update my preferred language to Hinglish.")
    assert "Hinglish" in run(store, "recall language")


def test_edit_pin_archive_delete(store):
    run(store, "Remember that my current project is Cedar.")
    assert "Cedar" in run(store, "Meri current projects kya hai?")
    row = store.rows()[0]
    run(store, "edit " + row["id"] + " Project Birch")
    store.save("Project Birch", row=row, pinned=True)
    assert store.rows(view="Pinned")
    store.save("Project Birch", row=row, archived=True)
    assert not store.rows() and store.rows(view="Archived")
    store.save("Project Birch", row=row, archived=False)
    assert "Which project" in run(store, "forget everything related to this project")
    run(store, "forget that Project Birch")
    assert store.gate.check.call_args.kwargs["always_ask"]
    assert not store.rows()


def test_refusal(store):
    store.save("My name is Cedar")
    store.gate.check.side_effect = PermissionError
    with pytest.raises(PermissionError):
        store.delete(store.rows())
    assert store.rows()


def test_history(store):
    history = [
        dict(
            role="user", content="Build a demo. Completed mock. Still need tests. Next write tests."
        ),
        dict(role="assistant", content="imaginary claim"),
    ]
    run(store, "Remember this conversation.", history)
    result = run(store, "where did we leave off?")
    assert "Completed" in result and "Remaining" in result and "Next" in result
    assert "imaginary" not in result
    run(store, "Kal hum kya kar rahe the?")
    assert "created_at.lt." in store.cloud.calls[-1][1]["and"]


@pytest.mark.parametrize(
    "value",
    [
        "my password is hello",
        "OTP 2222",
        "my api_key is alpha",
        "Bearer security",
        "private key",
        "my token is hidden",
        "sk-abc",
        "password:\u200b secret",
    ],
)
def test_private(store, value):
    with pytest.raises(Notice):
        store.save(value)
    assert not store.cloud.calls


def test_dates():
    assert [m.group(date(2026, 12, d), date(2026, 12, 18)) for d in (18, 17, 16, 4)] == m.DATES[:4]
    assert m.group(date(2026, 11, 1), date(2026, 12, 18)) == m.DATES[-1]


def test_large_and_context(store):
    for i in range(130):
        store.save("Cedar project " + str(i))
    assert len(store.rows(offset=120)) == 10
    cfg = dict(store.cfg, memory_context=True)
    prompt = m.contextualize("Tell me about Cedar", cfg, store.gate, store.stop)
    assert prompt.count("Cedar") == 4 and len(prompt) < 900
    assert [c[1]["limit"] for c in store.cloud.calls[-3:]] == [60, 20, 10]
    cfg["provider"] = "ChatGPT via Codex"
    m.contextualize("Cedar", cfg, store.gate, store.stop)
    assert store.gate.check.call_args.args[0] == "External AI"
    assert store.gate.check.call_args.kwargs["always_ask"]


def test_suggestion(store):
    text = "I am learning Python."
    m.contextualize(text, store.cfg, store.gate, store.stop)
    assert not store.rows()
    m.contextualize(text, dict(store.cfg, memory_mode=m.MODES[1]), store.gate, store.stop)
    assert store.gate.check.call_args.kwargs["always_ask"]
    assert store.rows(category="Learning")
    assert not m.candidate("I am learning secret codes")


def test_voice(store):
    heard = []
    tasks.converse(
        tasks.Ctx(store.cfg, store.gate, store.stop),
        lambda: "Remember that I am learning Python.",
        pytest.fail,
        lambda *event: heard.append(event),
        lambda words: run(store, words),
    )
    assert heard[-1][0] == "reply" and store.rows()


def test_session_and_network():
    c = Cloud()
    with pytest.raises(Notice):
        m.Store(dict(cloud=c, memory=True), Mock(), Event())
    c.until = 1e12
    c.client = Mock()
    c.client.request.side_effect = httpx.ConnectError("private detail")
    with pytest.raises(Notice, match="unavailable"):
        c.call("GET", "memories")
    c.client.request.side_effect = None
    c.client.request.return_value = httpx.Response(200, json=[])
    assert c.call("GET", "memories") == []
    c.client.request.return_value = httpx.Response(401)
    with pytest.raises(Notice, match="expired"):
        c.call("GET", "memories")
    assert not c.connected()


def test_legacy_and_restart(store):
    store.cloud.call("POST", "memories", {"payload": {"text": "I prefer brief answers"}})
    run(store, "Remember I prefer detailed replies.")
    reopened = m.Store(store.cfg, store.gate, Event())
    assert len(reopened.rows()) == 1
    assert "detailed" in reopened.rows()[0]["payload"]["text"]


def test_disabled_and_cancel(store):
    store.cfg["memory"] = False
    with pytest.raises(Notice):
        run(store, "remember my goal")
    store.stop.set()
    with pytest.raises(PermissionError):
        store.save("goal")
    assert not store.cloud.calls


def test_context_denial_and_automatic(store):
    cfg = dict(store.cfg, memory_mode=m.MODES[2], memory_context=True)
    m.contextualize("I am studying maths", cfg, store.gate, store.stop)
    assert store.rows()
    cfg["provider"] = "ChatGPT via Codex"
    store.gate.check.side_effect = [None, PermissionError()]
    assert m.contextualize("Explain maths", cfg, store.gate, store.stop) == "Explain maths"


def test_session_change_cancels_old_worker(store):
    store.cloud.client = object()
    with pytest.raises(PermissionError):
        store.save("Old session")
    assert not store.cloud.calls


def test_wire_filters():
    requests = []

    def record(request):
        requests.append(request)
        return httpx.Response(200, json=[])

    c = Cloud()
    c.until = 1e12
    with httpx.Client(
        base_url="https://example.invalid/rest/v1/", transport=httpx.MockTransport(record)
    ) as c.client:
        store = m.Store(dict(memory=True, cloud=c), Mock(paused=False), Event())
        store.rows("Cedar", "Projects", "Today", "Pinned")
    q = requests[0].url.params
    assert q["payload->>text"] == "ilike.*Cedar*"
    assert q["payload->>archived"] == "isdistinct.true"
    assert q["payload->>pinned"] == "eq.true"
    assert q["limit"] == "30" and q["payload->>category"] == "eq.Projects"
