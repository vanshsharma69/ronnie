"""Let the local Ollama model turn free speech into one of Ronnie's own commands.

"put on something relaxing" → "play relaxing music on youtube". The model only writes a
command line; Ronnie's normal task matcher decides whether it is a real command and runs
it with the usual permission prompts. If the model's line matches nothing, the request
is answered as chat instead. Nothing here can type, click or run arbitrary programs.
"""

import re

from app import brain

COMMANDS = """\
play <song or video> on youtube
search youtube for <words>
search google for <words>
open <website, like youtube, github, instagram or example.com>
open <installed app, like notepad, vs code or spotify>
close <app>
open gmail
read my emails
any new emails
volume up | volume down | mute | set volume to <0-100>
brightness up | brightness down | set brightness to <0-100>
play music | pause music | next song | previous song
set a timer for <duration>
remind me in <duration> to <task>
note <text>
show my notes
what time is it | what is today's date | battery status
take a screenshot
turn on dark mode | turn on light mode
lock the laptop
open downloads | open documents
switch to chatgpt | switch to ollama | switch to offline
start live mode (when the user wants you to watch their screen and help as they go)
what can you do"""

SYSTEM = f"""You turn a user's request to Ronnie, a laptop assistant, into exactly one command.
Understand Hindi, Romanized Hindi, Hinglish and English. Translate the action only, retaining names and queries in their original script.
"यूट्यूब पर पुराने गाने खोजो" -> {{"command":"search youtube for पुराने गाने"}}
"mujhe ek kahani sunao" -> {{"command":""}}
Commands (fill in the <...> parts, keep the rest of the words):
{COMMANDS}

Reply with JSON only: {{"command": "<one command from the list>"}}.
If the user wants something DONE on the laptop, in an app or on a website that needs several
steps or isn't in the list (writing in an app, filling a form, creating files or folders,
changing a setting, finding something on a page), reply {{"command": "agent"}}.
If the request is a question or conversation, reply {{"command": ""}}.
Never invent commands. Never combine two commands. Keep the user's words for search terms.

Examples:
"put on some relaxing music" -> {{"command": "play relaxing music on youtube"}}
"I want to watch the new Marvel trailer" -> {{"command": "play new marvel trailer on youtube"}}
"how tall is mount everest" -> {{"command": ""}}
"find me pasta recipes online" -> {{"command": "search google for pasta recipes"}}
"it's too loud" -> {{"command": "volume down"}}
"wake me up in 20 minutes" -> {{"command": "set a timer for 20 minutes"}}
"tell me a joke" -> {{"command": ""}}
"open notepad and write a poem about rain" -> {{"command": "agent"}}
"make a folder called Projects on my desktop" -> {{"command": "agent"}}
"what is recursion" -> {{"command": ""}}"""


def to_command(text, cfg, stop=None):
    """The command line the model picked, "agent", or "" for ordinary chat."""
    return decide(text, cfg, stop)[0]


def decide(text, cfg, stop=None):
    """(command, steps). ChatGPT plans an agent job's steps in the same answer, with a
    screenshot, so Ronnie can act without a second round trip; Ollama returns no steps."""
    system, prompt, image = SYSTEM, f"Request: {text}", None
    if cfg.get("provider") == brain.SERVICE:
        from app import agent_mode
        from app.live import CODEX_STEPS

        system = (
            SYSTEM + "\n" + CODEX_STEPS.replace('When you set "do"', 'When the command is "agent"')
        )
        image = agent_mode._screen_for_planner()
        if image:
            prompt += "\n(A screenshot of the screen right now is attached.)"
    reply = brain.ask_json(system, prompt, cfg, stop, image)
    command = reply.get("command", "") if isinstance(reply, dict) else ""
    if not isinstance(command, str) or len(command) > 200 or "\n" in command:
        return "", None
    steps = reply.get("steps") if command.strip() == "agent" else None
    return command.strip(), steps


_ACTION = re.compile(
    r"\b(?:open|create|make|write|type|fill|delete|remove|rename|move|copy|install|uninstall|"
    r"change|set|turn|download|upload|go to|click|close|save|search|find|book|add|put|"
    r"organi[sz]e|clean|calculate|compose|draft|reply|edit|run|start|launch|kholo|banao|likho|karo)\b"
)
_QUESTION = re.compile(
    r"^(?:(?:क्या|क्यों|कैसे|कौन|कब|कहाँ|समझाओ)(?=\s|$)|(?:what|why|how|who|whom|when|where|which|explain|define|describe|tell me about|"
    r"is |are |was |were |do you|does|can you explain|kya|kaise|kyun|kaun)\b)"
)


def wants_agent(text):
    """A request to do something on the laptop, not a question about something."""
    t = text.casefold().strip()
    return bool(_ACTION.search(t)) and not _QUESTION.match(t)


def route(text, cfg, gate, stop, post):
    """Run the request as a Ronnie command if the model maps it to one; else None."""
    from pathlib import Path
    from app import tasks

    command, steps = decide(text, cfg, stop)
    if not command or stop.is_set():
        return None
    plan = None
    if command != "agent":
        ctx = tasks.Ctx(cfg, gate, stop, Path(cfg.get("folder", ".")))
        plan = tasks.understand(command, ctx)
        if plan is not None and plan.kind == "run":
            post("hint", f"Understood as: {command}")
            return plan.call()
    # "agent", or a line that isn't a real command: a multi-step job, if it asks for one.
    if not wants_agent(text):
        return None
    from app import agent_mode

    post("hint", "Working on it step by step. Press Esc or say “stop” to interrupt.")
    return agent_mode.run(text, cfg, gate, stop, post, steps=steps)
