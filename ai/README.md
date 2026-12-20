# IA SafeLens

| Composant | Outil | Où |
| --- | --- | --- |
| Détection de dangers | YOLO11 (Ultralytics), transfer learning depuis COCO | entraînement sur Colab / Kaggle (GPU gratuit) |
| Transcription | Whisper (faster-whisper) | [`service/`](service/) — service Python appelé par l'API |
| Rapport | LLM via Ollama (qwen2.5:3b) | serveur, local (Sprint 4) |

## Détection de dangers — 8 classes
`person, helmet, no_helmet, vest, no_vest, fire, smoke, spill` (fuites et déversements regroupés dans `spill`).

## Étapes (Sprint 2)
1. Sur **universe.roboflow.com**, choisir 1 jeu par thème (EPI, feu/fumée, déversements), au format **YOLOv8**,
   et recopier workspace / project / version dans [`datasets/sources.yaml`](datasets/sources.yaml) avec la licence et la citation.
2. Ouvrir [`notebooks/train_safelens.ipynb`](notebooks/train_safelens.ipynb) dans Colab ou Kaggle, avec GPU.
   Il télécharge les jeux, les fusionne, entraîne, évalue sur le test et exporte en TFLite.
3. Garder `best.pt`, le `.tflite` et `test_metrics.json` (hors Git) ; reporter les métriques dans le rapport.

En local, la fusion seule :
```bash
pip install pyyaml
python ai/scripts/merge_datasets.py ai/datasets/raw/* --out ai/datasets/merged
```
Le script relie les classes par leur nom (`SYNONYMS`), convertit les polygones en boîtes, met 10 % du train
de côté quand un jeu n'a pas de test, et affiche le nombre de boîtes par classe et par split.

## Critère de recette
mAP@0.5 ≥ 0,80 sur le jeu de test (cahier des charges, §11). Citer chaque jeu de données (CC BY 4.0) dans le rapport.
YOLO est sous licence AGPL-3.0 : à revoir avant un usage interne en production.
