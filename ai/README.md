# IA SafeLens

| Composant | Outil | Où |
| --- | --- | --- |
| Détection de dangers | YOLO11 (Ultralytics), transfer learning depuis COCO | entraînement local (GPU) ou Colab ; [`service/`](service/) `/detect` |
| Transcription | Whisper (faster-whisper) | [`service/`](service/) — service Python appelé par l'API |
| Rapport | LLM via Ollama (qwen2.5:3b) | [`service/`](service/) `/report` |

## Détection de dangers — 8 classes
`person, helmet, no_helmet, vest, no_vest, fire, smoke, spill` (fuites et déversements regroupés dans `spill`).

## Entraîner (Sprint 4)
Jeux publics sans compte, détaillés avec leur licence dans [`datasets/sources.yaml`](datasets/sources.yaml).
Sur un PC avec GPU NVIDIA (testé : RTX 3050 4 Go) :
```powershell
python -m venv .venv-train; .venv-train\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install ultralytics pyyaml huggingface_hub
python ai/scripts/download_datasets.py
python ai/scripts/merge_datasets.py ai/datasets/raw/fire_smoke ai/datasets/raw/hardhat ai/datasets/raw/ppe_site --out ai/datasets/merged --cap hardhat=4000
python ai/scripts/train_yolo.py --data ai/datasets/merged/data.yaml --epochs 40 --batch 8
```
Sans GPU : le notebook [`notebooks/train_safelens.ipynb`](notebooks/train_safelens.ipynb) sur Colab / Kaggle.
Copier ensuite `best.pt` vers `ai/service/models/safelens_yolo11n.pt` : le service l'utilise pour `/detect`.

Le script de fusion relie les classes par leur nom (`SYNONYMS`), lit les exports YOLO et COCO, convertit les
polygones en boîtes, met 10 % du train de côté quand un jeu n'a pas de test, et affiche les boîtes par classe.

## Critère de recette
mAP@0.5 ≥ 0,80 sur le jeu de test (cahier des charges, §11). Citer chaque jeu de données (CC BY 4.0) dans le rapport.
YOLO est sous licence AGPL-3.0 : à revoir avant un usage interne en production.
