from unittest.mock import Mock
import sys
import threading
from app.providers import ai, voice, gpu


def test_llama_placement():
    assert ai.local_options("llama3.2:latest", temperature=0) == dict(
        num_gpu=99, num_ctx=4096, temperature=0
    )
    assert ai.local_options("another-model") == {}


def test_cuda_retry(monkeypatch):
    fake = Mock()
    fake.WhisperModel.side_effect = [RuntimeError("CUDA allocation failed"), Mock()]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    monkeypatch.setattr(voice, "_model", None)
    monkeypatch.setattr(voice, "_model_name", None)
    monkeypatch.setattr(gpu, "cuda_ready", lambda: True)
    monkeypatch.setattr(voice, "_decode", lambda *args: "hello")
    for _ in range(2):
        assert voice.transcribe(None, {}, threading.Event()) == "hello"
    assert [c.kwargs["device"] for c in fake.WhisperModel.call_args_list] == ["cuda", "cpu"]
