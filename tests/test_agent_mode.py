import threading
from unittest.mock import Mock, patch

import pytest

from app import agent_mode, router, tasks
from app.providers.ai import Notice


def el(name):
    e = Mock()
    e.window_text.return_value = name
    return e


ITEMS = [("Button", "Search", el("b")), ("Edit", "Search Wikipedia", el("e")), ("Button", "Save", el("s"))]


def test_click_by_name_and_number():
    with patch.object(agent_mode, "focus_target"):
        assert "Save" in agent_mode.click(ITEMS, "Save")
        assert "Search" in agent_mode.click(ITEMS, "1")
        with pytest.raises(Notice):
            agent_mode.click(ITEMS, "Checkout everything")  # not on screen


def test_click_prefers_text_box_before_typing():
    with patch.object(agent_mode, "focus_target"):
        assert 'Button "Search"' in agent_mode.click(ITEMS, "Search", box=False)
        assert 'Edit "Search Wikipedia"' in agent_mode.click(ITEMS, "Search", box=True)


@pytest.mark.parametrize("keys", ["enter", "ctrl+s", "ctrl+l", "alt+tab", "escape", "pagedown"])
def test_allowed_keys(keys):
    with patch.object(agent_mode, "focus_target"), patch("pyautogui.hotkey") as hotkey:
        agent_mode.press(keys)
    hotkey.assert_called_once()


@pytest.mark.parametrize("keys", ["alt+f4", "ctrl+alt+delete", "rm -rf", ""])
def test_refused_keys(keys):
    with patch.object(agent_mode, "focus_target"), pytest.raises(Notice):
        agent_mode.press(keys)


def test_typing_refuses_payment_details():
    with pytest.raises(agent_mode.Blocked):
        agent_mode.type_text("my card number is 4111 1111 1111 1111")


def test_powershell_variables_are_not_money():
    gate = Mock()
    gate.check.side_effect = PermissionError  # stop before anything runs
    with pytest.raises(PermissionError):
        agent_mode.run_command('New-Item -Path "$env:USERPROFILE\\Desktop\\x"', gate, threading.Event())
    with pytest.raises(agent_mode.Blocked):
        agent_mode.run_command("Send-Money -Amount $500 -Upi abc@ybl", gate, threading.Event())


def test_plan_parsing():
    reply = {"steps": [{"action": "Ronnie", "arg": "open notepad"}, {"action": "wait", "arg": 2}, "junk"]}
    with patch.object(agent_mode.brain, "ask_json", return_value=reply):
        assert agent_mode.plan("x") == [("ronnie", "open notepad"), ("wait", "2")]


def loop(plans, act):
    post = Mock()
    with patch.object(agent_mode, "plan", side_effect=plans), patch.object(
        agent_mode, "act", side_effect=act
    ), patch.object(agent_mode, "read_screen", return_value=("w", [])):
        return agent_mode._loop("task", {}, Mock(), threading.Event(), post, lambda s: None)


def test_loop_runs_plan_to_say():
    out = loop([[("ronnie", "open notepad"), ("type", "hi"), ("say", "All done.")]], lambda *a: "ok")
    assert out == "All done."


def test_loop_skips_blocked_step_without_retrying():
    def act(action, arg, *a):
        if arg == "1234":
            raise agent_mode.Blocked("no PINs")
        return "ok"

    out = loop([[("type", "25*4="), ("type", "1234"), ("say", "It's 100.")]], act)
    assert out.startswith("It's 100.") and "skipped" in out


def test_loop_replans_after_failure():
    calls = []

    def act(action, arg, *a):
        calls.append(arg)
        if arg == "Missing":
            raise Notice("not on screen")
        return "ok"

    out = loop([[("click", "Missing"), ("say", "x")], [("click", "Save"), ("say", "Saved.")]], act)
    assert out == "Saved." and calls == ["Missing", "Save"]


def test_loop_stops_when_permission_denied():
    def act(*a):
        raise PermissionError

    assert "permission" in loop([[("run", "dir"), ("say", "x")]], act)


@pytest.mark.parametrize(
    "text, agent",
    [
        ("open notepad and write a poem", True),
        ("create a folder called Projects on my desktop", True),
        ("explain how photosynthesis works", False),
        ("what is the capital of france", False),
        ("hi how are you", False),
        ("how do I open task manager", False),
    ],
)
def test_wants_agent(text, agent):
    assert router.wants_agent(text) == agent


def test_router_hands_multi_step_jobs_to_agent():
    with patch.object(router, "decide", return_value=("agent", None)), patch(
        "app.agent_mode.run", return_value="Done."
    ) as run:
        assert router.route("open notepad and write a poem", {}, Mock(), threading.Event(), Mock()) == "Done."
    run.assert_called_once()


def test_youtube_choices_then_pick_by_number():
    from app import web

    with patch.object(web, "search_videos", return_value=[("aaaaaaaaaaa", "Song A"), ("bbbbbbbbbbb", "Song B")]), patch.object(
        web, "open_url"
    ) as open_url, patch.object(web, "play_id", return_value="Playing Song B.") as play_id:
        said = iter(["play arijit singh songs", "2"])
        replies = []
        ctx = tasks.Ctx({}, Mock(), threading.Event())
        tasks.converse(ctx, lambda: next(said), lambda w: None, lambda k, v: replies.append((k, v)), lambda w: "chat")
    open_url.assert_called_once()  # the YouTube results page
    play_id.assert_called_once_with(ctx.gate, ctx.stop, "bbbbbbbbbbb", "Song B")
    assert [v[1] for k, v in replies if k == "reply"][-1] == "Playing Song B."


def test_youtube_choices_then_other_song_name():
    from app import web

    with patch.object(web, "search_videos", return_value=[("aaaaaaaaaaa", "Song A")]), patch.object(
        web, "open_url"
    ), patch.object(web, "play", return_value="Playing tum hi ho on YouTube.") as play:
        said = iter(["play arijit singh songs", "tum hi ho"])
        ctx = tasks.Ctx({}, Mock(), threading.Event())
        tasks.converse(ctx, lambda: next(said), lambda w: None, lambda k, v: None, lambda w: "chat")
    play.assert_called_once_with(ctx.gate, ctx.stop, "tum hi ho")


def test_specific_song_plays_directly():
    from app import web

    with patch.object(web, "play", return_value="Playing kesariya on YouTube.") as play:
        p = tasks.understand("play kesariya", tasks.Ctx({}, Mock(), threading.Event()))
        assert p.call() == "Playing kesariya on YouTube."
    play.assert_called_once()


@pytest.mark.parametrize(
    "said", ["open notepad and write a poem", "open calculator then work out 5 times 6", "notepad kholo aur likho hello"]
)
def test_multi_step_requests_skip_single_app_open(said):
    assert tasks.generic(tasks.clean(said), tasks.Ctx({}, Mock(), threading.Event())) is None


def test_single_app_open_still_works():
    assert tasks.generic("open spotify", tasks.Ctx({}, Mock(), threading.Event())) is not None
