import threading
from app.integrations.gmail import Gmail, important, quiet, config
import pytest
from app.providers.ai import Notice


def test_history(monkeypatch):
    gmail = Gmail()

    def read(path, **params):
        if path == "profile":
            return {"historyId": "1"}
        if path == "history":
            return {
                "historyId": "2",
                "history": [{"messagesAdded": [{"message": {"id": "a"}}] * 2}],
            }
        return {"snippet": "Interview tomorrow"}

    monkeypatch.setattr(gmail, "reader", lambda *_: read)
    stop = threading.Event()
    assert not gmail.poll("", stop)
    assert "1 flagged" in gmail.poll("", stop)
    assert not gmail.poll("", stop)


def test_quiet():
    assert quiet(23, 22, 8) and quiet(7, 22, 8) and not quiet(8, 22, 8)
    assert not quiet(8, 0, 0)
    assert important({"labelIds": ["IMPORTANT"]})


def test_bad_oauth_url(tmp_path):
    path = tmp_path / "client"
    path.write_text('{"installed":{"auth_uri":"https://example.org"}}')
    with pytest.raises(Notice):
        config(path)


def test_skip_attachment():
    from app.integrations.gmail import parse_message

    part = {"mimeType": "text/plain", "body": {"data": "SGVsbG8="}}
    msg = {
        "payload": {
            "mimeType": "multipart/mixed",
            "headers": [],
            "parts": [dict(part, filename="hidden.txt")],
        }
    }
    assert "Hello" not in parse_message(msg)
    msg["payload"]["parts"].append(part)
    assert "Hello" in parse_message(msg)
