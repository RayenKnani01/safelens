"""Seuil de la classe spill : choisi sur la validation, puis vérifié sur le test.

Les photos d'essai du projet ne servent pas à le choisir : elles sont trop peu nombreuses et doivent rester un contrôle.
Une fuite est « vue » si au moins une boîte spill dépasse le seuil ; une photo sans fuite annotée qui en reçoit une est une fausse alerte.

    python ai/eval/leak_threshold.py --model A.pt B.pt --data ai/datasets/merged3 --max-false 0.02
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import save

STEPS = [round(0.10 + 0.05 * i, 2) for i in range(13)]


def scores(model, root: Path, split: str, spill: int, device: str | None) -> tuple[list[float], list[float]]:
    leak, clean = [], []
    files = sorted((root / "images" / split).iterdir())
    for i in range(0, len(files), 16):
        part = files[i:i + 16]
        for f, r in zip(part, model.predict([str(p) for p in part], conf=0.05, device=device, verbose=False)):
            label = root / "labels" / split / f"{f.stem}.txt"
            rows = label.read_text().split("\n") if label.exists() else []
            top = max((float(c) for c, k in zip(r.boxes.conf, r.boxes.cls) if int(k) == spill), default=0.0)
            (leak if any(x.split()[0] == str(spill) for x in rows if x.strip()) else clean).append(top)
    return leak, clean


def table(leak: list[float], clean: list[float]) -> dict[str, dict[str, float]]:
    return {str(t): {"seen": round(sum(v >= t for v in leak) / len(leak), 3), "false": round(sum(v >= t for v in clean) / len(clean), 3)} for t in STEPS}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", nargs="+", required=True)
    ap.add_argument("--data", type=Path, default=Path("ai/datasets/merged3"))
    ap.add_argument("--max-false", type=float, default=0.02, help="part des photos sans fuite que l'on accepte de signaler à tort")
    ap.add_argument("--device", default=None)
    args = ap.parse_args()
    from ultralytics import YOLO

    out = {}
    for path in args.model:
        m = YOLO(path)
        spill = next(i for i, n in m.names.items() if n == "spill")
        val = table(*scores(m, args.data, "val", spill, args.device))
        leak, clean = scores(m, args.data, "test", spill, args.device)
        test = table(leak, clean)
        chosen = next((t for t in STEPS if val[str(t)]["false"] <= args.max_false), STEPS[-1])
        out[path] = {"val": val, "test": test, "chosen": chosen, "test_images": {"leak": len(leak), "clean": len(clean)}}
        print(path, f"(test : {len(leak)} photos avec fuite, {len(clean)} sans)")
        for t in STEPS:
            v, e = val[str(t)], test[str(t)]
            print(f"  {t:.2f}  val vues {v['seen']:.1%} fausses {v['false']:.1%}   test vues {e['seen']:.1%} fausses {e['false']:.1%}{'   <- retenu' if t == chosen else ''}")
    save("leak_threshold", out)


if __name__ == "__main__":
    main()
