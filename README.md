# DerrickSafe (formerly SafeLens) — Project Hub
AI-powered HSE inspection platform (ETAP PFE). This repo holds docs, the full-stack Docker Compose, and AI training scripts.

| Repo | Role |
|---|---|
| [safelens-backend](https://github.com/RayenKnani01/safelens-backend) | NestJS API + MongoDB Atlas (Mongoose) |
| [safelens-web](https://github.com/RayenKnani01/safelens-web) | React back-office |
| [safelens-mobile](https://github.com/RayenKnani01/safelens-mobile) | Flutter field app |

## Run the full stack
Clone all repos side by side:
```
workspace/
  safelens/            # this hub
  safelens-backend/
  safelens-web/
  safelens-mobile/
```
```bash
cd safelens
cp .env.example .env        # paste your MongoDB Atlas URI
docker compose up -d        # API docs on http://localhost:3000/docs
docker compose exec ollama ollama pull qwen2.5:3b
```
Git flow in every repo: `feature/xxx` → `dev` → `main`.

## Stack
NestJS (API) · MongoDB Atlas (data) · React + Vite (web) · Flutter (mobile) · MinIO (media) · Redis (queues) · Ollama (LLM).
Vision (YOLO) and speech (Whisper) are Python models: they will run in a small Python AI service called by the API (Sprint 3–4), trained with the scripts in `ai/`.
