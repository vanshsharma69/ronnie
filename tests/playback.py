"""Brief audible Windows test. No recording."""

import time
from threading import Event, Timer
from app.providers.voice import speak

stop = Event()
started = []


def status(s):
    started.append(time.perf_counter())
    Timer(0.35, stop.set).start()


t = time.perf_counter()
speak(
    "Hello. This is a short test of the stop speaking control.",
    dict(voice="Default", output="Default", speed=0),
    stop,
    status,
)
end = time.perf_counter()
assert started and stop.is_set()
print("SAPI playing after", round(started[0] - t, 3), "s; returned after", round(end - t, 3), "s")
