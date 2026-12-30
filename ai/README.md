# IA DerrickSafe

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

## Résultats

| Version | Données | mAP@0.5 (test) | Par classe (mAP@0.5) |
| --- | --- | --- | --- |
| v1 — 20/12/2026, YOLO11n, 40 époques, RTX 3050 | casques, chantier (Roboflow), feu/fumée DBA | **0,53** | casque 0,89 · sans casque 0,87 · fumée 0,96 · feu 0,72 · gilet 0,25 · personne 0,00 · sans gilet 0,00 |
| **v2 — 20/12/2026**, affinage de v1, 40 époques, RTX 3050 | v1 + Construction-PPE (Ultralytics) | **0,83** ✅ | fumée 0,96 · gilet 0,91 · casque 0,91 · personne 0,89 · sans casque 0,79 · feu 0,72 · sans gilet 0,65 |
| **v3 — 28/12/2026**, affinage de v2, 40 époques, RTX 3050 | v2 + 9 jeux de fuites et déversements (Roboflow, CC BY 4.0) | **0,84** ✅ sur le jeu de test de v2 | fumée 0,96 · gilet 0,92 · casque 0,90 · personne 0,90 · sans casque 0,79 · feu 0,71 · sans gilet 0,66 |

v3 est le modèle utilisé par le service et par le téléphone. v2 n'avait aucune photo de fuite et n'en voyait aucune.
Sur le jeu de test de v3, qui contient en plus 231 photos de fuites, la moyenne des huit classes est de 0,77, sous la cible
de 0,80 : la classe « déversement » n'est qu'à 0,315. Une flaque n'a pas de bord net, donc la boîte est rarement exacte ;
ce qui compte pour un rapport est de savoir si la photo est signalée (mesures dans [`eval/RESULTS.md`](eval/RESULTS.md)).

### Refaire v3
Les jeux de fuites demandent un compte Roboflow gratuit. La clé se met dans un fichier hors du dépôt.
```powershell
python ai/scripts/download_leaks.py --key-file ../roboflow.key
python ai/scripts/build_leaks.py --avoid ../photos-test ../photos-inspections
python ai/scripts/merge_datasets.py ai/datasets/raw/fire_smoke ai/datasets/raw/hardhat ai/datasets/raw/ppe_site ai/datasets/raw/construction_ppe ai/datasets/raw/leaks_clean --out ai/datasets/merged3 --cap hardhat=4000
python ai/scripts/train_yolo.py --data ai/datasets/merged3/data.yaml --model ai/service/models/safelens_yolo11n_v2.pt --epochs 40 --batch 8 --workers 2 --name safelens-v3
python ai/eval/class_threshold.py --label spill --model runs/detect/ai/runs/safelens-v3/weights/best.pt
```
Seuils : 0,35 pour toutes les classes (`DETECTOR_CONF`), 0,15 pour les fuites (`DETECTOR_CONF_SPILL`).

## Critère de recette
mAP@0.5 ≥ 0,80 sur le jeu de test (cahier des charges, §11). Citer chaque jeu de données (CC BY 4.0) dans le rapport.
YOLO est sous licence AGPL-3.0 : à revoir avant un usage interne en production.
