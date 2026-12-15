"""Ask the selected AI for a JSON answer: local Ollama, or ChatGPT through Codex.

Used by the command router and agent mode, so both work with either brain. Codex runs in
Ronnie's tool-free, read-only session: it only writes the JSON; Ronnie does the actions.
"""

import asyncio
import json
import re
import threading

from app.providers.ai import Notice, ollama_json
from app.providers.codex import SERVICE

BRAINS = ("Ollama", SERVICE)


def available(cfg):
    return cfg.get("provider") in BRAINS


def parse(text):
    """The first JSON object in a reply, ignoring ```json fences or chatter around it."""
    text = re.sub(r"```(?:json)?", "", text or "")
    start = text.find("{")
    while start != -1:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value
        except ValueError:
            pass
        start = text.find("{", start + 1)
    return {}


def _codex_json(system, prompt, stop, image=None, model=None):
    from app.providers import codex

    message = (
        f"{system}\n\n{prompt}\n\n"
        "Answer with the JSON object only. You are only writing a plan as text; "
        "Ronnie's own code performs it after the user approved it."
    )
    # The shared, already-running Codex connection: no start-up cost per request.
    reply = codex.WARM.run(lambda server: codex.plan_chat(server, message, image, model), stop)
    return parse(reply)


def ask_json(system, prompt, cfg, stop=None, image=None):
    """`image`: a base64 screenshot, used by ChatGPT only (the local model can't see)."""
    provider = cfg.get("provider")
    if provider == "Ollama":
        return asyncio.run(ollama_json(system, prompt, cfg.get("model", "")))
    if provider == SERVICE:
        return _codex_json(system, prompt, stop or threading.Event(), image, cfg.get("codex_model"))
    raise Notice("Choose Ollama or ChatGPT to let Ronnie plan tasks.")
