"""Évaluation du détecteur YOLO11n sur le jeu de test (jamais vu à l'entraînement).

mAP50, mAP50-95, précision et rappel par classe, vitesse d'inférence, sur GPU si disponible.
Compare aussi le modèle TFLite embarqué sur mobile, s'il est fourni.

    python ai/eval/eval_detection.py --model ai/service/models/safelens_yolo11n.pt
    python ai/eval/eval_detection.py --model ... --tflite ../safelens-mobile/assets/models/safelens_yolo11n_640.tflite
"""
from __future__ import annotations

import argparse

from common import save


def evaluate(model_path: str, data: str, device: str | None) -> dict:
    from ultralytics import YOLO

    m = YOLO(model_path)
    r = m.val(data=data, split="test", imgsz=640, batch=16, device=device, plots=True, verbose=False)
    names = r.names
    per_class = {}
    for i, c in enumerate(r.box.ap_class_index):
        p, rc, ap50, ap = r.box.class_result(i)
        per_class[names[int(c)]] = {"precision": round(p, 3), "recall": round(rc, 3), "map50": round(ap50, 3), "map50_95": round(ap, 3)}
    return {
        "model": model_path,
        "map50": round(r.box.map50, 3),
        "map50_95": round(r.box.map, 3),
        "precision": round(r.box.mp, 3),
        "recall": round(r.box.mr, 3),
        "per_class": per_class,
        "speed_ms": {k: round(v, 2) for k, v in r.speed.items()},
        "plots": str(r.save_dir),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ai/service/models/safelens_yolo11n.pt")
    ap.add_argument("--data", default="ai/datasets/merged2/data.yaml", help="le jeu sur lequel le modèle a été entraîné")
    ap.add_argument("--tflite")
    ap.add_argument("--device", default=None, help="0 pour la RTX, cpu sinon")
    args = ap.parse_args()

    out = {"pytorch": evaluate(args.model, args.data, args.device)}
    if args.tflite:
        out["tflite"] = evaluate(args.tflite, args.data, "cpu")
    for k, v in out.items():
        print(f"{k}: mAP50 {v['map50']}  mAP50-95 {v['map50_95']}  P {v['precision']}  R {v['recall']}  {v['speed_ms']}")
    save("detection", out)


if __name__ == "__main__":
    main()
