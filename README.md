# Ronnie — open-source desktop AI companion for Windows

Ronnie is an animated AI character that sits on your Windows desktop. You can talk to it in **English, Hindi or Hinglish**, and it can chat, set reminders, explain what's on your screen, help with clipboard text, search the web and open apps. Each action asks for your permission first.

It runs **locally on your PC**. Voice recognition (Whisper) and speech (Piper) run on your machine. For the AI brain you can pick:

- **Ollama**: free and fully local, no account needed.
- **ChatGPT via Codex**: uses your existing ChatGPT sign-in, no API key.
- **Offline**: basic commands only.

![Ronnie on the desktop](docs/welcome.png)

> **Status:** early alpha (v0.3). It works on the maintainer's machine. Help is welcome with testing on other machines and with the cloud version. See [TASKS.md](TASKS.md).

---

## Features

| Feature | Example |
|---|---|
| Voice and text chat (EN / HI / Hinglish) | "Explain recursion in Hinglish" |
| To-dos and reminders | "remind me tomorrow at 6 pm to call Mom" · "मुझे दस मिनट बाद पानी पीना याद दिलाना" |
| Explain my screen | Open any app → **Explain screen** |
| Clipboard assistant | **Ctrl+Shift+Y**: fix grammar, summarize, translate |
| Web and apps | "play Kesariya on YouTube", "open notepad", "search GitHub for PySide6" |
| Memory (optional, Supabase) | "remember I prefer short answers" |
| Gmail alerts (optional) | "any new emails" |
| Safety | Permission prompts, app allowlist, **Ctrl+Shift+F8** emergency stop |

---

## Requirements

- **Windows 10/11, 64-bit**
- **Python 3.12 (x64)** from [python.org](https://www.python.org/downloads/). Tick *"Add python.exe to PATH"* and keep the *py launcher* option selected.
- About **3 GB free disk** for the dependencies and voice models
- A **microphone**, if you want to use voice
- Optional: [Ollama](https://ollama.com) for a free local AI, e.g. `ollama pull llama3.2`
- Optional: an NVIDIA GPU for faster speech recognition (it also runs on the CPU)

---

## How to open the app

### Option A: one double-click (easiest)

1. Download the code: click **Code → Download ZIP** on GitHub and unzip it, or run:
   ```powershell
   git clone https://github.com/<your-username>/ronnie.git
   cd ronnie
   ```
2. Double-click **`run.cmd`** in the project folder.
   - **The first run takes 5–10 minutes.** It creates `.venv` and installs the dependencies.
   - After that, Ronnie starts in a few seconds.
3. Ronnie appears on your desktop as a small animated character. If you don't see it, look in the **system tray** (the `^` arrow near the clock).

### Option B: PowerShell

```powershell
# Allow local scripts for this session only
Set-ExecutionPolicy -Scope Process Bypass

.\scripts\setup.ps1     # creates .venv, installs packages, downloads voice models
.\scripts\run.ps1       # starts Ronnie
```

### Option C: manual

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\voices.ps1                      # downloads the Piper voices into models/voices
.\.venv\Scripts\python.exe -m app.main    # starts Ronnie
```

### First steps once it's running

| Do this | To |
|---|---|
| **Left-click** Ronnie | Open the chat panel |
| **Drag** Ronnie | Move it anywhere on the screen |
| **Right-click** Ronnie or the tray icon | Hide, pause, click-through, Settings, Quit |
| Click **Talk** / **Voice on** | Speak to Ronnie |
| **Settings → Intelligence** | Choose the AI (Ollama / ChatGPT / Offline) |
| Say or type "switch to Ollama" | Change the AI at any time |
| **Ctrl+Shift+F8** | Stop any action immediately |

Settings, to-dos and logs are stored locally in `%LOCALAPPDATA%\Ronnie`.

### Optional: desktop shortcut and a standalone `.exe`

```powershell
.\scripts\build.ps1      # PyInstaller build → dist\Ronnie\Ronnie.exe
.\scripts\shortcut.ps1   # adds a desktop shortcut
```

Keep the whole `dist\Ronnie` folder together (`_internal` and `models` included).

---

## Setting up the AI

| Provider | Setup | Cost |
|---|---|---|
| **Ollama** (recommended to start) | Install [Ollama](https://ollama.com) → `ollama pull llama3.2` → in Ronnie say "switch to Ollama" | Free, local |
| **ChatGPT via Codex** | Install the OpenAI Codex VS Code extension and sign in → [guide](docs/CHATGPT_INTEGRATION.md) | Your ChatGPT plan |
| **Memory** | Create a free Supabase project and run `supabase/migrations/*.sql` → [guide](docs/SUPABASE_SETUP.md) | Free tier |
| **Gmail** | [guide](docs/GMAIL_SETUP.md) | Free |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `py` is not recognized | Install Python 3.12 from python.org with the *py launcher* option ticked |
| Ronnie doesn't appear | Check the system tray. Only one copy runs at a time, so quit the old one first |
| Microphone not working | Windows Settings → Privacy → Microphone → allow desktop apps. See [voice guide](docs/VOICE_SYSTEM.md) |
| A speech DLL error | Install the [Microsoft Visual C++ x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe) |
| Replies are slow | Use a smaller Ollama model, close heavy apps, see [performance notes](docs/PERFORMANCE.md) |
| "Scripts are disabled" in PowerShell | Use `run.cmd`, or run `Set-ExecutionPolicy -Scope Process Bypass` first |

---

## Project layout

```
app/              application code
  main.py         entry point and UI wiring
  agent.py        AI agent and tool routing
  providers/      AI (Ollama / Codex), speech-to-text, text-to-speech, wake word, GPU
  ui/             PySide6 windows: overlay, settings, to-dos, clipboard, timeline
  automation/     Windows app control (allowlisted)
  integrations/   Gmail, Supabase cloud memory, WhatsApp draft handoff
  vision/         screen reading
assets/           character art and icon
docs/             guides and design notes
scripts/          setup / run / build PowerShell scripts
supabase/         SQL migrations for the optional cloud memory
tests/            pytest suite and manual Windows probes
```

## Running the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

---

## Contributing

There are **50 open tasks** in [TASKS.md](TASKS.md), from good first issues to taking Ronnie to the cloud. Read [CONTRIBUTING.md](CONTRIBUTING.md), pick a task, comment on its issue, and open a PR.

More docs: [Architecture](docs/ARCHITECTURE.md) · [Voice](docs/VOICE_SYSTEM.md) · [Permissions](docs/PERMISSIONS.md) · [Privacy](docs/SECURITY_PRIVACY.md) · [Testing](docs/TESTING.md) · [Roadmap](docs/ROADMAP.md)

## License

Ronnie is free software under the **GNU General Public License v3.0 or later**; see [LICENSE](LICENSE).
It uses GPL-licensed Piper TTS, so derivative works must also be GPL-3.0 compatible.

Third-party libraries and models keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
**Note:** the optional Hindi voice (`hi_IN-pratham-medium`) is under CC BY-NC-SA 4.0, which means **non-commercial use only**. It is downloaded separately by `scripts/voices.ps1` and is not included in this repository.

Ronnie is not affiliated with OpenAI, Google, Microsoft, Meta or WhatsApp.
