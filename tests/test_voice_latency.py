from unittest.mock import patch, Mock
import threading
import numpy as np

from app.providers import speech, voice, wake


def test_language_changes_per_sentence():
    assert [name for name, _ in speech.phrases("Hello there! नमस्ते। How are you?")] == [
        "en_US-ljspeech-medium",
        "hi_IN-pratham-medium",
        "en_US-ljspeech-medium",
    ]


def test_wake_drops_partial_command():
    heard = []
    listener = wake.WakeWord(heard.append, lambda: True)
    listener._closed.wait = Mock()
    samples = iter([1] * 6 + [0] * 11 + [1] * 5 + [0] * 18)
    with patch("sounddevice.InputStream") as stream, patch.object(voice, "preview") as start:
        stream.return_value.__enter__.return_value.read.side_effect = lambda n: (
            np.full((n, 1), next(samples), dtype=float),
            False,
        )
        first, last = Mock(), Mock()
        first.result.return_value = "Ronnie search Google"
        last.result.return_value = "Ronnie search Google for maps"
        start.side_effect = [first, last]
        listener._listen()
        first.cancel.assert_called_once()
        first.result.assert_not_called()
        assert heard == ["search Google for maps"]


def test_prefetch_closes_on_cancel():
    stop = threading.Event()
    closed = threading.Event()

    def chunks(*args):
        try:
            yield 1, 2
            yield 3, 4
        finally:
            closed.set()

    with patch.object(speech, "chunks", chunks):
        output = speech.buffered("Hello", 0, stop)
        assert next(output) == (1, 2)
        stop.set()
        assert not list(output)
        assert closed.is_set()
