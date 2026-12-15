"""Turn-taking voice chat. The microphone closes before inference and playback."""

from app import agent
from app.providers import voice
from app.providers.ai import Notice
from app.privacy import protect


def talk(cfg, history, stop, release, gate, post, status):
    if not cfg["speech"]:
        raise Notice("Enable Speak replies or turn off Conversation mode for dictation.")
    cfg = dict(
        cfg,
        direct_codex=True,
        style=cfg["style"]
        + " Voice conversation. Give a short spoken answer in one or two sentences. Use Devanagari for Hindi. No markdown.",
    )
    gate.check(
        "Microphone",
        f"Start voice chat? Whisper listens locally. After each pause, recognized chat and recent turns go to {cfg['provider']}. Ronnie speaks, then listens again. Never speak payment details. Stop or hide the panel to end.",
        stop,
        session_voice=True,
    )
    for _ in range(20):
        if stop.is_set() or release.is_set():
            return
        words = voice.listen(cfg, release, stop, status).strip()
        if stop.is_set() or release.is_set():
            return
        if not words:
            post("hint", "Voice chat ended after silence.")
            return
        if words.casefold().strip(" .!?।,") in (
            "stop",
            "stop listening",
            "end conversation",
            "cancel",
            "बस",
            "रुक जाओ",
            "बंद करो",
        ):
            return
        protect(words)
        if words.casefold().strip(" .!?") in (
            "ronnie, brave, whatsapp",
            "ronnie, brave, whatsapp. नमस्ते, आप कैसे हैं",
        ):
            post("hint", "I couldn't make that out. Please try again.")
            return
        post("heard", words)
        status("Thinking")
        reply = agent.run(words, cfg, history, stop, gate, lambda s: post("stream", s), status)
        if stop.is_set():
            return
        if isinstance(reply, agent.Chat):
            history = (
                history + [dict(role="user", content=words), dict(role="assistant", content=reply)]
            )[-8:]
        post("reply", (words, reply))
        if isinstance(reply, agent.Private):
            return
        voice.speak(reply, cfg, stop, status)
        if stop.wait(0.3):
            return
