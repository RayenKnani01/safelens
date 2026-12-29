"""
Entraînement YOLO11 (transfer learning depuis COCO) sur le jeu fusionné DerrickSafe.
À lancer avec un GPU (PC avec carte NVIDIA, ou Colab / Kaggle) :

    python ai/scripts/train_yolo.py --data ai/datasets/merged/data.yaml --epochs 50
"""
import argparse
import json
from pathlib import Path

from ultralytics import YOLO


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="ai/datasets/merged/data.yaml")
    ap.add_argument("--model", default="yolo11n.pt", help="yolo11n (mobile) ou yolo11s (serveur, plus précis)")
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--project", default="ai/runs")
    ap.add_argument("--name", default="safelens")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--resume", action="store_true", help="reprend un entraînement interrompu (--model = weights/last.pt)")
    args = ap.parse_args()

    model = YOLO(args.model)
    if args.resume:
        model.train(resume=True)
    else:
        model.train(data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                    project=args.project, name=args.name, patience=15, plots=True, workers=args.workers)

    # Évaluation sur le jeu de test (jamais vu pendant l'entraînement) — critère de recette : mAP@0.5 ≥ 0,80.
    metrics = model.val(data=args.data, split="test", plots=True)
    per_class = {model.names[i]: round(float(m), 3) for i, m in zip(metrics.box.ap_class_index, metrics.box.ap50)}
    summary = {
        "model": args.model,
        "epochs": args.epochs,
        "mAP50": round(float(metrics.box.map50), 3),
        "mAP50_95": round(float(metrics.box.map), 3),
        "precision": round(float(metrics.box.mp), 3),
        "recall": round(float(metrics.box.mr), 3),
        "mAP50_per_class": per_class,
        "target_mAP50": 0.80,
    }
    out = Path(model.trainer.save_dir)
    (out / "test_metrics.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    if not args.no_export:
        model.export(format="tflite", imgsz=args.imgsz)  # pour l'application mobile (Sprint 8)


if __name__ == "__main__":  # requis sous Windows (chargement des données en sous-processus)
    main()
