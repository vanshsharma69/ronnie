# Ronnie: a free, open-source Skydive alternative for Windows

**Talk to your PC and watch it happen.** Ronnie is a free, open-source AI desktop agent for Windows. You speak or type what you want, in **English, Hindi or Hinglish**, and Ronnie does it on your computer: it opens apps and websites, plays YouTube, clicks buttons, types text, sets reminders and explains what's on your screen. It asks your permission before every action.

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20.exe-0078D6?logo=windows&logoColor=white)](https://github.com/vanshsharma69/ronnie/releases/latest)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Good first issues](https://img.shields.io/github/issues/vanshsharma69/ronnie/good%20first%20issue?label=good%20first%20issues&color=7057ff)](https://github.com/vanshsharma69/ronnie/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
[![Stars](https://img.shields.io/github/stars/vanshsharma69/ronnie?style=social)](https://github.com/vanshsharma69/ronnie)

![Ronnie on the desktop](docs/welcome.png)

> **Status:** early alpha (v0.3). It works on the maintainer's machine, and testers and contributors are welcome. See [Contributing](#contributing).

---

## Ronnie vs. ChatGPT Skydive

On December 14, 2026 OpenAI launched **Skydive** in the ChatGPT desktop app: you tell your computer what to do by voice or text and it does it. Ronnie works on the same idea, but it is **free, open source, runs locally and is made for Windows**.

| | **Ronnie** | ChatGPT Skydive |
|---|---|---|
| Platform | **Windows 10/11** | macOS |
| Price | **Free** | Paid ChatGPT plan (Pro / Business Premium at launch) |
| Source code | **Open source (GPL-3.0)** | Closed |
| Runs locally | **Yes**: Whisper speech recognition, Piper voice and Ollama AI all run on your PC | No: streams your screen to OpenAI's model |
| Works offline | **Yes**: built-in commands and local AI | Needs internet |
| Voice and text control | Yes | Yes |
| Languages | English, **Hindi, Hinglish** | See OpenAI |
| Opens apps and sites, clicks, types | Yes, with a permission prompt for each step | Yes |
| AI model | Your choice: Ollama (local), ChatGPT via Codex, or offline | OpenAI models |
| Speed | Step by step, depends on your PC and model | Real-time, streams the screen |

The Skydive column is based on OpenAI's announcement and press coverage at launch ([CNBC](https://www.cnbc.com/2026/12/14/openai-rolls-out-skydive-lets-users-control-computer-by-talking-to-it.html), [SiliconANGLE](https://siliconangle.com/2026/12/14/openai-launches-skydive-a-faster-real-time-way-for-chatgpt-to-operate-a-mac/), [Fast Company](https://www.fastcompany.com/91658001/openai-skydive-ai-model-release)) and may have changed since. Corrections are welcome as issues.

Ronnie is an independent community project and is **not affiliated with, sponsored by or endorsed by OpenAI**. "Skydive" and "ChatGPT" are trademarks of OpenAI, used here only to name and compare products.

---

## Download (no Python needed)

1. Go to **[Releases](https://github.com/vanshsharma69/ronnie/releases/latest)** and download `Ronnie-Windows-x64.zip`.
2. Unzip it anywhere, open the `Ronnie` folder and double-click **`Ronnie.exe`**.
3. If Windows SmartScreen says "Windows protected your PC", click **More info → Run anyway**. The app is not code-signed yet ([help wanted](TASKS.md)). Only download Ronnie from this repository's Releases page.

Website commands open in **Brave, Chrome or Edge**, whichever is installed (Edge comes with Windows). The Hindi voice is downloaded from the [Piper voices project](https://huggingface.co/rhasspy/piper-voices) the first time Ronnie speaks Hindi. It is licensed for non-commercial use only, so it is not included in the download.

### Try these right away (they work offline, no AI setup needed)

| Say or type | What happens |
|---|---|
| `play Kesariya on YouTube` | Opens YouTube's results in your browser and plays the top video |
| `open YouTube` / `open GitHub` | Opens the website |
| `search YouTube for lofi music` | Opens YouTube search results |
| `open notepad` / `open calculator` | Launches the app |
| `remind me in 10 minutes to drink water` | Sets a reminder |
| `what's the time` / `battery` | Answers straight away |
| `25 times 4` | Calculator |
| `take a screenshot` | Saves a screenshot |

For multi-step jobs like *"open notepad and write a poem about rain"*, install [Ollama](https://ollama.com) (free) and say **"switch to Ollama"**. See [Setting up the AI](#setting-up-the-ai).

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
   git clone https://github.com/vanshsharma69/ronnie.git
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

See the [setup FAQ](docs/FAQ.md) for step-by-step checks for startup, microphone input, Ollama and PowerShell.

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

There are **65 open tasks** (26 of them good first issues) in [TASKS.md](TASKS.md), from good first issues to taking Ronnie to the cloud. Read [CONTRIBUTING.md](CONTRIBUTING.md), pick a task, comment on its issue, and open a PR.

More docs: [Architecture](docs/ARCHITECTURE.md) · [Voice](docs/VOICE_SYSTEM.md) · [Permissions](docs/PERMISSIONS.md) · [Privacy](docs/SECURITY_PRIVACY.md) · [Testing](docs/TESTING.md) · [Roadmap](docs/ROADMAP.md)

## License

Ronnie is free software under the **GNU General Public License v3.0 or later**; see [LICENSE](LICENSE).
It uses GPL-licensed Piper TTS, so derivative works must also be GPL-3.0 compatible.

Third-party libraries and models keep their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
**Note:** the optional Hindi voice (`hi_IN-pratham-medium`) is under CC BY-NC-SA 4.0, which means **non-commercial use only**. It is downloaded separately by `scripts/voices.ps1` and is not included in this repository.

Ronnie is not affiliated with OpenAI, Google, Microsoft, Meta or WhatsApp.
