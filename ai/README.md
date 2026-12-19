# IA SafeLens

| Composant | Outil | Où |
| --- | --- | --- |
| Détection de dangers | YOLO11 (Ultralytics) | entraînement sur Google Colab / Kaggle (GPU gratuit) |
| Transcription | Whisper (faster-whisper) | serveur |
| Rapport | LLM via Ollama (qwen2.5:3b) | serveur, local |

## Jeux de données (Sprint 2)
Télécharger depuis Roboflow Universe au format **YOLOv8** dans `ai/datasets/<nom>/` :
- Construction Site Safety (casque, gilet, personne)
- KAGGLE_FIRE ou Fire & Smoke (feu, fumée)
- SE - Spill Data / oil-leaks-detection (fuites, déversements)

Fusionner les classes dans `datasets/data.yaml`, puis :
```bash
pip install ultralytics
python scripts/train_yolo.py
```
Citer chaque jeu de données (licence CC BY 4.0) dans le rapport.
