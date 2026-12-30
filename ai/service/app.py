"""
Service IA DerrickSafe — transcription vocale (Whisper via faster-whisper).

    uvicorn app:app --port 8001

POST /transcribe  (multipart « file ») -> {text, language, duration, segments}
POST /detect      (multipart « file », une photo) -> {detections, counts, hazards}   503 si modèle non entraîné
POST /report      (JSON) -> rapport proposé par le LLM (Ollama)                     503 si Ollama indisponible
GET  /health      -> état des modèles

Variables : WHISPER_MODEL (défaut large-v3-turbo sur GPU, small sur CPU), WHISPER_DEVICE (auto|cuda|cpu, défaut auto :
GPU NVIDIA s'il y en a un), WHISPER_COMPUTE (float16 sur GPU, int8 sur CPU), DETECTOR_DEVICE (auto|0|cpu), WHISPER_LANGUAGE (forcer une langue), WHISPER_LANGUAGES (langues autorisées, défaut fr,ar), MAX_AUDIO_MB (défaut 25).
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

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile

import gpu  # noqa: F401 - doit précéder le chargement des modèles (DLL CUDA sous Windows)
import detection
import assistant
import report

log = logging.getLogger("safelens.ai")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

DEVICE = gpu.whisper_device()
# Sur GPU : large-v3-turbo, bien meilleur en arabe / derja ; sur CPU : small (rapide).
MODEL_NAME = os.getenv("WHISPER_MODEL", "large-v3-turbo" if DEVICE == "cuda" else "small")
# int8_float16 : ~1 Go de mémoire GPU, pour cohabiter avec le LLM sur une carte de 4 Go.
COMPUTE = os.getenv("WHISPER_COMPUTE", "int8" if DEVICE == "cpu" else "int8_float16")
LANGUAGES = {"fr", "ar", "en"}
FORCED_LANGUAGE = os.getenv("WHISPER_LANGUAGE") or None
# Langues attendues sur site : la détection automatique est limitée à celles-ci (derja → « ar »).
ALLOWED_LANGUAGES = [x.strip() for x in os.getenv("WHISPER_LANGUAGES", "fr,ar").split(",") if x.strip()]
MAX_AUDIO_BYTES = int(float(os.getenv("MAX_AUDIO_MB", "25")) * 1024 * 1024)

# Amorce : oriente Whisper vers le vocabulaire HSE et le mélange derja / français.
# Pas d'invite par défaut : avec une invite (même en « hotwords »), large-v3-turbo saute souvent la première phrase
# de la note, qui donne justement le site et le lieu (« Signalement à El Borma, au parc à tubes… »).
INITIAL_PROMPT = os.getenv("WHISPER_PROMPT", "").strip() or None


class Transcriber(Protocol):
    def transcribe(self, path: str, language: str | None = None) -> dict[str, Any]: ...


class WhisperTranscriber:
    def __init__(self) -> None:
        from faster_whisper import WhisperModel  # import tardif : les tests n'en ont pas besoin

        t = time.time()
        self.device, self.compute = DEVICE, COMPUTE
        log.info("Chargement du modèle Whisper « %s » (%s, %s)…", MODEL_NAME, self.device, self.compute)
        try:
            self.model = WhisperModel(MODEL_NAME, device=self.device, compute_type=self.compute)
        except Exception as e:  # noqa: BLE001 - GPU présent mais bibliothèques CUDA manquantes
            if self.device == "cpu":
                raise
            log.warning("Whisper sur GPU impossible (%s) : repli sur le CPU", e)
            self.device, self.compute = "cpu", "int8"
            self.model = WhisperModel("small", device="cpu", compute_type="int8")
        self.lock = threading.Lock()  # un seul décodage à la fois
        log.info("Modèle prêt en %.1f s", time.time() - t)

    def pick_language(self, path: str) -> str | None:
        """Langue la plus probable parmi ALLOWED_LANGUAGES (None = laisser Whisper décider)."""
        if FORCED_LANGUAGE or not ALLOWED_LANGUAGES:
            return FORCED_LANGUAGE
        try:
            from faster_whisper import decode_audio

            _, _, probs = self.model.detect_language(decode_audio(path), vad_filter=True)
            allowed = [(lang, p) for lang, p in probs if lang in ALLOWED_LANGUAGES]
            return max(allowed, key=lambda x: x[1])[0] if allowed else None
        except Exception as e:  # noqa: BLE001 - ancienne version de faster-whisper, audio trop court…
            log.info("Choix de langue impossible (%s) : détection automatique", e)
            return None

    def transcribe(self, path: str, language: str | None = None) -> dict[str, Any]:
        with self.lock:
            language = language or self.pick_language(path)
            segments, info = self.model.transcribe(
                path, language=language, vad_filter=True, beam_size=5, initial_prompt=INITIAL_PROMPT,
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
        def warm() -> None:
            get_transcriber()  # Whisper d'abord, puis le modèle de rédaction, pour qu'ils tiennent ensemble sur le GPU
            try:
                llm = report.get_llm()
                if hasattr(llm, "warm_up"):
                    llm.warm_up()
            except Exception as e:  # Ollama pas encore lancé : il se chargera au premier rapport
                logging.getLogger(__name__).warning("Préchargement du modèle de rédaction impossible : %s", e)

        threading.Thread(target=warm, daemon=True).start()
    yield


app = FastAPI(title="DerrickSafe AI", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, Any]:
    loaded = get_transcriber.cache_info().currsize > 0
    return {
        "status": "ok", "model": MODEL_NAME, "device": getattr(get_transcriber(), "device", DEVICE) if loaded else DEVICE, "loaded": loaded,
        "detector": {"weights": detection.WEIGHTS.name, "available": detection.WEIGHTS.exists()},
        "llm": {"url": report.OLLAMA_URL, "model": report.LLM_MODEL},
    }


@app.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str | None = Form(None, description="fr, ar ou en (choisie par l'inspecteur) ; vide = automatique"),
    transcriber: Transcriber = Depends(get_transcriber),
) -> dict[str, Any]:
    language = (language or "").strip().lower() or None
    if language and language not in LANGUAGES:
        raise HTTPException(400, "Langue non prise en charge : fr, ar ou en")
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
        result = transcriber.transcribe(path, language)
    except Exception as e:  # fichier illisible, codec inconnu…
        log.exception("Transcription impossible")
        raise HTTPException(422, f"Audio illisible : {e}") from e
    finally:
        os.unlink(path)
    result["processing_seconds"] = round(time.time() - t, 2)
    log.info("%s : %s, %.1f s audio, %.1f s de calcul", file.filename, result.get("language"), result.get("duration") or 0,
             result["processing_seconds"])
    return result


MAX_IMAGE_BYTES = 15 * 1024 * 1024


def _detector() -> detection.Detector:
    try:
        return detection.get_detector()
    except detection.ModelNotReady as e:
        raise HTTPException(503, str(e)) from e


@app.post("/detect")
async def detect(file: UploadFile = File(...), detector: detection.Detector = Depends(_detector)) -> dict[str, Any]:
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if not data:
        raise HTTPException(400, "Image vide")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image trop lourde (max 15 Mo)")
    suffix = Path(file.filename or "photo.jpg").suffix or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    t = time.time()
    try:
        result = detector.detect(path)
    except Exception as e:
        log.exception("Détection impossible")
        raise HTTPException(422, f"Image illisible : {e}") from e
    finally:
        os.unlink(path)
    result.update(detection.summarize(result["detections"]))
    result["processing_seconds"] = round(time.time() - t, 2)
    return result


@app.post("/report")
def make_report(req: report.ReportRequest, llm: report.LlmClient = Depends(report.get_llm)) -> dict[str, Any]:
    try:
        return report.generate(req, llm)
    except report.LlmUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except ValueError as e:
        raise HTTPException(502, str(e)) from e


# ---------- assistant (recherche, questions, synthèses) ----------

def _llm_call(fn, *args):
    try:
        return fn(*args)
    except report.LlmUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


@app.post("/embed")
def embed(req: assistant.EmbedRequest, embedder: assistant.Embedder = Depends(assistant.get_embedder)) -> dict[str, Any]:
    return _llm_call(assistant.embed, req, embedder)


@app.post("/ask")
def ask(req: assistant.AskRequest, llm: report.LlmClient = Depends(report.get_llm)) -> dict[str, Any]:
    return _llm_call(assistant.ask, req, llm)


@app.post("/summary")
def monthly_summary(req: assistant.SummaryRequest, llm: report.LlmClient = Depends(report.get_llm)) -> dict[str, Any]:
    return _llm_call(assistant.summary, req, llm)


@app.post("/handover")
def handover(req: assistant.HandoverRequest, llm: report.LlmClient = Depends(report.get_llm)) -> dict[str, Any]:
    return _llm_call(assistant.handover, req, llm)
