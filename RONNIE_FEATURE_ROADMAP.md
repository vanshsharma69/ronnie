# Ronnie feature roadmap

Updated 15 December 2026. The user approved moving to Phase 2. Phase 1 hosted Supabase verification remains unconfirmed. Phase 2 implementation is awaiting review. No later phase is authorized.

| Phase | Feature | State |
| --- | --- | --- |
| 1 | Personal memory timeline | Approved to advance. Hosted verification unconfirmed |
| 2 | Smart clipboard assistant | Implemented. User verification pending |
| 3 | Persistent smart reminders | Pending |
| 4 | Intelligent file finder | Pending |
| 5 | Dynamic character emotions | Pending |

Work on one phase at a time. Record the user's explicit approval before advancing. Fix and retest reported issues in the current phase.

## Phase 1 delivery

The review build is [dist/phase1/Ronnie/Ronnie.exe](dist/phase1/Ronnie/Ronnie.exe). Quit the running copy through the tray before starting it. The original installation and shortcut are unchanged. Keep the review directory together. The review build shares your existing settings in normal use.

[Setup and manual tests](docs/SUPABASE_SETUP.md) · [Timeline with fictional data](docs/memory-timeline.png)

- Added app/memory.py, app/ui/timeline.py, tests/test_memory.py, tests/memory_ui.py and supabase/migrations/002_memory_timeline.sql. Reused the existing memories table, owner policies, expiry and optional embeddings. No SQLite or additional dependency.
- Updated app/integrations/cloud.py, app/agent.py, app/tasks.py, app/main.py and app/ui/settings.py. Memory commands bypass model routing. The panel runs database requests in background workers. The selected model receives at most three short relevant notes if enabled. External sharing requires a separate confirmation. Personalized replies stay out of ordinary conversation history and speech.
- Updated README.md, DEVELOPMENT_PROGRESS.md and docs/SUPABASE_SETUP.md. Baseline source copy in build/phase1-before. The directory is not a Git checkout.
- Settings default to explicit saves and no automatic context. Automatic facts recognizes a small set of English statements. Summaries extract user statements about topics, completion, remaining work and next steps. Missing details stay absent. No generated claims about completed tasks.
- The timeline pages through 30 entries at a time. Context selection searches 60 recent entries and, for larger collections, up to 20 pinned entries and 10 preferences. Explicit keyword search uses server filters. Optional semantic recall considers 100 recent entries. A legacy save checks up to 30 unclassified records for duplicates. Existing older duplicates may need manual review. Broad deletion is limited to ten active matches with fresh confirmation. Archive and restore are separate actions.
- Memory commands work without a language model when Supabase is connected. No persistent offline queue. Local export remains an explicit plaintext action. Clearing chat does not delete saved records. Retention is based on expiry. Sign in again after restart or session expiry.

## Verification

| Check | Result |
| --- | --- |
| Baseline and final suite | PASS, 350 before and 372 after, including 22 memory tests |
| Dependency and changed-file lint | PASS. Full lint retains original F841 in tests/test_live.py and E741 in tests/test_web.py |
| Desktop interface from source | PASS, isolated PySide6 panel with typed commands, list, pin, add, archive and search using fictional records |
| Database simulation | PASS, HTTP filter encoding, offline and expiry errors, simulated reconnect, data reuse, permission denial, cancellation, paging and conflicts |
| Live ChatGPT via Codex and local Ollama | PASS, both answered Cedar for the same injected fictional project. No real database was involved |
| Voice | PASS, simulated command route and synthetic English speech recognized correctly three times. Real microphone and wake word not tested |
| Packaged executable | PASS, new QA log and exit 0. Timeline window, devices, integrations, Whisper, VAD and English and Hindi Piper. Optional ONNX quantization missing during build |
| Hosted Supabase | BLOCKED, no project URL or publishable key configured. SQL execution, authentication, actual restart persistence, account isolation and hosted latency remain unverified |
| Extended resource use, live microphone and audio playback | NOT TESTED |

## Measurements

Windows laptop with 8 GB RAM, GTX 1650 4 GB, local llama3.2:latest. Figures are observations on this machine. AI timings use the complete agent.run path on a short recursion question, excluding speech, UI and cloud storage. The first call was excluded from each warm set. Each set has three further calls. The model was already available, so there is no verified cold-load comparison.

