"""Opt-in voice triggers, both checked on this device with local Whisper.

Wake word: while Ronnie is idle, listen for "Ronnie" or "Hey Ronnie".
Voice stop: while Ronnie is working or speaking, listen only for "stop", "cancel this",
"abort", "ruko" and similar short phrases, and cancel the task when heard.

Audio stays in RAM. A short burst of sound is transcribed only when the microphone level
rises above the room's background noise. Nothing is sent anywhere, and the microphone is
released while Ronnie itself is listening, or when muted or paused.
"""

import re
import threading
from collections import deque

RATE = 16000
BLOCK = 1600  # 100 ms
_NAME = r"ronnie|ronny|रोनी|रॉनी|रोनि"
_WAKE = re.compile(rf"(?<![a-z])({_NAME})(?=$|[\s,.!?।:;–—-])", re.I)
_LEAD = {"hey", "hi", "hello", "ok", "okay", "yo", "oh", "हे", "हाय", "ओके"}
_STRIP = " \t,.!?।:;-–—\"'"


def match(text):
    """Return what was said after the wake word ("" if nothing), or None if no wake word.

    The name must open the phrase ("Ronnie, volume up", "hey Ronnie") so that merely
    mentioning Ronnie mid-sentence does not trigger it.
    """
    found = _WAKE.search(text or "")
    if not found:
        return None
    before = [w.strip(_STRIP).lower() for w in text[: found.start()].split()]
    if any(w and w not in _LEAD for w in before) or len(before) > 2:
        return None
    return text[found.end() :].strip(_STRIP)


_STOP = re.compile(
    rf"(?:(?:hey|ok|okay) )?(?:(?:{_NAME}) )?(?:please )?(?:"
    # English: "stop", "cancel this task", "abort that", "close this", "stop talking"
    r"(?:stop|cancel|abort|close|end|quit|kill|halt)"
    r"(?: it| this| that| the| this one| that one| task| process| everything| all| now| please"
    r"| talking| speaking| right now| immediately)*"
    r"|(?:that's |that is )?enough|never ?mind|shut up|be quiet|quiet|hold on|wait"
    # Hinglish / Hindi
    r"|ruko|ruk jao|bas|bas karo|band karo|rehne do|chhodo|chup|chup karo|cancel karo|stop karo"
    r"|रुको|रुक जाओ|बस|बस करो|बंद करो|रहने दो|छोड़ो|चुप|चुप करो"
    r")(?: please| now)?",
)


def is_stop(text):
    """True only when the whole phrase is a stop request, so Ronnie's own speech or a
    sentence that merely contains "stop" does not cancel anything."""
    said = re.sub(r"[,.!?।:;\"“”]", " ", (text or "").casefold().replace("’", "'"))
    said = re.sub(r"\s+", " ", said).strip()
    return bool(said) and _STOP.fullmatch(said) is not None


class WakeWord:
    """Background listener with two modes, chosen fresh for every phrase.

    `ready()` true: wake mode, `on_wake(rest)` gets the words after the name.
    `stop_ready()` true: stop mode, `on_stop()` is called for "stop", "cancel this"…
    Both are called from the listener thread. With neither true the microphone is released.
    """

    def __init__(
        self,
        on_wake,
        ready,
        mic=lambda: "Default",
        language=lambda: "Auto",
        on_stop=lambda: None,
        stop_ready=lambda: False,
        recognizer=lambda: "Balanced",
    ):
        self.on_wake = on_wake
        self.ready = ready
        self.on_stop = on_stop
        self.stop_ready = stop_ready
        self.mic = mic
        self.language = language
        self.recognizer = recognizer
        self.error = None
        self._closed = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive() and self._closed.is_set():
            self._thread.join(timeout=0.15)
            if self._thread.is_alive():
                self._closed.clear()
                return
        if self._thread and self._thread.is_alive():
            return
        self._closed.clear()
        self._thread = threading.Thread(target=self._run, name="wake-word", daemon=True)
        self._thread.start()

    def close(self):
        self._closed.set()

    def _run(self):
        while not self._closed.is_set():
            if not self._mode():
                self._closed.wait(0.3)
                continue
            try:
                self._listen()
                self.error = None
            except Exception as e:  # mic unplugged, access denied, model missing…
                self.error = e
                self._closed.wait(5)

    def _mode(self):
        return "wake" if self.ready() else "stop" if self.stop_ready() else None

    def _active(self):
        return not self._closed.is_set() and self._mode() is not None

    def _listen(self):
        import numpy as np
        import sounddevice as sd

        mic = self.mic()
        device = None if mic == "Default" else int(mic.split(" ")[0])
        with sd.InputStream(
            device=device, channels=1, dtype="float32", samplerate=RATE, blocksize=BLOCK
        ) as stream:
            pre = deque(maxlen=3)  # keep 300 ms before speech starts
            speech, quiet, loud, floor = [], 0, 0, 0.004
            from app.providers.voice import preview

            candidate = None
            listening_for = self._mode()
            while self._active() and self._mode() == listening_for:
                block = stream.read(BLOCK)[0][:, 0].copy()
                level = float(np.sqrt(np.mean(block * block)))
                threshold = max(0.01, floor * 3)
                if not speech:
                    if level > threshold:
                        speech, quiet, loud = list(pre) + [block], 0, 1
                    else:
                        floor = 0.95 * floor + 0.05 * level
                        pre.append(block)
                    continue
                speech.append(block)
                if level > threshold:
                    if candidate is not None:
                        candidate.cancel()
                        candidate = None
                    quiet, loud = 0, loud + 1
                else:
                    quiet += 1
                stopping = listening_for == "stop"
                if not stopping and quiet == 8 and loud >= 3:
                    candidate = preview(
                        np.concatenate(speech),
                        dict(language=self.language(), recognizer=self.recognizer()),
                        self._closed,
                        waking=True,
                    )
                capped = len(speech) >= (40 if stopping else 300)
                if not capped and quiet < (6 if stopping else 18):
                    continue
                if capped and not stopping:
                    break  # Never dispatch a partial wake command.
                audio, speech = np.concatenate(speech), []
                pre.clear()
                if loud < 3:  # under ~0.3 s of sound: a click or a knock
                    continue
                mode = self._mode()
                if mode != listening_for:
                    break
                if mode == "stop":
                    # Stop phrases are short; a 4 s stream is Ronnie's own voice or a TV.
                    if not capped and is_stop(self._transcribe(audio, "Stop. Cancel. Ruko.")):
                        if self._mode() == "stop":
                            self.on_stop()
                            break
                    continue
                if mode == "wake":
                    # Release the device before decoding, including when muted mid-decode.
                    stream.stop()
                    rest = match(
                        candidate.result()
                        if candidate is not None
                        else self._transcribe(audio, None)
                    )
                    if rest is None or not self._active() or self._mode() != "wake":
                        return
                    self.on_wake(rest)
                    break
        self._closed.wait(2)  # give Ronnie time to become busy before listening again

    def _transcribe(self, audio, prompt):
        from app.providers.voice import transcribe

        return transcribe(
            audio,
            dict(language=self.language(), recognizer=self.recognizer(), stop_prompt=prompt),
            self._closed,
            waking=True,
        )
