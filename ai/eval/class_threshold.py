"""Seuil d'une classe : choisi sur la validation, puis vérifié sur le test.

Les photos d'essai du projet ne servent pas à le choisir : elles sont trop peu nombreuses et doivent rester un contrôle.
- vue : au moins une boîte de la classe dépasse le seuil sur une photo où le danger est annoté ;
- bien placée : en plus, une de ces boîtes tombe sur le danger annoté (la moitié au moins de la plus petite des deux boîtes) ;
- fausse : une photo sans ce danger en reçoit une.

    python ai/eval/class_threshold.py --label spill --model A.pt B.pt --data ai/datasets/merged3 --max-false 0.02
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import save

STEPS = [round(0.10 + 0.05 * i, 2) for i in range(13)]
Box = tuple[float, float, float, float]


def on_target(a: Box, b: Box) -> bool:
    """Les deux boîtes (x1, y1, x2, y2) se recouvrent-elles sur au moins la moitié de la plus petite ?"""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w > 0 and h > 0 and w * h >= 0.5 * small


def read_boxes(label: Path, cls: int) -> list[Box]:
    out = []
    for row in label.read_text().splitlines() if label.exists() else []:
        v = row.split()
        if v and int(v[0]) == cls:
            cx, cy, w, h = map(float, v[1:5])
            out.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return out


def scores(model, root: Path, split: str, cls: int, device: str | None) -> tuple[list[tuple[float, float]], list[float]]:
    """Meilleure confiance par photo : (toutes boîtes, boîtes bien placées) avec le danger ; toutes boîtes sans lui."""
    hit, clean = [], []
    files = sorted((root / "images" / split).iterdir())
    for i in range(0, len(files), 16):
        part = files[i:i + 16]
        for f, r in zip(part, model.predict([str(p) for p in part], conf=0.05, device=device, verbose=False)):
            truth = read_boxes(root / "labels" / split / f"{f.stem}.txt", cls)
            found = [(float(c), tuple(map(float, b))) for c, k, b in zip(r.boxes.conf, r.boxes.cls, r.boxes.xyxyn) if int(k) == cls]
            top = max((c for c, _ in found), default=0.0)
            if truth:
                hit.append((top, max((c for c, b in found if any(on_target(b, t) for t in truth)), default=0.0)))
            else:
                clean.append(top)
    return hit, clean


def table(hit: list[tuple[float, float]], clean: list[float]) -> dict[str, dict[str, float]]:
    return {str(t): {"seen": round(sum(a >= t for a, _ in hit) / len(hit), 3),
                     "located": round(sum(b >= t for _, b in hit) / len(hit), 3),
                     "false": round(sum(v >= t for v in clean) / len(clean), 3)} for t in STEPS}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", nargs="+", default=["spill"])
    ap.add_argument("--model", nargs="+", required=True)
    ap.add_argument("--data", type=Path, default=Path("ai/datasets/merged3"))
    ap.add_argument("--max-false", type=float, default=0.02, help="part des photos sans danger que l'on accepte de signaler à tort")
    ap.add_argument("--device", default=None)
    args = ap.parse_args()
    from ultralytics import YOLO

    out = {}
    for path in args.model:
        m = YOLO(path)
        for label in args.label:
            cls = next(i for i, n in m.names.items() if n == label)
            val = table(*scores(m, args.data, "val", cls, args.device))
            hit, clean = scores(m, args.data, "test", cls, args.device)
            test = table(hit, clean)
            chosen = next((t for t in STEPS if val[str(t)]["false"] <= args.max_false), STEPS[-1])
            out[f"{label} {path}"] = {"val": val, "test": test, "chosen": chosen, "test_images": {"with": len(hit), "without": len(clean)}}
            print(f"{label} {path} (test : {len(hit)} photos avec, {len(clean)} sans)")
            for t in STEPS:
                v, e = val[str(t)], test[str(t)]
                print(f"  {t:.2f}  val vues {v['seen']:.1%} bien placées {v['located']:.1%} fausses {v['false']:.1%}"
                      f"   test vues {e['seen']:.1%} bien placées {e['located']:.1%} fausses {e['false']:.1%}{'   <- retenu' if t == chosen else ''}")
    save("class_threshold", out)


if __name__ == "__main__":
    main()
