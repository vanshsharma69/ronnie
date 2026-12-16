# Third-party notices

Ronnie's own source code is licensed under the GNU GPL v3.0 or later (see [LICENSE](LICENSE)). Dependencies and models keep their own licenses. A generated inventory is in [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md), and the license files of installed packages are in [licenses/](licenses/).

- [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/licenses.html) and Shiboken are under LGPL-3.0. They are dynamically loaded in the one-directory build.
- [Piper TTS](https://github.com/OHF-Voice/piper1-gpl) 1.9.1 is GPL-3.0-or-later, with eSpeak NG data. This is why Ronnie is GPL-3.0.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and [Whisper](https://github.com/openai/whisper) are MIT. The converted Whisper weights, CTranslate2, Silero VAD, ONNX Runtime and PyAV/FFmpeg have their own licenses.
- Voice models are **not included in this repository**. `scripts/voices.ps1` downloads them for developers. The release download includes only the English voice. The Hindi voice is never redistributed: the app downloads it from the Piper voices project for each user the first time it is needed.
  - [en_US LJ Speech medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD): public-domain source dataset.
  - [hi_IN Pratham medium](https://huggingface.co/rhasspy/piper-voices/blob/main/hi/hi_IN/pratham/medium/MODEL_CARD): [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), **non-commercial use only**.
- YouTube: Ronnie does not download or scrape YouTube pages. It opens YouTube in the user's own browser and reads the visible result links through the Windows accessibility API, the same text a screen reader hears. Use is subject to [YouTube's Terms of Service](https://www.youtube.com/t/terms).
- Google OAuth, Gmail, OpenAI/Codex, Ollama models and Supabase have their own terms of service. Windows and WhatsApp are third-party products. Ronnie has no affiliation with or endorsement from any of them, or from OpenAI's Skydive, which the README names only for comparison.
- The Ronnie character image was generated for this project. The animation is project code.

This list is informational and not legal advice.
