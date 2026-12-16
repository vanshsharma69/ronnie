# Contributing to Ronnie

Thanks for helping! 🎉 Please follow our [code of conduct](CODE_OF_CONDUCT.md).

## Getting started

1. Fork the repo and clone your fork.
2. Set up the project (Windows, Python 3.12):
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\scripts\setup.ps1
   ```
3. Run the app: `.\scripts\run.ps1` (or double-click `run.cmd`).
4. Run the tests: `.\.venv\Scripts\python.exe -m pytest -q`
5. Lint: `.\.venv\Scripts\python.exe -m ruff check app tests`

## Picking a task

- Browse [TASKS.md](TASKS.md) or the GitHub issues. 🟢 tasks are great first contributions.
- Comment on the issue before starting so two people don't do the same work.
- Bigger changes (anything 🔴, or new dependencies): open an issue to discuss the approach first.

## Pull requests

- Keep each PR focused on one task, and reference the issue (`Closes #12`).
- Add or update tests for behavior changes.
- Never commit secrets, API keys, personal data, `models/`, `build/` or `dist/`.
- Every action that touches the user's computer, accounts or screen must go through the permission system (`app/permissions.py`).
- Never scrape or automate websites against their terms. Ronnie works through the user's own browser and asks before acting (see how `app/web.py` reads YouTube results).
- Only add code, images, voices or models whose license lets them be redistributed under GPL-3.0, and list them in `THIRD_PARTY_NOTICES.md`.
- Be kind in reviews.

## License

By contributing you agree that your contributions are licensed under the GNU GPL v3.0 or later (see [LICENSE](LICENSE)).
