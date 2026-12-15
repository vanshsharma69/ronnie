"""Opt-in live test with synthetic speech only. No real microphone or playback."""

from unittest.mock import patch
import time
import threading
import numpy as np
from app.providers.speech import chunks
from app.providers import codex, voice
from app.dialogue import talk
import sys


def sample(text):
    pcm = []
    for rate, data in chunks(text):
        points = np.arange(0, len(data), rate / 16000)
        pcm.extend(np.interp(points, np.arange(len(data)), data) / 32768)
    return np.concatenate([pcm, np.zeros(16000)]).astype(np.float32)


class Stream:
    audio = None

    def __init__(self, **kwargs):
        pass

    def __enter__(self):
        self.blocks = iter(
            np.split(self.audio[: len(self.audio) // 800 * 800], len(self.audio) // 800)
        )
        return self

    def read(self, n):
        return next(self.blocks, np.zeros(800, dtype=np.float32)).reshape(-1, 1), False

    def __exit__(self, *_):
        pass


def main(live):
    start = time.perf_counter()
    stop = threading.Event()
    release = threading.Event()
    cfg = dict(
        provider=codex.SERVICE,
        style="",
        speech=True,
        mic="Default",
        language="Auto",
        handsfree=True,
        tts="Piper",
        speed=0,
    )
    for language, phrase in [
        ("English", "Hello Ronnie. How are you today?"),
        ("Hindi", "नमस्ते, आप कैसे हैं?"),
    ]:
        Stream.audio = sample(phrase)
        with patch("sounddevice.InputStream", Stream):
            t = time.perf_counter()
            result = voice.listen(cfg, release, stop, lambda s: None)
            print(language, ascii(result), round(time.perf_counter() - t, 2), flush=True)
    if not live:
        return

    class Gate:
        def check(self, category, *args, **kw):
            if category not in ("Microphone", "External AI"):
                raise PermissionError

    input_audio = iter([sample("What is two plus two?"), sample("And what is three plus three?")])
    Stream.audio = next(input_audio)
    times = []

    def post(k, v):
        if k == "heard":
            times.append(time.perf_counter())
            print(k, ascii(v), flush=True)
        if k == "reply":
            print(
                k,
                ascii(v[1][:120]),
                "response",
                round(time.perf_counter() - times[-1], 2),
                flush=True,
            )

    def synth(text, cfg, stop, status):
        audio = sample(text)
        print(
            "audio seconds",
            round(len(audio) / 16000 - 1, 2),
            "total",
            round(time.perf_counter() - times[-1], 2),
            flush=True,
        )
        if len(times) == 2:
            stop.set()
        else:
            Stream.audio = next(input_audio)

    cfg["conversation"] = codex.Conversation()
    try:
        with patch("sounddevice.InputStream", Stream), patch.object(voice, "speak", synth):
            talk(cfg, [], stop, release, Gate(), post, lambda s: None)
        assert len(times) == 2
    finally:
        cfg["conversation"].close()
        cfg["conversation"].worker.join(3)
    print("complete", round(time.perf_counter() - start, 2))


if __name__ == "__main__":
    main("--live" in sys.argv)
