# Verification record

## ChatGPT and microphone update

44 pytest cases passed, including Codex session validation, mocked browser authentication, rejection of unexpected destinations and MCP servers, explicit chat submission, separate screen denial and cancellation. The Windows interaction probe tested tap to start, tap to finish, transcript editing, denial and cancellation on hide using a mock input. Audio device format support was queried without recording. tests.codex_live is an opt-in live subscription test. It sent synthetic blue and orange rectangles to Codex and received the correct streamed result. The packaged account check succeeded. Browser account switching remains untested against a live login.

The foreground check stopped attempts when the fixture was not the active window. The isolated tests.accessibility --capture probe substituted the fixture handle in the test process only, verified the sample window was unobscured, found its Apricot button and checked actual MSS PNG dimensions and a known pixel. No screenshot was saved or transmitted. Live capture and reasoning on a personal application still need an approved end-to-end test.

## Initial build results

Run .venv\Scripts\python.exe -m pytest -q for isolated checks. No live accounts required. The development run passed 38 tests. Coverage includes denial in all twelve categories, session scope and fresh approvals, mocked streams and vision for both providers, injected tool calls, rate limits, Gmail history and attachment handling, host validation, memory scoring, target ambiguity and stop checks.

Separate Windows probes run via python -m tests.desktop, python -m tests.accessibility, python -m tests.audio and python -m tests.playback from the virtual environment. desktop displays two test windows, uses native hit testing and Qt pointer events, and saves a composite of the app's own widgets. accessibility creates a separate sample window and checks its process before reading one button. audio synthesizes an English WAV in a temporary folder, feeds PCM to Whisper and removes the file. playback briefly uses the default speakers. Native probes print individual findings. Check their output, not just exit code.

| Acceptance | Evidence and remaining work |
|---|---|
| 1 Overlay | Windows visible handle, transparent alpha, hit-through corner, changing pixels, bubble and reply verified. |
| 2 Drag and topmost | Qt drag, saved position, recreated widget, native topmost and center click-through on/off verified against raised fixture. Check by hand across monitors. |
| 3 Bilingual speech | Synthetic English transcribed twice. Actual microphone, Hindi and Hinglish awaiting user test. |
| 4 Interruption | SAPI reported playing, stop event triggered and worker returned. Audible cutoff latency and manual button test pending. |
| 5 Gmail | Mocked history and duplicate suppression only. Authorize and receive a new inbox message after baseline. |
| 6 Summary | Pending a real authorized message and configured model. Check dates, language and accuracy. |
| 7 Guidance | Native UIA button lookup verified. Mocked vision transport. Live screenshot and model interpretation pending. |
| 8–9 Move and click | Guard tests only. In a blank permitted app approve a harmless menu label and verify actual location and outcome. |
| 10 WhatsApp | Store detection verified through the application shell lookup. Launch, search and copy flow need manual testing. |
| 11 Sending | Denied draft test. Automatic send is intentionally unavailable. Final send and verification stay with the user. |
| 12 Denial | Central gate denied every tested category. Verify dialogs against connected services. |
| 13 Emergency | Global registration and simulated WM_HOTKEY stopped a pending action. Verify physical shortcut during movement on an empty document. |
| 14 Cloud | Ranking and offline tests only. Apply migration and run the two-account checks in SUPABASE_SETUP.md. |
| 15 Failures | Mocked HTTP 429 and disconnected cloud cases. Test Wi-Fi loss and restoration during each live integration. |
| 16 Untrusted content | Mocked injected calls rejected on both analysis paths. Continue testing adversarial text and images. |
| 17 Restart | Position restored on widget recreation. See DEVELOPMENT_PROGRESS.md for executable checks. Test connected-account state separately. |

No paid provider, real email, microphone recording, WhatsApp message or live input injection was used during development.
