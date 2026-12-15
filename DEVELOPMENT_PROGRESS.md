# Ronnie development log

## 15 December 2026 · Phase 2

The user requested the Smart Clipboard Assistant after Phase 1. Implemented 14 text actions, selection reading, a configurable shortcut, explicit external consent and confirmed draft edits. The source UI and separate Phase 2 executable passed verification. 413 tests passed. See [usage](docs/CLIPBOARD.md) and [measurements and limitations](RONNIE_FEATURE_ROADMAP.md). Phase 2 user approval is pending.

## 15 December 2026 · Phase 1

Implemented the Supabase memory timeline, consent controls, natural-language recall and short session summaries. Built and smoke-tested a separate review executable. All 372 automated tests passed. Verified both providers with synthetic project data. Hosted database verification and explicit Phase 1 approval remain pending. See [the feature roadmap](RONNIE_FEATURE_ROADMAP.md) for results, limitations and file inventory.

## ChatGPT and voice update

Ronnie 0.2 was built, checked and launched in place of the first executable. The shortcut target is unchanged. The earlier build is in build/Ronnie-v1-backup. Settings now has a sidebar and a dedicated Intelligence page. The default provider on this installation is ChatGPT via Codex. Direct API credentials are unnecessary. Codex App Server 0.177.4 reported an active ChatGPT session. A live synthetic two-color vision request returned the correct answer in three streamed updates. The executable's account probe succeeded. No sign-out or account switch was performed.

44 isolated tests passed. The Windows UI probe confirmed the updated controls, hidden API field, native overlay and test hotkey registration. The two-tap microphone test used a simulated transcript and verified denial and cancellation on hide. Windows confirmed support for 16 kHz mono input. Live microphone recording and end-to-end guidance on a personal window remain unverified. See docs/TESTING.md.

## Initial build
Windows 11 Home 26300, i5-11300H, 7.8 GiB usable RAM (1.09 GiB free at inspection), 8.23 GB free on E, Iris Xe and GTX 1650 4 GB compute 7.5. 1920×1080, registry DPI 120. Intel microphone array, Realtek speakers, English Hazel, David and Zira. Brave, Chrome, Edge and WhatsApp Desktop installed. Python 3.12 selected over 3.13. Start with multilingual tiny CPU int8, one worker, no CUDA runtime required.

- [x] Launch overlay and chat. Native hit testing passed after correcting position restoration. Synthetic English transcription and brief Windows speech playback tested.
- [x] Permissions, AI and cloud memory code. Live authentication pending.
- [x] Gmail code, mocked history and quiet hours. Live account pending.
- [x] Screen guidance code. UIA found a dedicated fixture after enforcing worker DPI awareness.
- [x] Restricted input and manual WhatsApp handoff. No live input or message sent.
- [x] Package, measure and record verification. Desktop shortcut created. Installer script provided, not compiled.

## 14 December 2026

The isolated suite grew from 15 to 18, 21, 23, 27 and finally 38 passing tests. pip check found no broken requirements. Ruff checks passed. See [verification matrix](docs/TESTING.md) and [measurements](docs/PERFORMANCE.md). The microphone dialog was exercised with a mocked transcript. No microphone audio was captured. The shell Store detector matched WhatsApp Desktop without opening it.

The first packaged probe exposed an STA/MTA conflict in the test. UIA imports now run on the automation worker. The next probe loaded the libraries but hung during cross-thread shutdown. After moving the exit request to the GUI thread, two independent packaged launches loaded the UI, devices, integration libraries, Tiny and VAD and exited with code 0. Their smoke log is in %LOCALAPPDATA%\Ronnie. PyInstaller warned that optional ONNX quantization tooling lacks onnx. The shipped VAD ran successfully.

Live work remains for microphone quality, Hindi speech, screen interpretation, physical input, accounts, synchronization and provider behavior. The PyAV file-decoding incompatibility is described in the performance notes. External account setup is intentionally local. No service keys are bundled. Follow [roadmap](docs/ROADMAP.md) for verification and expansion.
