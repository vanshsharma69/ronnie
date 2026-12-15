"""Local inference device discovery for Windows."""

import ctypes as ct
import os
from pathlib import Path
from functools import lru_cache


@lru_cache
def cuda_ready():
    if os.name != "nt":
        return False
    import ctranslate2

    if not ctranslate2.get_cuda_device_count():
        return False
    folder = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/lib/ollama/cuda_v12"
    if (folder / "cublas64_12.dll").is_file():
        # CTranslate2 loads cuBLAS lazily by name. Keep the libraries loaded.
        _libraries.extend(
            ct.WinDLL(str(folder / name)) for name in ("cublasLt64_12.dll", "cublas64_12.dll")
        )
    else:
        _libraries.append(ct.WinDLL("cublas64_12.dll"))
    return True


_libraries = []
