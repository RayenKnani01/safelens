"""Télécharge les jeux de données publics listés dans ai/datasets/sources.yaml (sans compte).

    python ai/scripts/download_datasets.py            # vers ai/datasets/raw/
Puis : python ai/scripts/merge_datasets.py ai/datasets/raw/* --out ai/datasets/merged --cap hardhat=4000
"""
import os
import sys
import time
import zipfile
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "datasets" / "raw"
t0 = time.time()


def log(*a):
    print(*a, f"({round(time.time() - t0)} s)", flush=True)


def zips(name, repo, parts):
    d = RAW / name
    for src, dst in parts:
        if (d / dst).exists() and any((d / dst).iterdir()):
            log(name, dst, "déjà là")
            continue
        z = hf_hub_download(repo, f"data/{src}.zip", repo_type="dataset", local_dir=d / "_zips")
        with zipfile.ZipFile(z) as f:
            f.extractall(d / dst)
        log(name, src, "->", dst)


RAW.mkdir(parents=True, exist_ok=True)
zips("ppe_site", "keremberke/construction-safety-object-detection", [("train", "train"), ("valid", "valid"), ("test", "test")])
# Jeu casque : valid + test seulement (~320 Mo au lieu de ~1 Go).
zips("hardhat", "keremberke/hard-hat-detection", [("valid", "train"), ("test", "valid")])
snapshot_download("KeenForgeAI/DBA_Fire_Smoke-corrected", repo_type="dataset", local_dir=RAW / "fire_smoke",
                  allow_patterns=["images/*", "labels/*", "data.yaml", "LICENSE", "README.md"], max_workers=8)
log("fire_smoke")
print("Terminé :", RAW)
