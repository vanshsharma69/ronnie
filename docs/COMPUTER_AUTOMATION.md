# Controlled Windows input

Open Notepad with open notepad. Use focus notepad for a single existing window. For input enter a command, switch back within three seconds, and check every target and action prompt. If needed, return focus within two seconds after approval. The title, handle, PID and rectangle must match. The target must be a permitted executable under Windows or Program Files/WindowsApps. Only Notepad, Paint and Calculator are allowed for physical input. Some packaged versions use a host process and will be rejected.

- Use inspect to find an exact accessible name. move to NAME, click NAME, right click NAME and double click NAME use UIA bounds. An ambiguous or covered element stops execution. Movement and click approvals are separate.
- scroll up or scroll down targets the existing pointer location. Use keyboard navigation to approve without moving the mouse.
- type TEXT uses printable ASCII up to 300 characters in a focused document or edit control. press copy, press select all, press undo and press tab are the keyboard allowlist. Changes in document title during typing may interrupt the operation. Check keyboard layout and partial results.
- Use the global shortcut or Stop to cancel. Moving the mouse interrupts controlled motion. PyAutoGUI corner failsafe stays on. The application reports dispatch separately from a verified change.

## Personal WhatsApp

The [terms](https://www.whatsapp.com/legal/terms-of-service) and [messaging guidelines](https://www.whatsapp.com/legal/messaging-guidelines) restrict automation and scraping. This implementation uses manual assistance. open WhatsApp looks for the Store app via AppsFolder and otherwise launches installed Brave at web.whatsapp.com. Complete sign-in yourself. No automated login detection, scraping, contact resolution, background message access, sending or delivery detection.

Use search WhatsApp Rahul to launch and receive search instructions. Search manually, resolve duplicates by phone number and open the intended chat. Enable draft handoff. draft Rahul: I will call tomorrow prompts with the exact recipient and message. Approval copies text only. Verify the clipboard and conversation, paste and press WhatsApp's Send yourself. Clipboard history or sync can retain it. whatsapp summary followed by text you selected manually requires read approval and a model. No links or attachments are opened.

## Agent mode (Ollama or ChatGPT)

With Ollama or ChatGPT via Codex selected, ask for a multi-step job in plain words: “open notepad and write a poem about rain”, “create a folder called Projects on my desktop”, “go to wikipedia and search for Taj Mahal”, “open calculator and work out 25 times 4”. Ronnie asks once (**Agent control**), then the selected AI writes a short plan and Ronnie carries it out: open apps or sites, wait, click a named button or box, type, press keys, or run a PowerShell command. Every PowerShell command is shown and approved separately (**Run command**). If a step fails, Ronnie shows the model the screen and asks for a new plan, up to three times.

Safety: typing, clicking and key presses go only to the window the agent opened, after confirming it is in front; otherwise the step stops. Payment, password and OTP text, password boxes, Alt+F4 and Ctrl+Alt+Delete are refused and skipped. Say “stop”, press Stop or the emergency shortcut to end the task. Set Agent control to “Allow low risk” to skip the first prompt. The code is in app/agent_mode.py; routing between chat, single commands and agent jobs is in app/router.py.

Limits: Llama 3.2 3B plans simple jobs well but can't read long web pages or handle complicated sites; very complex jobs need a bigger model or Codex.

Which AI plans: with Ollama everything stays on the laptop and every message is checked for a command. With ChatGPT, only requests that ask for an action ("open…", "create…", "write…") get the extra planning round trip, questions go straight to chat, and one ChatGPT approval covers the message. ChatGPT also receives the names of on-screen buttons and boxes when it has to re-plan. The code is in app/brain.py.
