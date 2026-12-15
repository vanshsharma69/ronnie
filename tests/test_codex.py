import asyncio
import threading
from unittest.mock import AsyncMock, Mock
import pytest
from PySide6.QtCore import QSettings
from app.providers import codex, ai
from app.permissions import Gate
from app.agent import run, analyze


def server():
    return codex.Server(None, threading.Event())


def test_wrong_auth_is_rejected():
    s = server()
    s.call = AsyncMock(return_value={"account": {"type": "apiKey"}})
    with pytest.raises(ai.Notice):
        asyncio.run(s.account())


def test_official_browser_flow(monkeypatch):
    s = server()
    s.call = AsyncMock(
        side_effect=[
            {"account": None},
            {"loginId": "xyz", "authUrl": "https://auth.openai.com/authorize"},
            {"account": {"type": "chatgpt", "planType": "pro"}},
        ]
    )
    s.read = AsyncMock(
        return_value={
            "method": "account/login/completed",
            "params": {"loginId": "xyz", "success": True},
        }
    )
    launch = Mock(return_value=True)
    monkeypatch.setattr(codex.webbrowser, "open", launch)
    assert asyncio.run(s.account(True))["planType"] == "pro"
    launch.assert_called_once_with("https://auth.openai.com/authorize")


def test_wrong_auth_domain(monkeypatch):
    s = server()
    s.call = AsyncMock(
        side_effect=[{"account": None}, {"authUrl": "https://auth.openai.com.example.org/"}]
    )
    launch = Mock()
    monkeypatch.setattr(codex.webbrowser, "open", launch)
    with pytest.raises(ai.Notice):
        asyncio.run(s.account(True))
    launch.assert_not_called()


def test_tools_blocked():
    s = server()
    s.call = AsyncMock(
        side_effect=[
            {"account": {"type": "chatgpt"}},
            {
                "modelProvider": "openai",
                "sandbox": {"type": "readOnly"},
                "thread": {"id": "t", "ephemeral": True},
            },
            {"data": [{"name": "tool"}]},
        ]
    )
    with pytest.raises(ai.Notice, match="tool-free"):
        asyncio.run(s.chat("hi", "", [], None, None))
    assert s.call.await_count == 3


def test_direct_send_does_not_approve_screen_or_skip_denial(tmp_path, monkeypatch):
    g = Gate(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat), tmp_path / "log")
    cfg = dict(provider=codex.SERVICE, direct_codex=True, style="")
    response = AsyncMock(return_value="Hello")
    monkeypatch.setattr(codex, "reply", response)
    stop = threading.Event()
    assert run("Tell me a joke", cfg, [], stop, g, None, None) == "Hello"
    g.settings.setValue("permission/External AI", "Deny")
    g.settings.setValue("permission/External screen", "Deny")
    with pytest.raises(PermissionError):
        run("Tell me a joke", cfg, [], stop, g, None, None)
    with pytest.raises(PermissionError):
        analyze("Screen guidance", "labels", cfg, stop, g, None, "image")
    response.assert_awaited_once()


def test_stop_before_request():
    s = server()
    s.stop.set()
    with pytest.raises(PermissionError):
        asyncio.run(s.call("turn/start"))


def test_status_reports_connected_account(monkeypatch):
    async def account(stop):
        return {"type": "chatgpt", "email": "a@example.com", "planType": "plus"}

    monkeypatch.setattr(codex, "_account", account)
    assert codex.status() == dict(state="connected", email="a@example.com", plan="Plus")


def test_status_reports_signed_out_and_missing_codex(monkeypatch):
    async def signed_out(stop):
        return None

    monkeypatch.setattr(codex, "_account", signed_out)
    assert codex.status()["state"] == "signed_out"

    async def missing(stop):
        raise ai.Notice("Install the official Codex VS Code extension, then reconnect.")

    monkeypatch.setattr(codex, "_account", missing)
    result = codex.status()
    assert result["state"] == "unavailable" and "Install" in result["message"]
