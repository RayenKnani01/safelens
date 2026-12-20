"""
Service IA SafeLens — transcription vocale (Whisper via faster-whisper).

    uvicorn app:app --port 8001

POST /transcribe  (multipart « file ») -> {text, language, duration, segments}
GET  /health      -> état et modèle chargé

Variables : WHISPER_MODEL (tiny|base|small|medium, défaut small), WHISPER_DEVICE (cpu|cuda),
WHISPER_COMPUTE (int8 sur CPU), WHISPER_LANGUAGE (vide = détection auto), MAX_AUDIO_MB (défaut 25).
"""
from __future__ import annotations

import logging
import os
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile

log = logging.getLogger("safelens.ai")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

MODEL_NAME = os.getenv("WHISPER_MODEL", "small")
DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
COMPUTE = os.getenv("WHISPER_COMPUTE", "int8" if DEVICE == "cpu" else "float16")
FORCED_LANGUAGE = os.getenv("WHISPER_LANGUAGE") or None
MAX_AUDIO_BYTES = int(float(os.getenv("MAX_AUDIO_MB", "25")) * 1024 * 1024)

# Amorce : oriente Whisper vers le vocabulaire HSE et le mélange derja / français.
INITIAL_PROMPT = os.getenv(
    "WHISPER_PROMPT",
    "Rapport HSE sur un site pétrolier : casque, gilet, EPI, fuite, déversement, fumée, feu, pompe, vanne, séparateur.",
)


class Transcriber(Protocol):
    def transcribe(self, path: str) -> dict[str, Any]: ...


class WhisperTranscriber:
    def __init__(self) -> None:
        from faster_whisper import WhisperModel  # import tardif : les tests n'en ont pas besoin

        t = time.time()
        log.info("Chargement du modèle Whisper « %s » (%s, %s)…", MODEL_NAME, DEVICE, COMPUTE)
        self.model = WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE)
        self.lock = threading.Lock()  # un seul décodage à la fois sur CPU
        log.info("Modèle prêt en %.1f s", time.time() - t)

    def transcribe(self, path: str) -> dict[str, Any]:
        with self.lock:
            segments, info = self.model.transcribe(
                path, language=FORCED_LANGUAGE, vad_filter=True, beam_size=5, initial_prompt=INITIAL_PROMPT,
            )
            segs = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments]
        return {
            "text": " ".join(s["text"] for s in segs).strip(),
            "language": info.language,
            "language_probability": round(info.language_probability, 3),
            "duration": round(info.duration, 2),
            "segments": segs,
        }


@lru_cache(maxsize=1)
def get_transcriber() -> Transcriber:
    return WhisperTranscriber()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Charge le modèle au démarrage (téléchargé au premier lancement), sauf en test.
    if os.getenv("SAFELENS_AI_LAZY") != "1":
        threading.Thread(target=get_transcriber, daemon=True).start()
    yield


app = FastAPI(title="SafeLens AI", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, Any]:
    loaded = get_transcriber.cache_info().currsize > 0
    return {"status": "ok", "model": MODEL_NAME, "device": DEVICE, "loaded": loaded}


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), transcriber: Transcriber = Depends(get_transcriber)) -> dict[str, Any]:
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(400, "Fichier audio vide")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, f"Fichier trop lourd (max {MAX_AUDIO_BYTES // 1024 // 1024} Mo)")

    suffix = Path(file.filename or "audio").suffix or ".bin"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    t = time.time()
    try:
        result = transcriber.transcribe(path)
    except Exception as e:  # fichier illisible, codec inconnu…
        log.exception("Transcription impossible")
        raise HTTPException(422, f"Audio illisible : {e}") from e
    finally:
        os.unlink(path)
    result["processing_seconds"] = round(time.time() - t, 2)
    log.info("%s : %s, %.1f s audio, %.1f s de calcul", file.filename, result.get("language"), result.get("duration") or 0,
             result["processing_seconds"])
    return result
