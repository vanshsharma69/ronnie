# Clipboard assistant

[Launch Ronnie](../dist/Ronnie/Ronnie.exe) · [Interface preview](clipboard-assistant.png)

Quit any older copy from the tray before launching the updated build.

## Quick start

1. In Settings → Intelligence, select Ollama or ChatGPT via Codex. Save the change. Use **Model** in chat to change the model for chat and Clipboard. Live mode and tasks keep their separate setting.
2. Click **Clipboard** in chat to open the editor. **Write** selects the current input for typing, **Copy** copies the highlighted text or the whole current part, and **Paste** inserts clipboard text. To try a grammar correction, copy “The Cedar team is testing a new app. It have three features.” Press **Ctrl+Shift+Y**. You can also open **Tasks → Clipboard assistant**, the tray menu, or the chat input's right-click menu.
3. Confirm the preview, then choose **Fix grammar**. Expect “It has three features.” Select **Copy result** if you want to replace the clipboard, or **Open in chat** to display the result in Ronnie without sending it again. Opening a result in chat does not add it to the model's conversation history.
4. Try **Ask** with “How many features does it have?” or **Translate** with “French”. Use the dedicated Hindi and Hinglish actions for those languages. Review translated names, quantities and dates. Smaller models can make mistakes.
5. **Regenerate** repeats the last action with the same excerpt. **Cancel** discards a pending response. **Back to chat** or Escape dismisses the assistant. A provider may finish processing a request already transmitted before cancellation.

## Using a selection

- Highlight a passage in Notepad, Brave, VS Code, Chrome, Edge or Firefox. Press **Ctrl+Shift+Y** or click **Clipboard** in chat, then click **Read selected text**. Approve the read and let Ronnie return focus to the source. Windows accessibility support varies by field and browser. If the selection is unavailable, copy the passage and use **Paste**.
- Highlight text in a chat message or unsent draft before opening Clipboard to load it directly. Inside the editor, highlight part of the input and click **Read selected text** to work on just that passage.
- In Ronnie's own message field, highlight an unsent phrase, then use the shortcut or right-click menu. A single-line result can replace the selection after confirmation. Ronnie checks that the draft and selection are unchanged and that the result fits. Nothing is sent. For external apps, use **Copy result** and paste manually.
- For text longer than 3,200 characters, select the desired part in the dropdown. Each action processes just one part. Choose a shorter selection for inputs over 32,000 characters. Parts can split a sentence or a line of code.

## Privacy and settings

- Settings → Clipboard offers Ctrl+Shift+Y, Ctrl+Alt+Y, Ctrl+Shift+Space or Off. The last key combination is already the default for voice, so change the voice binding first if you want to use it. If Windows refuses registration, use the tray or Tasks menu.
- The assistant reads the current clipboard on opening unless chat or a draft has selected text. It reads again only when you request it. Ronnie remembers the last external window handle for selection requests. It does not monitor clipboard contents or save clipboard history. Windows and other apps may have their own clipboard history.
- Ronnie filters likely credentials and financial information. This is a heuristic. Review the preview yourself before sharing. ChatGPT and direct OpenAI require an additional approval for every action, including retries. Local Ollama works without a cloud provider. Offline mode can preview text but cannot transform it.
- No commands, file operations, memory lookup or model tools are enabled for these transformations. The assistant has no Supabase requirement. Provider data handling still applies to any text you approve for external processing.

## Reproducible checks

Run the full suite with `.venv\Scripts\python.exe -m pytest -q`. Run `.venv\Scripts\python.exe -m tests.clipboard_ui` for the standalone Windows interface check. Add `--live` to use local Ollama with a simulated clipboard and save the application screenshot. Add `--selection` to check a temporary, separate Windows RichEdit control with synthetic text. The probe registers Ctrl+Alt+Y temporarily and sends a synthetic hotkey message to its own thread.
