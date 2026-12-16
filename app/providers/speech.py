"""Offline Piper, cached bilingual voices, interruptible PCM playback."""

import os
import re
import sys
import threading
from pathlib import Path
from functools import lru_cache
from app.providers.ai import Notice

root = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[2]
)
_lock = threading.Lock()
# The Hindi voice is CC BY-NC-SA 4.0 (non-commercial), so release builds don't ship it.
# Each user downloads it on first use straight from the Piper voices project, like
# scripts/voices.ps1 does for developers.
DOWNLOADED = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Ronnie" / "voices"
SOURCES = {
    "hi_IN-pratham-medium": "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "hi/hi_IN/pratham/medium/hi_IN-pratham-medium",
}


def voice_path(name):
    """The .onnx file of a Piper voice: bundled, already downloaded, or fetched now."""
    for folder in (root / "models/voices", DOWNLOADED):
        path = folder / (name + ".onnx")
        if path.is_file() and Path(str(path) + ".json").is_file():
            return path
    if name not in SOURCES:
        raise Notice("Piper voice files missing. Select Windows speech or run scripts/voices.ps1.")
    import httpx

    DOWNLOADED.mkdir(parents=True, exist_ok=True)
    try:
        for suffix in (".onnx.json", ".onnx"):
            target = DOWNLOADED / (name + suffix)
            part = target.with_name(target.name + ".part")
            with httpx.stream("GET", SOURCES[name] + suffix, follow_redirects=True, timeout=60) as r:
                r.raise_for_status()
                with open(part, "wb") as f:
                    for block in r.iter_bytes(1 << 16):
                        f.write(block)
            part.replace(target)
    except (httpx.HTTPError, OSError):
        raise Notice("Couldn't download the Hindi voice. Check the internet connection.")
    return DOWNLOADED / (name + ".onnx")


@lru_cache(maxsize=2)
def load_voice(path):
    """Keep both voices resident. Small CPU sessions avoid DirectML graph compilation."""
    import json
    import onnxruntime as ort
    from piper_tts import PiperVoice
    from piper_tts.voice import PiperConfig

    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(
        str(path), sess_options=options, providers=["CPUExecutionProvider"]
    )
    config = PiperConfig.from_dict(json.loads(Path(str(path) + ".json").read_text(encoding="utf8")))
    return PiperVoice(session=session, config=config)


def phrases(text):
    text = re.sub(r"https?://\S+|[*#_\x60]", " ", text).strip()
    for sentence in re.split(r"(?<=[.!?।])\s+|\n+", text[:2200]):
        for phrase in re.findall(r".{1,220}(?:\s+|$)|\S{1,220}", sentence.strip()):
            name = (
                "hi_IN-pratham-medium"
                if re.search(r"[\u0900-\u097F]", phrase)
                else "en_US-ljspeech-medium"
            )
            yield name, phrase.strip()


def chunks(text, speed=0):
    from piper_tts import SynthesisConfig

    options = SynthesisConfig(length_scale=max(0.65, 1.0 - speed * 0.045))
    for name, phrase in phrases(text):
        path = voice_path(name)
        with _lock:
            output = load_voice(path).synthesize(phrase, options)
            for chunk in output:
                yield chunk.sample_rate, chunk.audio_int16_array


def buffered(text, speed, stop):
    """Synthesize at most one chunk ahead while the output device plays the current one."""
    from concurrent.futures import ThreadPoolExecutor

    audio = chunks(text, speed)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="piper") as worker:
        try:
            pending = worker.submit(next, audio, None)
            while not stop.is_set():
                item = pending.result()
                if item is None or stop.is_set():
                    return
                pending = worker.submit(next, audio, None)
                yield item
        finally:
            worker.submit(audio.close).result()


def play(text, cfg, stop, status):
    import sounddevice as sd

    output = cfg.get("speaker", "Default")
    device = None if output == "Default" else int(output.split(" ")[0])
    if stop.is_set():
        return
    stream = None
    try:
        for rate, samples in buffered(text, cfg["speed"], stop):
            if stop.is_set():
                return
            if stream is None:
                stream = sd.OutputStream(
                    device=device, samplerate=rate, channels=1, dtype="int16", latency=0.08
                )
                stream.start()
                status("Speaking")
            for i in range(0, len(samples), 640):
                if stop.is_set():
                    return
                stream.write(samples[i : i + 640])
        if stream:
            stream.stop()
    finally:
        if stream:
            if stop.is_set():
                stream.abort()
            stream.close()


def warm_voice():
    """Prepare both voices in a worker without opening an audio device."""
    try:
        for _ in chunks("Hello. नमस्ते।"):
            pass
    except Exception:
        import logging

        logging.getLogger(__name__).warning("Voice warmup failed", exc_info=True)
