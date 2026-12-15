import threading
from concurrent.futures import ThreadPoolExecutor
import pythoncom
from win32com.client import Dispatch


def devices():
    import sounddevice as sd

    sapi = Dispatch("SAPI.SpVoice")
    try:
        outputs = [v.GetDescription() for v in sapi.GetAudioOutputs()]
    except pythoncom.com_error:
        outputs = []
    return (
        [f"{i} · {d['name']}" for i, d in enumerate(sd.query_devices()) if d["max_input_channels"]],
        [v.GetDescription() for v in sapi.GetVoices()],
        outputs,
    )


def speak(text, cfg, stop, status):
    if cfg.get("tts") == "Piper":
        from app.providers.speech import play

        return play(text, cfg, stop, status)
    pythoncom.CoInitialize()
    try:
        v = Dispatch("SAPI.SpVoice")
        for token in v.GetVoices():
            if token.GetDescription() == cfg["voice"]:
                v.Voice = token
        if cfg["output"] != "Default":
            v.AudioOutput = next(
                token for token in v.GetAudioOutputs() if token.GetDescription() == cfg["output"]
            )
        v.Rate = cfg["speed"]
        if stop.is_set():
            return
        v.Speak(text[:4000], 17)  # async, plain text
        speaking = False
        while not v.WaitUntilDone(25):
            if stop.is_set():
                v.Speak("", 3)
                break
            if not speaking and v.Status.RunningState == 2:
                status("Speaking")
                speaking = True
    finally:
        pythoncom.CoUninitialize()


_model = None
_model_name = None
_lock = threading.Lock()
# Only a transcript is computed during a pause. The caller owns the decision to use it.
_pending = ThreadPoolExecutor(max_workers=1, thread_name_prefix="local-whisper")


def preview(audio, cfg, stop, waking=False):
    return _pending.submit(transcribe, audio, cfg, stop, waking)


def warm_recognizer(mode):
    import numpy as np

    # No microphone access. Load the selected model before the first command.
    transcribe(
        np.zeros(16000, dtype=np.float32),
        dict(recognizer=mode, language="English"),
        threading.Event(),
    )


def listen(cfg, release, stop, status):
    import sounddevice as sd
    import numpy as np

    blocks = []
    candidate = None
    active = quiet = 0
    conversational = cfg.get("handsfree", False)
    device = None if cfg["mic"] == "Default" else int(cfg["mic"].split(" ")[0])
    if release.is_set() or stop.is_set():
        return ""
    with sd.InputStream(device=device, channels=1, dtype="float32", samplerate=16000) as stream:
        status("Listening")
        while (
            not release.is_set()
            and not stop.is_set()
            and len(blocks) < (1200 if conversational else 600)
        ):
            block = stream.read(800)[0]
            blocks.append(block)
            if conversational:
                level = float(np.sqrt(np.mean(block * block)))
                if level > 0.009:
                    if candidate is not None:
                        candidate.cancel()
                        candidate = None
                    active += 1
                    quiet = 0
                else:
                    quiet += 1
                if active >= 4 and quiet == 16:
                    candidate = preview(np.concatenate(blocks).flatten(), cfg, stop)
                if (active >= 4 and quiet >= 36) or (active < 4 and len(blocks) >= 300):
                    break
    if stop.is_set() or len(blocks) < 5:
        return ""
    if conversational and len(blocks) >= 1200 and quiet < 36 and not release.is_set():
        from app.providers.ai import Notice

        raise Notice(
            "Recording reached one minute. No command was run. Please try a shorter request."
        )
    status("Thinking")
    if conversational and active < 4:
        return ""
    if candidate is not None:
        result = candidate.result()
        return "" if stop.is_set() else result
    return transcribe(np.concatenate(blocks).flatten(), cfg, stop)


def model_dir(mode):
    from pathlib import Path
    import sys

    root = (
        Path(sys.executable).parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parents[2]
    )
    cache = Path.home() / ".cache/huggingface/hub"
    sizes = {"Fast": ["tiny"], "Accurate": ["medium", "small", "base", "tiny"]}.get(
        mode, ["small", "base", "tiny"]
    )
    for size in sizes:
        for folder in [
            root / "models" / size,
            *cache.glob(f"models--Systran--faster-whisper-{size}/snapshots/*"),
        ]:
            if all(
                (folder / name).is_file()
                for name in ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt")
            ):
                return str(folder)
    return "tiny"


def transcribe(audio, cfg, stop, waking=False):
    global _model, _model_name
    with _lock:
        if stop.is_set():
            return ""
        mode = cfg.get("recognizer", "Balanced")
        from app.providers.gpu import cuda_ready

        try:
            gpu = cuda_ready()
        except (OSError, RuntimeError, ImportError):
            gpu = False
        if _model_name == (mode, "cpu"):
            gpu = False
        for device in ("cuda", "cpu") if gpu else ("cpu",):
            try:
                if _model is None or _model_name != (mode, device):
                    from faster_whisper import WhisperModel

                    _model = None
                    _model = WhisperModel(
                        model_dir(mode),
                        device=device,
                        compute_type="int8_float16" if device == "cuda" else "int8",
                        cpu_threads=4,
                    )
                    _model_name = (mode, device)
                return _decode(audio, cfg, stop, waking, mode)
            except (RuntimeError, ValueError, OSError):
                if device == "cpu" or stop.is_set():
                    raise
                _model = None
                import logging

                logging.getLogger(__name__).warning(
                    "CUDA speech recognition failed, retrying on CPU", exc_info=True
                )


def _decode(audio, cfg, stop, waking, mode):
    language = {"Hindi": "hi", "English": "en"}.get(cfg["language"])
    options = dict(
        beam_size=1 if cfg.get("stop_prompt") else 2 if mode == "Fast" else 4,
        temperature=0.0,
        condition_on_previous_text=False,
        vad_filter=True,
    )
    if not language:
        # Whisper detects the language before consuming the lazy transcript.
        segments, info = _model.transcribe(audio, **options)
        if not info.duration_after_vad:
            return ""
        probabilities = dict(info.all_language_probs or [])
        if info.language in ("hi", "ur") or (
            info.language != "en" and probabilities.get("hi", 0) > 0.15
        ):
            language = "hi"
        elif info.language == "en":
            language = "en"
    prompt = cfg.get("stop_prompt")
    if language:
        if not prompt and language == "hi":
            prompt = "रॉनी, गूगल, यूट्यूब, ब्रेव।" if waking else "यूट्यूब, गूगल, ब्रेव। हिंदी में बातचीत।"
        elif not prompt and language == "en":
            prompt = "Brave, Google, YouTube, WhatsApp."
        segments, _ = _model.transcribe(audio, language=language, initial_prompt=prompt, **options)
    parts = []
    for segment in segments:
        if stop.is_set():
            return ""
        if segment.no_speech_prob >= (0.45 if waking else 0.75) or segment.avg_logprob <= (
            -0.85 if waking else -1.1
        ):
            return ""
        parts.append(segment.text.strip())
    transcript = " ".join(parts)
    if prompt and transcript.casefold().strip(" .।") == prompt.casefold().strip(" .।"):
        return ""
    return transcript
