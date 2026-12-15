# On-demand guidance

Open the desired app before opening Ronnie and choosing **Explain screen**. Supported apps are Notepad, Calculator, Paint, File Explorer, VS Code and Brave. Confirm the app and process ID. If no previous window is available, switch to the target when prompted within eight seconds.

Explain screen uses the previous window’s title and accessible labels and text after permission. No screenshot is taken. Offline mode lists visible items. Ollama can explain them using a local text model. External processing is subject to a separate screen sharing permission. Avoid windows containing secrets. The inspect and highlight commands use a narrower list of standard control names and require switching to the target window.

The worker uses physical coordinates and a per-monitor DPI context. Ambiguous labels stop selection. Some apps expose little accessible data, including custom canvases. The UIA password property is checked but does not guarantee content redaction. Live mode (below) is the only recurring screen session. Stop discards local results. It cannot retract transmitted content.

## Live mode

Tap **◉ Live** in the panel, choose **Live mode (see my screen)** in the tray menu, or say “start live mode”, “go live” or “watch my screen”. Ronnie asks once for the microphone and the screen, then keeps listening: each time you speak it looks at the screen, answers aloud and listens again. Silence doesn't end it; say “stop”, “end live mode”, “bye” or “bas karo”, or press **End live**. It also ends after 5 quiet minutes or 30 minutes in total.

What Ronnie sees: with ChatGPT via Codex, a screenshot of the monitor with the front window (full resolution up to 1920 px wide) plus the front window's control names, sent with what you said; one ChatGPT session lasts the whole conversation. With Ollama, which can't see images, the front window's title and the names of its buttons, boxes and text, kept on the laptop.

Ask it to act (“click Save”, “fill this in for me”, “open YouTube and search lo-fi”) and Ronnie runs agent mode. The first action asks for Agent control once for the whole session; PowerShell commands still ask every time. If the front window looks like a checkout, banking, card or password page, the screen isn't shared that turn, and replies that look like card numbers or OTPs aren't read aloud. The code is in app/live.py.

Shortcut: **Ctrl+Alt+L** starts live mode from anywhere and ends it when pressed again (change it in Settings → Voice → Live mode shortcut).

During live mode:
- “switch to ChatGPT” / “switch to Ollama” changes the brain for the rest of the conversation (and in Settings). Switching to ChatGPT asks once before screenshots are sent. If ChatGPT's usage limit is reached, live mode carries on with Ollama.
- Ronnie's own commands run instantly without the AI: “volume up”, “what time is it”, “play Kesariya”, “open Gmail”, “which AI are you using”. “play arijit singh songs” offers choices; answer with a number or a song name. Requests that point at the screen (“search this on Google”, “close that”) go to the AI, which can see what “this” is.
- “pause” (or “hold on”) stops Ronnie looking at the screen; it then only listens for “resume” or “stop”.

## Esc and speed

**Esc** cancels whatever Ronnie is doing: a task, an agent job, a spoken reply. It isn't a global hotkey, so Esc keeps working normally in other apps; Ronnie only reacts while it's busy and ignores the Esc presses its own agent sends. In live mode one Esc stops the current answer or action and Ronnie keeps listening; press Esc twice quickly to end live mode.

ChatGPT tasks use a fast model chosen in Settings → Intelligence → **Live & tasks model** (default GPT-6.1 Terra, about 3 s a turn on this laptop against 4–5 s for the default model; chat keeps the default). If the plan doesn't offer the chosen model, Ronnie falls back to the default. With ChatGPT, one answer carries both the reply and the steps, a screenshot is taken while the window is read, waits end as soon as the opened app is in front, and Ronnie talks while it acts. Measured: a live answer about 3–6 s, “open notepad and type …” about 8 s end to end, Ronnie's own commands (“search YouTube for …”) instant.