| Measurement | Before | Phase 1 |
| --- | --- | --- |
| Warm first text, median / slowest | 772 / 789 ms | 247 / 257 ms |
| Warm completion, median / slowest | 1,285 / 1,330 ms | 734 / 752 ms |
| First observed request, first text / complete | 1,539 / 2,045 ms | 538 / 1,139 ms |
| Panel creation and 100 ms settle, paired single run | 658 ms | 632 ms |
| Simulated wake callback, slowest of four | 6.27 ms | 4.48 ms |
| Idle process CPU, two-second snapshot, one core | 1.6% | 0.8% |
| Process working set | 131.6 MiB | 132.3 MiB |
| English synthetic speech transcription | Unmeasured | 1.11 s median, 1.81 s slowest |
| First Piper audio generation | Unmeasured | 3.14 s, one call |
| Full startup, real wake detection, audible playback and hosted retrieval | Unmeasured | Unmeasured |

The warm speedup came from avoiding a second model call for straightforward questions. Typed chat also avoids a redundant Ollama warm-up. Repeated voice warm-up requests for the same model are limited to one per 90 seconds. With fixture context, one live request took 0.77 s to first text and 0.83 s to complete on Ollama, and 4.10 s and 4.16 s through Codex. These are individual observations. UI startup varied across runs, including an earlier 4.89 s panel probe. Simulated wake timing begins after detection and excludes microphone, transcription and model work.

## Next checkpoint

The user requested Phase 2 on 15 December 2026. Wait for explicit Phase 2 approval before beginning Phase 3.

## Phase 2 delivery

[Launch review build](dist/phase2/Ronnie/Ronnie.exe) · [Guide](docs/CLIPBOARD.md) · [Screenshot](docs/clipboard-assistant.png)

- Added app/clipboard.py, app/ui/clipboard.py, tests/test_clipboard.py, tests/clipboard_ui.py, docs/CLIPBOARD.md and the screenshot. Updated app/main.py, app/emergency.py, app/ui/settings.py, app/providers/ai.py, app/providers/codex.py, README.md and DEVELOPMENT_PROGRESS.md. No new dependencies, persistent clipboard storage or database migrations. Pre-change backup in build/phase2-before.
- Ctrl+Shift+Y avoids the existing voice shortcut. The tray, Tasks menu and chat input context menu also open the assistant. Fourteen actions use the selected provider, a short prompt, no tools and no conversation or memory history. Local Hinglish uses fixed translation examples. Preview works offline. Generation requires a model.
- The assistant uses a 3,200-character excerpt limit with up to ten manually selected parts. Only Copy result writes the clipboard. Confirmed replacement is confined to the selected text in an unsent Ronnie draft. Use manual paste in external apps. Check model translations for errors.

### Phase 2 verification

- PASS — PyInstaller review build, separate from the running Phase 1 installation. The packaged QA probe exited with code 0 and a new log confirming the clipboard assistant, memory timeline, devices, integrations, Whisper, VAD and English and Hindi Piper. The optional ONNX quantization import warning remains.

- PASS — 372 baseline tests and 413 after implementation. All 41 new tests passed. Dependency checks and changed-file lint passed. Full lint still reports the original two test warnings.
- PASS — PySide6 window at 125% and 150% scaling, real hotkey registration and simulated Windows message, preview, cancellation, regenerate, explicit copy, chat display, draft confirmation, sensitive filtering, paging and provider indicator. Used a simulated clipboard to preserve personal content. The 125% probe used live Ollama, the 150% probe used a stub. Hardware keypress and actual clipboard writes were not tested.
- PASS — Windows accessibility read of fictional selections in Notepad, Brave and an isolated VS Code with accessibility enabled. VS Code needed time to publish the selection. This tested the reader separately from the consent flow. Unavailable fields fall back to manual copy.
- PASS — Live Ollama and ChatGPT grammar correction on a fictional sentence. Also tested local summary, custom question and Hinglish. An earlier prompt echoed JSON and a later version sometimes repeated English. Final local Hinglish sample retained the project name and number with fixed examples. Other language pairs and arbitrary documents remain unverified.

### Phase 2 performance

The initial warm local grammar prompt returned JSON in 313 ms to first preview and 837 ms total at the median. The final plain-text prompt ran on llama3.2:latest with three warm samples. Median first preview was 423 ms and median completion was 820 ms. Slowest warm values were 615 ms and 1,050 ms. The first observed final request took 1,251 ms and 1,748 ms respectively. Cold load was not isolated. ChatGPT via Codex took 4.05 s to first preview and 4.22 s total on one corrected example. The separate local desktop test took 1.5 s including UI work.

| Paired source panel probes | Phase 1 | Phase 2 |
| --- | --- | --- |
| Panel creation with 100 ms settle | 1,216 ms | 670 ms |
| Simulated wake callback, slowest of four | 9.78 ms | 4.21 ms |
| Idle CPU snapshot, one core | 1.6% | 4.7% |
| Process memory | 131.6 MiB | 131.7 MiB |

These short observations during packaging are noisy. They do not establish sustained performance changes. Full startup, microphone recognition, real wake latency and audible playback were not benchmarked in this phase.
