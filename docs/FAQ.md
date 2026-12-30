# Ronnie setup FAQ

## I started Ronnie, but where is the character?

Expand the hidden icons near the Windows clock. Right-click the Ronnie icon
and choose **Show Ronnie**. The tray menu also works when clicks pass through
the character. To restart, choose **Quit** there first. Only one copy runs at a time.

If there is no tray icon and you are running from source, open Command Prompt
in the project folder and type `run.cmd`. The window stays open so you can
read any startup error. If it cannot find Python, try `py -3.12 --version`.
The [launcher](../run.cmd) uses that interpreter to create its environment.

## I can hear replies. Why can't Ronnie hear me?

**Speak replies** controls output. For input, turn on **Voice**, tap **Talk**
and speak a short sentence. Pause for about two seconds.

- If Talk works but saying "Hey Ronnie" does nothing, wake word detection
  is off by default. You can keep using Talk or enable the wake word under
  **Settings → Voice**. With it enabled, the microphone listens while idle.
- If Talk also fails, search Windows Settings for **Microphone privacy settings**.
  Check microphone access and the separate permission for desktop apps.
  Then check the input meter under **System → Sound** while speaking.
  If it stays flat, check the selected input device and its mute switch.

See the [voice guide](VOICE_SYSTEM.md) for recording modes and time limits.

## I installed Ollama. Why does Ronnie say it has no models?

Installing [Ollama](https://ollama.com) and downloading a model are separate steps.
Open a new terminal and run `ollama list`.

- If the command is missing, check the installation and reopen the terminal.
- If it cannot connect, start the Ollama app and retry the command.
- If the list is empty, run `ollama pull llama3.2` once. Wait for the download
  to finish and run `ollama list` again to confirm the model appears.

Choose **Settings → Intelligence → Ollama** in Ronnie or type "switch to Ollama".
You can choose **Offline** if you want to skip the download.

## PowerShell says scripts are disabled. Do I need to change the policy?

No. For a source checkout, double-click `run.cmd` in the project root or
run `.\run.cmd` from that folder in PowerShell. It calls the virtual
environment's Python directly, so you can skip `Activate.ps1`. If you have
the packaged app, use its desktop shortcut instead.

See [Installation](INSTALLATION.md) for more launch options.
