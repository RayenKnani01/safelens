"""
Fusionne plusieurs jeux de données YOLO (export Roboflow "YOLOv8") en un seul jeu SafeLens à 8 classes.

    python ai/scripts/merge_datasets.py ai/datasets/raw/* --out ai/datasets/merged

Chaque dossier source doit contenir un data.yaml (avec `names`) et des splits
train/ valid|val/ test/, chacun avec images/ et labels/.

- Les classes sont reliées aux classes SafeLens par leur nom (voir SYNONYMS) ; les autres sont ignorées.
- Les polygones (segmentation) sont convertis en boîtes.
- Sans split test, 10 % du train est mis de côté (choix stable, par hachage du nom de fichier).
- Les images sans aucune boîte gardée sont conservées comme exemples négatifs, dans la limite de --max-negatives.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

CLASSES = ["person", "helmet", "no_helmet", "vest", "no_vest", "fire", "smoke", "spill"]

# Nom de classe source (minuscules, espaces/tirets normalisés) -> classe SafeLens.
SYNONYMS: dict[str, str] = {
    # personnes
    "person": "person", "people": "person", "worker": "person", "human": "person",
    # casques
    "helmet": "helmet", "hardhat": "helmet", "hard_hat": "helmet", "safety_helmet": "helmet", "head_helmet": "helmet",
    "no_helmet": "no_helmet", "no_hardhat": "no_helmet", "no_hard_hat": "no_helmet", "head": "no_helmet",
    "without_helmet": "no_helmet", "head_nohelmet": "no_helmet",
    # gilets
    "vest": "vest", "safety_vest": "vest", "reflective_vest": "vest", "hi_vis": "vest",
    "no_vest": "no_vest", "no_safety_vest": "no_vest", "without_vest": "no_vest",
    # feu / fumée
    "fire": "fire", "flame": "fire", "flames": "fire",
    "smoke": "smoke",
    # fuites / déversements
    "spill": "spill", "oil_spill": "spill", "oil_leak": "spill", "leak": "spill", "leakage": "spill",
    "liquid_spill": "spill", "puddle": "spill", "oil": "spill",
}

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLIT_ALIASES = {"train": "train", "valid": "val", "val": "val", "validation": "val", "test": "test"}


def norm(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


def load_names(ds: Path) -> list[str]:
    cfg = yaml.safe_load((ds / "data.yaml").read_text(encoding="utf-8"))
    names = cfg["names"]
    return [names[k] for k in sorted(names)] if isinstance(names, dict) else list(names)


def to_box(parts: list[str]) -> tuple[float, float, float, float] | None:
    """Ligne YOLO sans la classe -> (cx, cy, w, h). Accepte boîtes et polygones."""
    vals = [float(v) for v in parts]
    if len(vals) == 4:
        return tuple(vals)  # type: ignore[return-value]
    if len(vals) >= 6 and len(vals) % 2 == 0:
        xs, ys = vals[0::2], vals[1::2]
        x0, x1, y0, y1 = max(min(xs), 0), min(max(xs), 1), max(min(ys), 0), min(max(ys), 1)
        if x1 <= x0 or y1 <= y0:
            return None
        return ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)
    return None


def held_out(name: str, ratio: float) -> bool:
    return int(hashlib.md5(name.encode()).hexdigest(), 16) % 1000 < ratio * 1000


def find_splits(ds: Path) -> dict[str, Path]:
    found = {}
    for d in ds.iterdir():
        if d.is_dir() and d.name.lower() in SPLIT_ALIASES and (d / "images").is_dir():
            found[SPLIT_ALIASES[d.name.lower()]] = d
    return found


def merge(sources: list[Path], out: Path, test_ratio: float, max_negatives: float) -> dict:
    if out.exists():
        shutil.rmtree(out)
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True)
        (out / "labels" / split).mkdir(parents=True)

    boxes = defaultdict(Counter)       # split -> classe -> nb boîtes
    images = Counter()                 # split -> nb images
    negatives_pool: dict[str, list[tuple[Path, str]]] = defaultdict(list)
    report = []

    for ds in sources:
        names = load_names(ds)
        mapping = {i: CLASSES.index(SYNONYMS[norm(n)]) for i, n in enumerate(names) if norm(n) in SYNONYMS}
        dropped = [n for i, n in enumerate(names) if i not in mapping]
        splits = find_splits(ds)
        if not splits:
            print(f"! {ds.name} : aucun split trouvé, ignoré", file=sys.stderr)
            continue
        report.append({"dataset": ds.name, "kept": {names[i]: CLASSES[c] for i, c in mapping.items()}, "dropped": dropped})
        prefix = norm(ds.name)[:24]

        for src_split, sdir in splits.items():
            for img in sorted((sdir / "images").iterdir()):
                if img.suffix.lower() not in IMAGE_EXT:
                    continue
                split = src_split
                if src_split == "train" and "test" not in splits and held_out(img.name, test_ratio):
                    split = "test"
                lbl = sdir / "labels" / f"{img.stem}.txt"
                lines = []
                if lbl.exists():
                    for raw in lbl.read_text(encoding="utf-8").splitlines():
                        parts = raw.split()
                        if not parts or int(float(parts[0])) not in mapping:
                            continue
                        box = to_box(parts[1:])
                        if box:
                            c = mapping[int(float(parts[0]))]
                            lines.append(f"{c} " + " ".join(f"{v:.6f}" for v in box))
                            boxes[split][CLASSES[c]] += 1
                stem = f"{prefix}__{img.stem}"
                if not lines:
                    negatives_pool[split].append((img, stem))
                    continue
                shutil.copy2(img, out / "images" / split / f"{stem}{img.suffix.lower()}")
                (out / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
                images[split] += 1

    # Négatifs : au plus max_negatives × (images positives du split), choix stable.
    negatives = Counter()
    for split, pool in negatives_pool.items():
        keep = int(images[split] * max_negatives)
        for img, stem in sorted(pool, key=lambda t: hashlib.md5(t[1].encode()).hexdigest())[:keep]:
            shutil.copy2(img, out / "images" / split / f"{stem}{img.suffix.lower()}")
            (out / "labels" / split / f"{stem}.txt").write_text("", encoding="utf-8")
            negatives[split] += 1

    data = {"path": str(out.resolve()), "train": "images/train", "val": "images/val", "test": "images/test",
            "names": dict(enumerate(CLASSES))}
    (out / "data.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return {"sources": report, "images": dict(images), "negatives": dict(negatives),
            "boxes": {s: dict(c) for s, c in boxes.items()}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", type=Path, help="dossiers des jeux téléchargés")
    ap.add_argument("--out", type=Path, default=Path("ai/datasets/merged"))
    ap.add_argument("--test-ratio", type=float, default=0.10)
    ap.add_argument("--max-negatives", type=float, default=0.10, help="part d'images sans boîte (par rapport aux positives)")
    args = ap.parse_args()

    sources = [p for p in args.sources if (p / "data.yaml").exists()]
    if not sources:
        sys.exit("Aucun dossier avec data.yaml trouvé.")
    stats = merge(sources, args.out, args.test_ratio, args.max_negatives)

    for s in stats["sources"]:
        print(f"\n{s['dataset']}")
        for src, dst in s["kept"].items():
            print(f"  {src:>20} -> {dst}")
        if s["dropped"]:
            print(f"  ignorées : {', '.join(s['dropped'])}")
    print("\nImages (positives + négatives) :")
    for split in ("train", "val", "test"):
        print(f"  {split:>5}: {stats['images'].get(split, 0)} + {stats['negatives'].get(split, 0)}")
    print("\nBoîtes par classe :")
    print(f"  {'classe':>10} " + " ".join(f"{s:>7}" for s in ("train", "val", "test")))
    for c in CLASSES:
        row = [stats["boxes"].get(s, {}).get(c, 0) for s in ("train", "val", "test")]
        flag = "   ⚠ aucune donnée" if sum(row) == 0 else ("   ⚠ peu de données" if row[0] < 200 else "")
        print(f"  {c:>10} " + " ".join(f"{n:>7}" for n in row) + flag)
    print(f"\n→ {args.out / 'data.yaml'}")


if __name__ == "__main__":
    main()
