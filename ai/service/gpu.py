"""Choix du GPU (NVIDIA) pour les modèles du service, avec repli automatique sur le CPU.

Par défaut tout passe sur le GPU quand il y en a un : Whisper (CTranslate2) et YOLO (PyTorch).
Le LLM tourne dans Ollama, qui choisit lui-même le GPU.
"""
from __future__ import annotations

import glob
import logging
import os
import sys

log = logging.getLogger("safelens.ai.gpu")


def add_cuda_dlls() -> None:
    """Windows : Whisper (CTranslate2) et YOLO (PyTorch) doivent partager le MÊME cuDNN.

    Deux versions de cuDNN dans un même processus le font planter (« Could not load symbol cudnnGetLibConfig »,
    « WinError 127 … cudnn_cnn64_9.dll »). Si PyTorch est installé, on l'importe en premier : il charge ses propres
    DLL CUDA (cuBLAS, cuDNN 9), que CTranslate2 réutilise ensuite. Sans PyTorch, on rend visibles les DLL
    installées par pip (nvidia-cublas-cu12, nvidia-cudnn-cu12).
    """
    if sys.platform != "win32":
        return
    try:
        import torch  # noqa: F401 - charge torch/lib/*.dll

        return
    except Exception:  # noqa: BLE001 - pas de PyTorch (service sans détection)
        pass
    for d in glob.glob(os.path.join(sys.prefix, "Lib", "site-packages", "nvidia", "*", "bin")):
        os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def cuda_devices() -> int:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count()
    except Exception:  # noqa: BLE001 - pas de CTranslate2 / pas de pilote
        return 0


def torch_cuda() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except Exception:  # noqa: BLE001
        return False


def whisper_device() -> str:
    wanted = os.getenv("WHISPER_DEVICE", "auto")
    if wanted != "auto":
        return wanted
    return "cuda" if cuda_devices() > 0 else "cpu"


def detector_device() -> str:
    wanted = os.getenv("DETECTOR_DEVICE", "auto")
    if wanted != "auto":
        return wanted
    return "0" if torch_cuda() else "cpu"


add_cuda_dlls()
