"""Live mode: a hands-free voice conversation where Ronnie sees your screen and can act.

Each time you speak, Ronnie looks at the screen and answers aloud, then listens again,
until you say "stop" / "end live mode" or press End. With ChatGPT (Codex) it sends a
downscaled screenshot; with Ollama (no vision) it sends the front window's title and the
names of its buttons, boxes and text. Asked to *do* something, it runs agent mode.

Privacy: if the front window looks like a payment, banking or password page, the screen
is not shared that turn. Audio stays on the laptop (Whisper); nothing is saved.
"""

import asyncio
import base64
import json
import re
import threading
import time

from app import agent_mode
from app.privacy import protect, sensitive
from app.providers import voice
from app.providers.ai import Notice, ollama_json
from app.providers.codex import SERVICE

MAX_MINUTES = 30
IDLE_MINUTES = 5
END_PHRASES = {
    "stop", "stop it", "stop live", "stop live mode", "end", "end live", "end live mode",
    "end the conversation", "end conversation", "close the conversation", "close conversation",
    "close live mode", "exit live mode", "that's all", "that is all", "bye", "goodbye",
    "bye ronnie", "goodbye ronnie", "thank you that's all", "bas", "bas karo", "band karo",
    "बस", "बंद करो", "रुक जाओ",
}

SYSTEM = """You are Ronnie, a friendly voice assistant on the user's Windows laptop, in live mode.
You can see the user's screen{how}. Help in real time: explain what's on screen, answer
questions about it, guide them step by step, or do the job for them.

Reply with JSON only: {{"say": "<what to say aloud>", "do": "<task for Ronnie's hands, or empty>"}}
- "say": one to three short spoken sentences. LANGUAGE: if the user spoke English, reply in
  English; only if they spoke Hindi or Hinglish, reply in that (Hindi in Devanagari).
  No markdown, no lists. Refer to things on screen by their visible names. Never invent or
  guess the user's name. Describe only what the screen information actually shows.
- "do": only when the user asks you to act ("click it", "do it for me", "open X", "type this",
  "fill this in"). Write one clear, complete task, e.g. "click the Save button in Notepad",
  "go to youtube and search for lo-fi music". Otherwise "".
Never read out passwords, card numbers or OTPs. Never buy, pay or send money."""


def is_end(words):
    said = words.casefold().strip(" .!?।,")
    said = said.removeprefix("ronnie ").removeprefix("ronnie, ").strip()
    return said in END_PHRASES


# What Ronnie sees ---------------------------------------------------------------


# A whole screen is checked for clear signs of a payment, banking or password page; the
# general chat filter is too broad here (a code editor or a news page often trips it).
PRIVATE_PAGE = re.compile(
    r"(?i)\b(?:card ?number|name on card|cvv|cvc|expiry date|valid thru|one[- ]time password|otp|"
    r"upi pin|enter (?:your )?pin|net ?banking|internet banking|account number|ifsc|"
    r"payment(?: method| details| options)?|checkout|pay now|place (?:your )?order|"
    r"password|passcode|sign in to your bank|wallet balance)\b|₹\s?\d"
)


def private_page(title, names):
    return bool(PRIVATE_PAGE.search(title)) or any(PRIVATE_PAGE.search(n) for n in names)


def screen_text(budget=2.5):
    """(title, text description, looks_private) of the front window."""
    from app.automation.windows import bounded

    agent_mode.TARGET["hwnd"] = None
    try:
        title, items = bounded(agent_mode.read_screen, 50, budget, timeout=budget + 1.2)
    except TimeoutError:
        # The app isn't answering UI Automation: carry on with just its title.
        title = agent_mode.front_title()
        return title, f"Window: {title}\n(its controls couldn't be read)", private_page(title, [])
    text = agent_mode.describe(title, items)
    return title, text, private_page(title, [name for _, name, _ in items])


# Where the last screenshot came from, so a "click_at x,y" on it maps back to the screen.
SHOT = {}


