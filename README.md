# SafeLens — Project Hub
AI-powered HSE inspection platform (ETAP PFE). This repo holds docs, the full-stack Docker Compose, and AI training scripts.

| Repo | Role |
|---|---|
| [safelens-backend](https://github.com/RayenKnani01/safelens-backend) | FastAPI API, models, AI workers |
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
cp .env.example .env
docker compose up -d        # API on http://localhost:8000/health
docker compose exec ollama ollama pull qwen2.5:3b
```
Git flow in every repo: `feature/xxx` → `dev` → `main`.
