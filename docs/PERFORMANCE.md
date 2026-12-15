# Measurements on the development laptop

Windows 11, Intel i5-11300H, 8 GB class RAM, CPU int8 multilingual Tiny, 125% scaling. See tests/desktop.py for the probe and DEVELOPMENT_PROGRESS.md for inventory. These are short development samples under varying machine load.

| Measurement | Observation |
|---|---|
| Qt source launch through first check | 1.332 s including an intentional 350 ms wait, imports and creation of a test window |
| Idle after panel and animation tests | 1.6% of one logical core over 5 s, 91.1 MiB working set including test harness. Other successful runs ranged from 0.9 to 2.8%. |
| Tiny load after import | 0.312 s |
| 3.805 s synthetic English PCM, auto language, VAD | 0.938 and 0.812 s. Both returned “Hello Ronnie. Please tell me the time.” |
| SAPI playback | First running status after 0.568 s. Stop scheduled 0.35 s later. Function returned 1.574 s from start. This measures software state, not speaker silence. |
| Native UIA lookup | 0.297 s for one sample button including first import in worker |
| Network model and end-to-end screen analysis | Unmeasured, provider unavailable |

The probe excludes model download and microphone latency. No recognition-quality claim follows from one synthetic utterance. The installed PyAV 19 file decoder rejected Faster Whisper's metadata_errors keyword when given a filename. Ronnie and the final benchmark use normalized mono float32 samples directly. File import is unsupported.

Model loading is lazy. Re-run on battery with a longer idle sample and representative Hindi and mixed-language recordings before changing model size. No CUDA dependencies are required.

## Response speed (15 December 2026, ChatGPT Plus, same laptop)

Medians of repeated runs; network time varies.

| Step | Before | After |
|---|---|---|
| Start Codex + read account | 0.9 s + 1.7–2.5 s on every request | once per session (warm connection) |
| Chat reply, text | ~5–6 s (spawn + account + default GPT-6.3 Astra 2.6 s) | 2.1 s (GPT-6.2 Sol, Fast mode) |
| Turn, Terra, text only | 2.18 s | 1.84 s with Fast mode |
| Turn, Terra, with screenshot | 2.79 s (PNG 1920 px, 208 KB) | 2.31 s (JPEG 1280 px, 118 KB, Fast mode) |
| Command routing via ChatGPT incl. screenshot | — | 2.5–2.8 s |
| Live turn: end of speech → first sentence ready | — | 2.75 s (capture 0.19 s) |
| Ollama llama3.2 command routing | 10.9 s cold (model unloaded after 5 idle min) | 0.9 s warm (kept loaded 60 min, pre-loaded when you talk) |

A window that doesn't answer UI Automation used to be able to stall a live turn or an agent click indefinitely; screen reads now have a hard deadline and fall back to the window title (ChatGPT still gets the screenshot).
