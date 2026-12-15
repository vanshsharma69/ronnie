from app.integrations.cloud import Cloud, rank
from app.providers.ai import Notice
import pytest
import threading


def test_bad_host():
    with pytest.raises(Notice):
        Cloud().login(
            "https://demo.supabase.co.evil", "sb_publishable_fake", "", "", threading.Event()
        )


def test_rank():
    rows = [dict(payload=dict(text=t)) for t in ("music", "yellow companion")]
    assert rank("yellow", rows)[0][1] == rows[1]
    rows[0]["memory_embeddings"] = {"embedding": "[1,0]"}
    assert rank("yellow", rows, [1, 0])[0][1] == rows[0]


def test_offline():
    with pytest.raises(Notice):
        Cloud().call("GET", "memories")
