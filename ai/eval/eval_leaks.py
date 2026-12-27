"""Fuites : le modèle les voit-il sur les photos d'essai du projet, et combien de fausses alertes donne-t-il ?

    python ai/eval/eval_leaks.py --model ai/service/models/safelens_yolo11n.pt --photos ../photos-test ../photos-inspections
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import save


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", nargs="+", default=["ai/service/models/safelens_yolo11n.pt"])
    ap.add_argument("--photos", type=Path, nargs="+", required=True)
    ap.add_argument("--conf", type=float, nargs="+", default=[0.35])
    ap.add_argument("--device", default=None)
    ap.add_argument("--draw", type=Path, help="dossier où dessiner les résultats")
    args = ap.parse_args()
    from ultralytics import YOLO

    truth = json.loads((Path(__file__).parent / "leak_photos.json").read_text(encoding="utf-8"))
    where = {p.name: p for d in args.photos for p in d.rglob("*") if p.is_file()}
    out = {}
    for path in args.model:
        m = YOLO(path)
        best: dict[str, dict[str, float]] = {}
        for kind in ("leak", "unclear", "no_leak"):
            best[kind] = {}
            for name in truth[kind]:
                if name not in where:
                    print("absente :", name)
                    continue
                r = m.predict(str(where[name]), conf=0.05, device=args.device, verbose=False)[0]
                best[kind][name] = max((round(float(c), 3) for c, k in zip(r.boxes.conf, r.boxes.cls) if r.names[int(k)] == "spill"), default=0.0)
                if args.draw:
                    args.draw.mkdir(parents=True, exist_ok=True)
                    r2 = m.predict(str(where[name]), conf=args.conf[0], device=args.device, verbose=False)[0]
                    r2.save(str(args.draw / f"{kind}__{Path(name).stem}.jpg"))
        out[path] = {"confidence": best, "at": {}}
        for c in args.conf:
            seen = sum(v >= c for v in best["leak"].values())
            false = [k for k, v in best["no_leak"].items() if v >= c]
            out[path]["at"][str(c)] = {"seen": seen, "leaks": len(best["leak"]), "false_alarms": len(false), "clean": len(best["no_leak"])}
            print(f"{path} seuil {c} : {seen}/{len(best['leak'])} fuites vues, {len(false)}/{len(best['no_leak'])} fausses alertes {false}")
        print("  confiance :", best["leak"], best["unclear"])
    save("leaks", out)


if __name__ == "__main__":
    main()
