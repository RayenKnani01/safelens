"""Détection des dangers sur une photo (YOLO11 entraîné sur les 8 classes DerrickSafe)."""
from __future__ import annotations

import logging
import os
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

log = logging.getLogger("safelens.ai.detect")

WEIGHTS = Path(os.getenv("DETECTOR_WEIGHTS", Path(__file__).parent / "models" / "safelens_yolo11n.pt"))
CONF = float(os.getenv("DETECTOR_CONF", "0.35"))
# Une fuite prend toutes les formes, donc le modèle en est moins sûr. Seuil choisi sur la validation : ai/eval/class_threshold.py
CLASS_CONF = {"spill": float(os.getenv("DETECTOR_CONF_SPILL", "0.15"))}
DEVICE = os.getenv("DETECTOR_DEVICE", "auto")  # auto = GPU NVIDIA s'il y en a un

# Ce que chaque classe signifie pour un rapport HSE.
HAZARD_LABELS = {
    "no_helmet": "Personne sans casque",
    "no_vest": "Personne sans gilet haute visibilité",
    "fire": "Flammes visibles",
    "smoke": "Fumée visible",
    "spill": "Déversement / fuite de liquide",
}


class ModelNotReady(RuntimeError):
    """Pas encore de poids entraînés : le reste de l'application fonctionne sans détection."""


class Detector(Protocol):
    def detect(self, path: str) -> dict[str, Any]: ...


def sure_enough(label: str, confidence: float) -> bool:
    return confidence >= CLASS_CONF.get(label, CONF)


def one_box_per_leak(dets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Une flaque n'a pas de bord net : le modèle en encadre souvent un morceau en plus du tout. On garde la grande boîte."""
    def area(b: list[float]) -> float:
        return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])

    leaks: list[dict[str, Any]] = []
    for d in sorted((d for d in dets if d["label"] == "spill"), key=lambda d: -area(d["box"])):
        b = d["box"]
        whole = next((k for k in leaks if area([max(b[0], k["box"][0]), max(b[1], k["box"][1]), min(b[2], k["box"][2]), min(b[3], k["box"][3])])
                      >= 0.8 * area(b)), None)
        if whole is None:
            leaks.append(dict(d))
        else:
            whole["confidence"] = max(whole["confidence"], d["confidence"])
    return [d for d in dets if d["label"] != "spill"] + leaks


class YoloDetector:
    def __init__(self) -> None:
        if not WEIGHTS.exists():
            raise ModelNotReady(f"Modèle de détection absent ({WEIGHTS.name}). Entraînez-le avec ai/scripts/train_yolo.py.")
        from ultralytics import YOLO  # import tardif : lourd, et inutile pour les tests

        t = time.time()
        import gpu

        self.device = gpu.detector_device()
        self.model = YOLO(str(WEIGHTS))
        self.lock = threading.Lock()
        log.info("Détecteur %s chargé en %.1f s (%s)", WEIGHTS.name, time.time() - t, "GPU" if self.device != "cpu" else "CPU")

    def detect(self, path: str) -> dict[str, Any]:
        with self.lock:
            r = self.model.predict(path, conf=min(CONF, *CLASS_CONF.values()), device=self.device, verbose=False)[0]
        h, w = r.orig_shape
        dets = []
        for b in r.boxes:
            if not sure_enough(r.names[int(b.cls)], float(b.conf)):
                continue
            x1, y1, x2, y2 = (float(v) for v in b.xyxy[0])
            dets.append({
                "label": r.names[int(b.cls)],
                "confidence": round(float(b.conf), 3),
                "box": [round(x1 / w, 4), round(y1 / h, 4), round(x2 / w, 4), round(y2 / h, 4)],
            })
        return {"width": w, "height": h, "detections": one_box_per_leak(dets)}


@lru_cache(maxsize=1)
def get_detector() -> Detector:
    return YoloDetector()


def summarize(detections: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for d in detections:
        counts[d["label"]] = counts.get(d["label"], 0) + 1
    hazards = [f"{HAZARD_LABELS[k]} (×{n})" if n > 1 else HAZARD_LABELS[k] for k, n in counts.items() if k in HAZARD_LABELS]
    return {"counts": counts, "hazards": hazards}
