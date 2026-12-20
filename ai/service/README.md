# Service IA SafeLens (Python)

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
