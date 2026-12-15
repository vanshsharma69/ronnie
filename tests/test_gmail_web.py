import threading
from unittest.mock import Mock, patch

import pytest

from app import tasks
from app.integrations.gmail_web import Watcher, unread_from_title


@pytest.mark.parametrize(
    "title, count",
    [
        ("Inbox (745) - someone@gmail.com - Gmail", 745),
        ("Inbox (1,204) - someone@gmail.com - Gmail - Brave", 1204),
        ("Inbox - someone@gmail.com - Gmail", 0),
        ("Primary (3) - someone@gmail.com - Gmail", 3),
        ("Your invoice - someone@gmail.com - Gmail", None),
        ("Starred (2) - someone@gmail.com - Gmail", None),
        ("Inbox (5) - Outlook", None),
        ("YouTube", None),
        ("", None),
    ],
)
def test_unread_from_title(title, count):
    assert unread_from_title(title) == count


def test_watcher_alerts_only_when_count_rises():
    alert = Mock()
    w = Watcher(alert, lambda: True)
    w.check(10)  # first look is the baseline
    alert.assert_not_called()
    w.check(10)
    w.check(8)  # read some mail
    alert.assert_not_called()
    w.check(None)  # Gmail tab closed: keep the last count
    w.check(11)
    alert.assert_called_once_with(3, 11)


def ctx(**cfg):
    return tasks.Ctx(cfg, Mock(), threading.Event())


@pytest.mark.parametrize(
    "said, read, unread_only",
    [
        ("open Gmail", False, False),
        ("Ronnie, open my email", False, False),
        ("gmail kholo", False, False),
        ("read my emails", True, False),
        ("check my new mail", True, True),
        ("any new emails?", True, True),
        ("do I have new mail", True, True),
        ("read unread emails", True, True),
    ],
)
def test_mail_commands_use_brave(said, read, unread_only):
    with patch.object(tasks, "web_gmail", return_value="ok") as web:
        p = tasks.understand(said, ctx(client=""))
        assert p is not None and p.kind == "run"
        p.call()
    web.assert_called_once()
    assert web.call_args.kwargs.get("read", False) == read
    assert web.call_args.kwargs.get("unread_only", False) == unread_only


def test_mail_commands_defer_to_google_api_when_set_up():
    assert tasks.mail_request("read my emails", ctx(client="C:/x.json")) is None
