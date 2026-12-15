"""Compare bilingual transcription on known synthetic prompts in memory."""

import sys
import time
from tests.voice_roundtrip import sample
from faster_whisper import WhisperModel

model = WhisperModel("models/" + sys.argv[1], device="cpu", compute_type="int8", cpu_threads=2)
for language, text in [
    ("en", "Hello Ronnie. How are you today?"),
    ("en", "Open Brave and open WhatsApp."),
    ("hi", "नमस्ते, आप कैसे हैं?"),
    ("hi", "मेरी स्क्रीन देखो।"),
]:
    audio = sample(text)
    for lang, hint in [
        (None, None),
        (None, "Ronnie, Brave, WhatsApp. नमस्ते, आप कैसे हैं?"),
        (language, None),
    ]:
        t = time.perf_counter()
        pieces, info = model.transcribe(
            audio, language=lang, initial_prompt=hint, beam_size=2, vad_filter=True
        )
        result = " ".join(p.text.strip() for p in pieces)
        print(
            info.language,
            lang,
            bool(hint),
            round(time.perf_counter() - t, 2),
            ascii(result),
            flush=True,
        )
