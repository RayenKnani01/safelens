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
    """Windows : charge une seule fois les DLL CUDA installées par pip (nvidia-cublas-cu12, nvidia-cudnn-cu12).

    Whisper (CTranslate2) et YOLO (PyTorch) doivent partager le MÊME cuDNN : PyTorch embarque le sien, plus ancien,
    et deux versions dans un même processus le font planter (« Could not load symbol cudnnGetLibConfig »).
    On précharge donc la version pip avant tout import de torch ; Windows réutilise ensuite ces modules déjà chargés.
    """
    if sys.platform != "win32":
        return
    import ctypes

    root = os.path.join(sys.prefix, "Lib", "site-packages", "nvidia")
    for d in glob.glob(os.path.join(root, "*", "bin")):
        os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
    order = ["cublas", "cudnn"]  # cuBLAS d'abord : cuDNN en dépend
    for lib in order:
        dlls = sorted(glob.glob(os.path.join(root, lib, "bin", "*.dll")), key=lambda p: (not os.path.basename(p).startswith(("cublasLt", "cudnn64")), p))
        for dll in dlls:
            try:
                ctypes.WinDLL(dll)
            except OSError as e:  # une DLL optionnelle absente : on continue
                log.debug("DLL CUDA non chargée %s : %s", dll, e)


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
