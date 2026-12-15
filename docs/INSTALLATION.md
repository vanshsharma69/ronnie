# Windows setup

For subscription chat install the official OpenAI Codex VS Code extension and sign in with ChatGPT. See [account setup](CHATGPT_INTEGRATION.md). No API key is needed for this provider.

Use Windows 11 x64 and CPython 3.12 x64 with py launcher. Run from the project root in PowerShell.

On the inspected laptop the PowerShell policy was Restricted. Double-click the Ronnie desktop shortcut to launch the existing packaged app. For source use run.cmd from the root. No policy change is needed. The PowerShell commands below apply where script execution is enabled.

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1
```

Setup creates .venv then calls install.ps1 and voices.ps1. The current distribution includes both local Piper voices and multilingual Whisper Tiny and Base. For fresh source installations download the files listed in [Voice](VOICE_SYSTEM.md) if the scripts cannot run. Keep several GB available for the virtual environment and PyInstaller staging. Install Microsoft's x64 Visual C++ runtime if a native speech DLL cannot load.

Click Ronnie for chat. Right-click or use the notification area to recover from click-through. Quit from the tray before replacing files. Local configuration lives in %LOCALAPPDATA%\Ronnie. Startup is opt-in under the current user's Run key. Disable it before moving the installation.
