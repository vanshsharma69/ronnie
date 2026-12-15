# Open tasks (50)

Pick a task, open or comment on its GitHub issue so others know you're working on it, and send a PR. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

Each task has a difficulty: 🟢 good first issue · 🟡 medium · 🔴 hard. Area labels are in brackets.

---

## A. Good first issues (1–10)

1. 🟢 **[docs] Add screenshots/GIF to README.** Record a 10-second GIF of Ronnie appearing, chatting and setting a reminder.
2. 🟢 **[setup] Check for Python 3.12 in `run.cmd`.** If `py -3.12` is missing, show a friendly message with the python.org download link instead of a raw error.
3. 🟢 **[setup] Show download progress in `scripts/voices.ps1`.** Print the file size and progress, and retry a failed download once.
4. 🟢 **[ci] Add a GitHub Actions workflow** that runs `ruff check` and `pytest -q` on `windows-latest` with Python 3.12 for every PR.
5. 🟢 **[lint] Fix the 2 known lint warnings.** F841 in `tests/test_live.py` and E741 in `tests/test_web.py`.
6. 🟢 **[docs] Write `docs/FAQ.md`.** Cover the most common setup questions: tray, mic permissions, Ollama, execution policy.
7. 🟢 **[repo] Add issue templates and a PR template.** Bug report, feature request and new-language templates in `.github/`.
8. 🟢 **[ui] Add tooltips** to every button in the chat panel and the Settings window.
9. 🟢 **[i18n] Add more Hindi/Hinglish test phrases** to `tests/test_todos_voice.py` (dates, times, "parso", "agle somvar").
10. 🟢 **[docs] Add a `CHANGELOG.md`** in Keep-a-Changelog format, starting from v0.3.0.

## B. Voice and language (11–18)

11. 🟡 **[voice] Benchmark Whisper tiny / base / small** for Hindi and Hinglish on CPU and GPU, and publish word error rate and latency in `docs/PERFORMANCE.md`.
12. 🟡 **[voice] Add a model picker for speech recognition** in Settings → Voice (tiny / base / small, CPU / GPU / auto).
13. 🟡 **[voice] Improve wake-word accuracy.** Reduce false wake-ups (`app/providers/wake.py`), add a sensitivity slider and a test clip set.
14. 🟡 **[voice] Add a push-to-talk global hotkey** as an alternative to the wake word.
15. 🟡 **[voice] Let the user choose voices** for Piper, with a preview button in Settings.
16. 🔴 **[voice] Stream text-to-speech.** Start speaking the first sentence while the rest of the reply is still generating.
17. 🟡 **[i18n] Add more Indian languages** (Marathi, Tamil, Bengali): recognition, Piper voice and command parsing.
18. 🟡 **[i18n] Translate the UI.** Move UI strings into a translation layer (Qt `.ts` files) and add Hindi.

## C. Features and UX (19–28)

19. 🟡 **[feature] Smart reminders, phase 3.** Add repeating reminders (daily, weekly, every Monday) in `app/todos.py`, plus UI.
20. 🟡 **[feature] Intelligent file finder, phase 4.** "find the PDF I downloaded yesterday about taxes" using Windows Search.
21. 🟡 **[feature] Character emotions, phase 5.** Animate happy, thinking, sleepy and confused states based on the conversation.
22. 🟡 **[feature] Plugin system for tools.** Let contributors add a new tool (weather, calculator…) as one Python file in `app/plugins/`.
23. 🟢 **[feature] Weather tool** using the free Open-Meteo API (no key needed).
24. 🟡 **[feature] Local memory backend.** Store memory in SQLite with no Supabase account needed, and sync to the cloud optionally.
25. 🟡 **[ui] Dark/light theme and accent color** in Settings.
26. 🟡 **[ui] Multi-monitor support.** Remember which monitor Ronnie was on, and handle a monitor being unplugged.
27. 🟡 **[feature] Export/import settings and to-dos** as a single JSON file.
28. 🔴 **[feature] Support more local LLM runtimes**: LM Studio and llama.cpp server through an OpenAI-compatible endpoint setting.

## D. Quality, packaging and security (29–36)

29. 🟡 **[packaging] Build a Windows installer** with Inno Setup (`scripts/installer.iss`) and attach it to GitHub Releases automatically.
30. 🟡 **[ci] Release workflow.** On a git tag, build the PyInstaller `.exe` on CI and upload it as a release asset.
31. 🟡 **[packaging] Auto-update check.** On startup, check GitHub Releases for a newer version and offer to download it.
32. 🟡 **[refactor] Split `app/main.py` (~70 KB)** into smaller modules (tray, panel, controller) without changing behavior.
33. 🟡 **[refactor] Split `app/tasks.py` (~70 KB)** into one module per task type.
34. 🟡 **[tests] Raise test coverage**, add a `pytest-cov` report to CI, and target 70% for `app/`.
35. 🟡 **[security] Threat-model the permission system.** Review `app/permissions.py` against prompt injection from web pages and screen text, and add tests.
36. 🟢 **[security] Add `SECURITY.md`** with how to report vulnerabilities privately.

## E. Take Ronnie live to the cloud (37–50)

The goal is a hosted **Ronnie Cloud**, so anyone can use Ronnie from a browser or phone while the Windows app keeps working locally.

37. 🔴 **[cloud] Separate the "brain" from the desktop UI.** Move agent, router, memory and to-dos into a `core/` package with no PySide6 or Windows imports.
38. 🔴 **[cloud] Create a FastAPI server (`server/`)** that exposes `core` as a REST + WebSocket API: `/chat` (streaming), `/todos`, `/memory`, `/health`.
39. 🟡 **[cloud] Dockerize the server.** Add a `Dockerfile` and `docker-compose.yml` (server + Ollama + Postgres) so `docker compose up` runs everything locally.
40. 🟡 **[cloud] Add a cloud LLM provider.** Pluggable OpenAI / Anthropic / Groq / OpenRouter support, configured by environment variables, with keys never in the repo.
41. 🟡 **[cloud] Speech in the cloud.** Add `/stt` (faster-whisper) and `/tts` (Piper) endpoints that take and return audio.
42. 🔴 **[cloud] Web client.** A small web app (React or Svelte) with chat, voice button, to-dos and memory timeline, talking to the API.
43. 🟡 **[cloud] Authentication.** Use Supabase Auth (email + Google login) with JWT checks on every API route, reusing the existing RLS migrations.
44. 🟡 **[cloud] Move to-dos to Postgres** with per-user rows, and send reminder notifications by web push and email.
45. 🟡 **[cloud] Desktop ↔ cloud sync.** The Windows app can sign in and sync to-dos and memory with the server, offline-first.
46. 🟡 **[cloud] Deploy guide and one-click deploy** for Render / Railway / Fly.io, plus Supabase for the database.
47. 🟡 **[cloud] CI/CD.** Build and push the Docker image to GitHub Container Registry, and deploy to staging on merge to `main`.
48. 🟡 **[cloud] Rate limiting, usage quotas and cost guardrails** per user, so the public demo can't run up an LLM bill.
49. 🟡 **[cloud] Observability.** Structured logs, a `/metrics` endpoint for Prometheus, error tracking with Sentry, and an uptime check.
50. 🔴 **[cloud] Mobile app (PWA first).** Make the web client installable on phones, with a voice button and reminder notifications.

---

### Suggested order for the cloud track

`37 → 38 → 39 → 40 → 43 → 42 → 41 → 44 → 46 → 47 → 48 → 49 → 45 → 50`

Start with 37 and 38: once the core runs without Windows, everything else in section E can be worked on in parallel.