def screenshot(max_width=1280, quality=72):
    """Base64 JPEG of the monitor the front window is on, scaled to `max_width`.

    1280 px JPEG is ~3x smaller than a full-size PNG and measured faster end to end, while
    the text on screen stays readable for the model. Falls back to PNG if Qt can't encode.
    """
    import mss
    import mss.tools
    import numpy as np
    import win32gui as gui

    h = agent_mode.front_window()
    with mss.mss() as shot:
        monitor = shot.monitors[1]
        if h:
            left, top, right, bottom = gui.GetWindowRect(h)
            cx, cy = (left + right) // 2, (top + bottom) // 2
            for m in shot.monitors[1:]:
                if m["left"] <= cx < m["left"] + m["width"] and m["top"] <= cy < m["top"] + m["height"]:
                    monitor = m
        grab = shot.grab(monitor)
    SHOT.clear()
    SHOT.update(left=monitor["left"], top=monitor["top"], width=grab.width, height=grab.height)
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QImage

        raw = grab.bgra
        image = QImage(raw, grab.width, grab.height, grab.width * 4, QImage.Format_RGB32)
        if grab.width > max_width:
            image = image.scaledToWidth(max_width, Qt.SmoothTransformation)
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.WriteOnly)
        if image.save(buffer, "JPEG", quality):
            SHOT.update(image_width=image.width(), image_height=image.height())
            return base64.b64encode(bytes(data)).decode()
    except Exception:
        pass
    step = max(1, -(-grab.width // max_width))  # ceiling division
    pixels = np.frombuffer(grab.rgb, np.uint8).reshape(grab.height, grab.width, 3)[::step, ::step]
    pixels = np.ascontiguousarray(pixels)
    SHOT.update(image_width=pixels.shape[1], image_height=pixels.shape[0])
    png = mss.tools.to_png(pixels.tobytes(), (pixels.shape[1], pixels.shape[0]))
    return base64.b64encode(png).decode()


def to_screen(x, y):
    """Screenshot pixel (x, y) → screen pixel, using the last screenshot's geometry."""
    if not SHOT.get("image_width"):
        raise Notice("I need to look at the screen before clicking a spot on it.")
    sx = SHOT["width"] / SHOT["image_width"]
    sy = SHOT["height"] / SHOT["image_height"]
    x = min(max(0, float(x)), SHOT["image_width"] - 1)
    y = min(max(0, float(y)), SHOT["image_height"] - 1)
    return int(SHOT["left"] + x * sx), int(SHOT["top"] + y * sy)


# Speaking early ------------------------------------------------------------------


_SAY = re.compile(r'"say"\s*:\s*"((?:[^"\\]|\\.)*)("?)', re.S)
_SENTENCE_END = re.compile(r"[.!?।](?=\s)|[.!?।]$")


def partial_say(text):
    """(say_so_far, finished) from a JSON reply that is still streaming in."""
    m = _SAY.search(text or "")
    if not m:
        return "", False
    raw = m.group(1)
    # Drop an escape sequence that hasn't fully arrived yet: a lone trailing backslash
    # or a partial \uXXXX. (An even run of backslashes is complete "\\\\" text.)
    tail = re.search(r"(\\+)(u[0-9a-fA-F]{0,3})?$", raw)
    if tail and len(tail.group(1)) % 2 == 1:
        raw = raw[: tail.end(1) - 1]
    try:
        value = json.loads('"' + raw + '"')
    except ValueError:
        value = raw.replace('\\"', '"').replace("\\n", " ")
    return value, bool(m.group(2))


class Early:
    """Speaks the "say" part of a streaming ChatGPT reply sentence by sentence, so Ronnie
    starts talking ~1 s sooner instead of waiting for the whole JSON (and the steps)."""

    def __init__(self, loop):
        self.loop = loop
        self.queue = asyncio.Queue()
        self.sent = 0  # characters of "say" already queued
        self.spoken = ""
        self.blocked = False
        self.closed = False

    def _put(self, item):
        self.loop.call_soon_threadsafe(self.queue.put_nowait, item)

    def feed(self, text):
        """Called (from the Codex thread) with the whole reply so far."""
        if self.blocked or self.closed:
            return
        say, finished = partial_say(text)
        rest = say[self.sent:]
        ends = [m.end() for m in _SENTENCE_END.finditer(rest)]
        upto = len(rest) if finished else (ends[-1] if ends else 0)
        if not upto:
            return
        chunk = rest[:upto].strip()
        if chunk and sensitive(chunk):
            self.blocked = True  # the final answer decides what to say instead
            return
        self.sent += upto
        if chunk:
            self.spoken += rest[:upto]
            self._put(chunk)

    def finish(self, say):
        """The full answer is in: queue whatever wasn't spoken yet, then stop."""
        if not self.closed:
            if not self.sent:
                rest = say
            elif say.startswith(self.spoken):
                rest = say[len(self.spoken):]
            else:
                # The answer was replaced (private content found later): say the
                # replacement. Otherwise it's the same answer parsed differently.
                rest = say if self.blocked else ""
            if rest.strip():
                self._put(rest.strip())
        self.close()

    def close(self):
        if not self.closed:
            self.closed = True
            self._put(None)


class _WarmChat:
    """Looks like a Codex server to `plan_chat`, but runs each chat on the shared, already
    running connection (no start-up cost) and gives up when Esc or stop is pressed."""

    def __init__(self, stop):
        self.stop = stop

    async def chat(self, *args, **kwargs):
        from app.providers import codex

        return await codex.WARM.arun(lambda s: s.chat(*args, **kwargs), self.stop)


# Thinking -----------------------------------------------------------------------


def _prompt(words, history, title, text, hidden):
    past = "\n".join(f"{m['role']}: {m['content']}" for m in history[-8:]) or "(start)"
    seen = (
        "The screen is hidden this turn because it looks like a payment, banking or password page."
        if hidden
        else f"Front window: {title}\n{text}"
    )
    return f"Conversation so far:\n{past}\n\nScreen now:\n{seen}\n\nUser just said: {words}\nYour JSON:"


# ChatGPT also writes the steps in the same answer, so Ronnie can act without a second
# planning round trip. (The small local model only names the task; agent mode plans it.)
CODEX_STEPS = """
When you set "do", also add "steps": the exact plan for Ronnie's hands, a list of
{"action": "...", "arg": "..."} using these actions:
- "ronnie": a Ronnie command: "open notepad", "open <app>", "open youtube", "open <website>",
  "search google for <words>", "play <song> on youtube", "volume up"
- "wait": seconds, e.g. "1"   - "type": text to type   - "press": keys, e.g. "enter", "ctrl+l"
- "click": the exact visible name of a button, link or box on screen
- "click_at": "x,y" pixel position in the attached screenshot, for things without a
  name (icons, canvas, pictures). Prefer "click" when the thing has a visible name.
- "double_click_at" / "right_click_at": the same, double or right click
- "scroll": "down" or "up", optionally with an amount, e.g. "down 5"
- "run": one PowerShell command (the user approves it)
- "say": the short final message for the user; always the last step
Open apps and sites with "ronnie" then "wait" "1". Click a box before typing into it if it
isn't focused. After typing in a search box, "press" "enter"."""


async def _think_codex(
    server, words, history, title, text, hidden, image=None, model=None, emit=None
):
    from app.brain import parse
    from app.providers.codex import plan_chat

    if hidden:
        image = None  # never send a payment, banking or password page
    elif image is None:
        image = await asyncio.to_thread(screenshot)
    system = SYSTEM.format(how=" (a screenshot is attached, plus the front window's controls)")
    message = f"{system}\n{CODEX_STEPS}\n\n{_prompt(words, history, title, text, hidden)}"
    if emit is None:
        return parse(await plan_chat(server, message, image, model))
    return parse(await plan_chat(server, message, image, model, emit))


async def _think_ollama(cfg, words, history, title, text, hidden):
    system = SYSTEM.format(how=" as text: the front window's title and the names of its controls")
    return await ollama_json(system, _prompt(words, history, title, text, hidden), cfg.get("model", ""))


# The session --------------------------------------------------------------------


# Only actions aimed at something on screen go to the AI ("search this", "close that");
# "what time is it" is still Ronnie's own clock.
ACTING = re.compile(
    r"\b(?:search|google|look up|find|open|close|play|click|type|copy|send|save|delete|kholo|band)\b"
)
POINTING = re.compile(r"\b(?:this|that|these|those|it|here|there|ye|yeh|woh|isko|usko|isse)\b")

PAUSE_PHRASES = {
    "pause", "pause live", "pause live mode", "stop looking", "don't look", "do not look",
    "hold on", "wait", "one second", "give me a minute", "ruko ek minute", "ek minute",
}
RESUME_PHRASES = {
    "resume", "resume live", "resume live mode", "continue", "carry on", "you can look",
    "look again", "start looking", "i'm back", "im back", "back", "chalo", "shuru karo",
}


def _plain(words):
    said = words.casefold().strip(" .!?।,")
    return said.removeprefix("ronnie, ").removeprefix("ronnie ").strip()


def run(cfg, gate, stop, release, post, status):
    provider = cfg.get("provider")
    if provider not in ("Ollama", SERVICE):
        raise Notice("Live mode needs Ollama or ChatGPT. Say “switch to Ollama” first.")
    if not cfg.get("speech", True):
        raise Notice("Turn on Speak replies in Settings → Voice for live mode.")
    online = provider == SERVICE
    gate.check("Microphone", "Live mode: listen until you say stop", stop, pressed=True)
    gate.check(
        "External screen" if online else "Screen",
        "Start live mode?\n\nRonnie keeps listening (Whisper, on this laptop) and looks at your "
        "screen each time you speak"
        + (
            ": a screenshot and the front window's control names go to ChatGPT with what you said."
            if online
            else ". Window titles and control names stay on this laptop with Ollama."
        )
        + "\n\nPayment and password pages aren't shared. Say “pause” to stop Ronnie looking, Esc to stop an answer, "
        "“stop” or the live shortcut to finish.",
        stop,
    )
    post("live", True)
    try:
        return asyncio.run(Session(cfg, gate, stop, release, post, status).run())
    finally:
        post("live", False)


class Either:
    """Set when any of the events is: the session's stop, or this turn's Esc."""

    def __init__(self, *events):
        self.events = events

    def is_set(self):
        return any(e.is_set() for e in self.events)

    def wait(self, timeout=None):
        end = None if timeout is None else time.monotonic() + timeout
        while not self.is_set():
            if end is not None and time.monotonic() >= end:
                return False
            time.sleep(0.05)
        return True


class Session:
    """One live conversation. The brain can change mid-session ("switch to Ollama")."""

    def __init__(self, cfg, gate, stop, release, post, status):
        self.cfg, self.gate, self.stop, self.release = dict(cfg), gate, stop, release
        self.post, self.status = post, status
        self.provider = cfg.get("provider")
        self.server = None  # ChatGPT session, opened when first needed
        self.stack = None
        self.history = []
        self.agent_ok = False
        self.paused = False
        self.options, self.other = (), None  # numbered choices offered last turn
        self.screen_ok = {"Ollama": True, SERVICE: self.provider == SERVICE}
        self.switched = None
        self.turn = cfg.get("live_turn") or threading.Event()  # Esc: abort this turn only
        self.now = Either(self.stop, self.turn)

    # helpers ------------------------------------------------------------------
    async def say(self, text):
        if not hasattr(self, "speaking"):
            self.speaking = asyncio.Lock()  # one sentence at a time, never two voices
        async with self.speaking:
            if text and not self.now.is_set():
                await asyncio.to_thread(voice.speak, text, self.cfg, self.now, self.status)

    async def abortable(self, coro):
        """Await `coro`, but give up as soon as Esc or stop is pressed."""
        task = asyncio.ensure_future(coro)
        while not task.done():
            if self.now.is_set():
                task.cancel()
                raise Aborted
            await asyncio.sleep(0.05)
        return task.result()

    def brain_cfg(self):
        return dict(self.cfg, provider=self.provider)

    async def codex(self):
        """ChatGPT through the shared warm connection; Esc or stop interrupts a turn."""
        if self.server is None:
            self.server = _WarmChat(self.now)
        return self.server

    def remote(self, kind, value=None):
        """Ronnie commands run inside live mode report back here."""
        if kind == "provider":
            self.switched = value
        if kind == "live":
            return  # already live
        hook = self.cfg.get("remote")
        if hook:
            hook(kind, value)

    # the loop -----------------------------------------------------------------
    async def run(self):

        try:
            return await self.loop()
        finally:
            if self.stack is not None:
                await self.stack.aclose()

    async def loop(self):
        heard_cfg = dict(self.cfg, handsfree=True)
        started = last_voice = time.monotonic()
        name = "ChatGPT" if self.provider == SERVICE else "Ollama"
        await self.say(f"Live mode is on with {name}. I'm watching your screen. What do you need?")
        while not self.stop.is_set():
            if time.monotonic() - started > MAX_MINUTES * 60:
                await self.say("Live mode has been on for half an hour, so I'm ending it.")
                return "Live mode ended after 30 minutes."
            if time.monotonic() - last_voice > IDLE_MINUTES * 60:
                await self.say("I haven't heard anything for a while, so I'm ending live mode.")
                return "Live mode ended after 5 quiet minutes."
            self.release.clear()
            words = (await asyncio.to_thread(voice.listen, heard_cfg, self.release, self.stop, self.status)).strip()
            if self.stop.is_set():
                break
            if not words:
                continue  # silence: keep listening
            last_voice = time.monotonic()
            if is_end(words):
                self.post("heard", words)
                await self.say("Okay, ending live mode.")
                return "Live mode ended."
            said = _plain(words)
            if self.paused:
                if said in RESUME_PHRASES:
                    self.paused = False
                    self.post("heard", words)
                    self.post("hint", "Live mode resumed: Ronnie can see your screen again.")
                    await self.say("I'm back. I can see your screen again.")
                continue  # while paused, only "resume" or "stop" count
            if said in PAUSE_PHRASES:
                self.paused = True
                self.post("heard", words)
                self.post("hint", "Live mode paused: Ronnie isn't looking. Say “resume” to continue.")
                await self.say("Paused. I won't look at your screen until you say resume.")
                continue
            try:
                protect(words)
            except Notice as e:
                await self.say(str(e))
                continue
            self.post("heard", words)
            self.turn.clear()
            try:
                if not await self.local(words):
                    await self.answer(words)
            except Aborted:
                pass
            if self.turn.is_set() and not self.stop.is_set():
                self.turn.clear()
                self.post("hint", "Stopped that. Still listening — say “stop” or press Esc twice to end.")
            self.history = self.history[-12:]
            if self.stop.wait(0.2):
                break
        return "Live mode ended."

    async def local(self, words):
        """Ronnie's own commands run instantly, without the AI: volume, play, open, switch…"""
        from pathlib import Path
        from app import tasks

        ctx = tasks.Ctx(
            dict(self.brain_cfg(), remote=self.remote), self.gate, self.now,
            Path(self.cfg.get("folder", ".")),
        )
        reply = None
        self.switched = None
        try:
            if self.options:
                options, other, self.options, self.other = self.options, self.other, (), None
                if tasks.is_cancel(words):
                    await self.say("Okay.")
                    return True
                chosen = tasks.pick(words, options)
                if chosen:
                    reply = await self.abortable(asyncio.to_thread(chosen.run, ctx))
                elif other and tasks.patterns(tasks.clean(words), ctx) is None:
                    words = other.format(tasks.clean(words))
            if reply is None:
                # "search this on google", "close that": the AI sees what "this" is.
                t = tasks.clean(words)
                if POINTING.search(t) and ACTING.search(t) and not tasks.ai_name_in(words):
                    return False
                plan = tasks.understand(words, ctx)
                if plan is None or plan.kind != "run" or (not plan.explicit and plan.score < tasks.STRONG):
                    return False
                self.status("Working")
                reply = await self.abortable(asyncio.to_thread(plan.call))
        except PermissionError:
            await self.say("Okay, I won't.")
            return True
        except Notice:
            return False  # e.g. "close this" isn't an app name: let the AI handle it
        if self.switched:
            self.provider = self.switched
            name = "ChatGPT" if self.provider == SERVICE else "Ollama"
            if self.provider == SERVICE and not self.screen_ok[SERVICE]:
                self.gate.check(
                    "External screen",
                    "Live mode with ChatGPT: send a screenshot and the front window's control "
                    "names with what you say?",
                    self.stop,
                )
                self.screen_ok[SERVICE] = True
            reply = f"Switched to {name}. Carry on."
        self.post("reply", (words, reply))
        if isinstance(reply, tasks.Choices) and reply.options:
            self.options, self.other = reply.options, reply.other
        text = str(reply or "")
        if text and type(reply).__name__ != "Private":
            await self.say(text.split("\n")[0][:260])
        self.history += [dict(role="user", content=words), dict(role="assistant", content=text[:300])]
        return True

    async def think(self, words, early=None):
        self.status("Thinking")
        if self.provider == SERVICE:
            # Read the window and grab the screen at the same time. ChatGPT sees the
            # screenshot, so the control list is only a hint: keep its walk short.
            (title, text, hidden), image = await asyncio.gather(
                asyncio.to_thread(screen_text, 0.8), asyncio.to_thread(screenshot)
            )
        else:
            (title, text, hidden), image = await asyncio.to_thread(screen_text), None
        if self.provider == SERVICE:
            try:
                extra = {"emit": early.feed} if early is not None else {}
                return await _think_codex(
                    await self.codex(), words, self.history, title, text, hidden, image,
                    self.cfg.get("codex_model"), **extra,
                )
            except Notice as e:
                if "limit" not in str(e).lower():
                    raise
                self.provider = "Ollama"  # keep the conversation going for free
                self.post("hint", "ChatGPT limit reached: live mode continues with Ollama.")
                await self.say("ChatGPT's limit is reached, so I'll use Ollama for now.")
        return await _think_ollama(self.brain_cfg(), words, self.history, title, text, hidden)

    async def answer(self, words):
        early = None
        if self.provider == SERVICE:
            early = Early(asyncio.get_running_loop())
            speaker = asyncio.ensure_future(self.speak_early(early))
        try:
            reply = await self.abortable(self.think(words, early))
        except BaseException as e:
            if early is not None:
                early.close()
                if isinstance(e, Notice) and not early.sent:
                    await speaker
                else:
                    speaker.cancel()
            if not isinstance(e, Notice):
                raise
            self.post("reply", (words, str(e)))
            await self.say(str(e))
            return
        if early is not None and self.provider != SERVICE:
            early.close()  # ChatGPT hit its limit mid-turn and Ollama answered instead
            await speaker
            early = None
        try:
            await self.respond(words, reply, early, speaker if early is not None else None)
        finally:
            if early is not None and not speaker.done():
                early.close()
                speaker.cancel()

    async def speak_early(self, early):
        while True:
            sentence = await early.queue.get()
            if sentence is None or self.now.is_set():
                return
            await self.say(sentence)

    async def respond(self, words, reply, early=None, speaker=None):
        say = str(reply.get("say", "")).strip() if isinstance(reply, dict) else ""
        task = str(reply.get("do", "")).strip() if isinstance(reply, dict) else ""
        steps = reply.get("steps") if isinstance(reply, dict) and self.provider == SERVICE else None
        if task and self.provider != SERVICE:
            # A small local model can garble the task when rewriting it; act on the
            # user's own words. ChatGPT's rewrite is kept: it adds what's on screen.
            task = words
        if sensitive(say):
            say = "That looks like private payment or password information, so I won't read it out."
        if not say and not task:
            say = "Sorry, I didn't get that. Could you say it again?"
        self.post("reply", (words, say or f"On it: {task}"))
        self.history += [dict(role="user", content=words), dict(role="assistant", content=say or task)]
        if early is not None:
            early.finish(say)  # speaks whatever the stream hadn't spoken yet
            talking = speaker
        else:
            talking = self.say(say)
        if task and not self.now.is_set():
            await asyncio.gather(talking, self.act(task, steps))  # talk while doing
        else:
            await talking

    async def act(self, task, steps=None):
        try:
            if not self.agent_ok:  # one approval for the whole live session
                self.gate.check(
                    "Agent control",
                    "In live mode, may Ronnie use the mouse and keyboard when you ask?\n\n"
                    f"First task: {task}\n\nPowerShell commands still ask separately. Say “stop” to end.",
                    self.stop,
                )
                self.agent_ok = True
            done = await asyncio.to_thread(
                agent_mode.run, task, self.brain_cfg(), _Approved(self.gate), self.now, self.post,
                self.status, steps,
            )
        except PermissionError:
            if self.now.is_set():
                raise Aborted
            done = "Okay, I didn't do it."
        except Notice as e:
            done = str(e)
        self.post("reply", (task, done))
        self.history.append(dict(role="assistant", content=f"(did: {task} → {done})"))
        await self.say(done)


class Aborted(Exception):
    """Esc during a live turn."""


class _Approved:
    """The live session already has Agent control; every other permission still asks."""

    def __init__(self, gate):
        self.gate = gate

    def check(self, category, detail, stop, **kw):
        if category == "Agent control":
            return
        return self.gate.check(category, detail, stop, **kw)

    def __getattr__(self, name):
        return getattr(self.gate, name)
