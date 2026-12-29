# Service IA DerrickSafe (Python)

Transcription des notes vocales avec **Whisper** (faster-whisper), appelée par l'API NestJS.
YOLO (détection d'images) s'ajoutera ici au Sprint 4.

## Lancer sur Windows (sans Docker)
```powershell
cd ai\service
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\uvicorn app:app --port 8001
```
Au premier lancement, le modèle (`small`, ~460 Mo) se télécharge automatiquement. Ensuite il est en cache.
Dans `safelens-backend/.env` : `AI_SERVICE_URL=http://localhost:8001`.

## Réglages
| Variable | Défaut | Rôle |
|---|---|---|
| `WHISPER_MODEL` | `small` | `base` = plus rapide, `medium` = meilleur sur la derja mais lent sur CPU |
| `WHISPER_LANGUAGE` | auto | forcer `fr` ou `ar` |
| `WHISPER_DEVICE` / `WHISPER_COMPUTE` | `cpu` / `int8` | `cuda` / `float16` avec un GPU NVIDIA |
| `MAX_AUDIO_MB` | `25` | taille max d'un fichier |

## API
- `POST /transcribe` (multipart `file`) → `{text, language, language_probability, duration, segments, processing_seconds}`
- `GET /health` → `{status, model, loaded}`

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q tests        # sans modèle : Whisper est remplacé par un faux
```

## GPU (NVIDIA)
Par défaut le service utilise le GPU s'il y en a un (`WHISPER_DEVICE=auto`, `DETECTOR_DEVICE=auto`) et repasse
sur le CPU sinon. Ollama utilise le GPU de lui-même (`ollama ps` → « 100% GPU »).
```powershell
.venv\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
.venv\Scripts\pip install -r requirements-detect.txt -r requirements-gpu.txt
```
`GET /health` indique le matériel utilisé (`device`).
