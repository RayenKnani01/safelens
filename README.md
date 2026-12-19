# SafeLens — plateforme IA d'inspection et de gestion HSE

Monorepo du PFE (ETAP). Mobile (Flutter) pour le terrain, back-office web (React) pour les managers, API FastAPI, pipeline IA (YOLO11, Whisper, LLM via Ollama).

## Structure
| Dossier | Contenu |
| --- | --- |
| `backend/` | API FastAPI, modèles SQLAlchemy, tâches IA |
| `web/` | Back-office React + Vite + TypeScript |
| `mobile/` | Application Flutter (Android) |
| `ai/` | Données, entraînement YOLO, tests Whisper/LLM |
| `docs/` | Conception, UML, checklist des sprints |

## Démarrage rapide
```bash
cp .env.example .env
docker compose up -d            # PostgreSQL+pgvector, Redis, MinIO, Ollama, API
curl http://localhost:8000/health
```
- API : http://localhost:8000/docs
- MinIO : http://localhost:9001 (minioadmin / minioadmin)

Web : `cd web && npm install && npm run dev` → http://localhost:5173
Mobile : voir `mobile/README.md`.

## Branches
`main` (stable) ← `dev` ← `feature/<nom>` · une pull request par fonctionnalité.
