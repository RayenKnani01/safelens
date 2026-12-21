"""Outils partagés par les scripts d'évaluation."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
SERVICE = os.environ.get("SAFELENS_AI_URL", "http://127.0.0.1:8001")


def norm(text: str) -> str:
    """Minuscules, sans accents (latin), sans ponctuation, espaces simples. L'arabe garde ses lettres."""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[\u064b-\u0652\u0640]", "", t)  # harakat et tatwil
    t = re.sub(r"[أإآ]", "ا", t).replace("ة", "ه").replace("ى", "ي")
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def save(name: str, data: dict) -> Path:
    RESULTS.mkdir(exist_ok=True)
    p = RESULTS / f"{name}.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"→ {p}")
    return p
