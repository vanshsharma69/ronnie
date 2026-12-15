"""Local synthetic audio benchmark. No microphone, no speaker output."""

from win32com.client import Dispatch
import time
from pathlib import Path
import tempfile
import os
import wave
import numpy as np

with tempfile.TemporaryDirectory() as folder:
    file = str(Path(folder) / "synthetic.wav")
    sapi = Dispatch("SAPI.SpVoice")
    stream = Dispatch("SAPI.SpFileStream")
    stream.Format.Type = 18
    stream.Open(file, 3, False)
    sapi.AudioOutputStream = stream
    t = time.monotonic()
    sapi.Speak("Hello Ronnie. Please tell me the time.", 16)
    stream.Close()
    print("SAPI to wave seconds", time.monotonic() - t, flush=True)
    with wave.open(file, "rb") as data:
        print(data.getparams())
        assert (data.getframerate(), data.getnchannels(), data.getsampwidth()) == (16000, 1, 2)
        pcm = (
            np.frombuffer(data.readframes(data.getnframes()), dtype="<i2").astype(np.float32)
            / 32768
        )
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    from faster_whisper import WhisperModel

    t = time.monotonic()
    model = WhisperModel("models/tiny", device="cpu", compute_type="int8", cpu_threads=2)
    print("load", time.monotonic() - t, flush=True)
    for attempt in range(2):
        t = time.monotonic()
        segments, info = model.transcribe(pcm, beam_size=1, vad_filter=True)
        print(info.language, " ".join(s.text for s in segments), time.monotonic() - t, flush=True)
