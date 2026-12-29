"""
Fusionne plusieurs jeux de données YOLO (export Roboflow "YOLOv8") en un seul jeu DerrickSafe à 8 classes.

    python ai/scripts/merge_datasets.py ai/datasets/raw/* --out ai/datasets/merged

Formats de dossier acceptés (détectés automatiquement) :
  a) export YOLO Roboflow : data.yaml + train/ valid/ test/, chacun avec images/ et labels/
  b) YOLO « à plat »      : data.yaml + images/<split>/ et labels/<split>/
  c) export COCO Roboflow : train/ valid/ test/, chacun avec images + _annotations.coco.json

Option --cap nom=N : garde au plus N images de train pour ce jeu (choix stable), pour équilibrer.

- Les classes sont reliées aux classes DerrickSafe par leur nom (voir SYNONYMS) ; les autres sont ignorées.
- Les polygones (segmentation) sont convertis en boîtes.
- Sans split test, 10 % du train est mis de côté (choix stable, par hachage du nom de fichier).
- Les images sans aucune boîte gardée sont conservées comme exemples négatifs, dans la limite de --max-negatives.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

CLASSES = ["person", "helmet", "no_helmet", "vest", "no_vest", "fire", "smoke", "spill"]

# Nom de classe source (minuscules, espaces/tirets normalisés) -> classe DerrickSafe.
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


Sample = tuple[str, Path, list[tuple[str, tuple[float, float, float, float]]]]  # split, image, [(classe source, boîte)]


def _yolo_lines(lbl: Path, names: list[str]):
    out = []
    if lbl.exists():
        for raw in lbl.read_text(encoding="utf-8").splitlines():
            parts = raw.split()
            if not parts:
                continue
            idx = int(float(parts[0]))
            box = to_box(parts[1:])
            if box and 0 <= idx < len(names):
                out.append((names[idx], box))
    return out


def read_yolo(ds: Path):
    """Formats a) et b)."""
    names = load_names(ds)
    pairs = []
    for d in ds.iterdir():  # a) train/images
        if d.is_dir() and d.name.lower() in SPLIT_ALIASES and (d / "images").is_dir():
            pairs.append((SPLIT_ALIASES[d.name.lower()], d / "images", d / "labels"))
    if not pairs and (ds / "images").is_dir():  # b) images/train
        for d in (ds / "images").iterdir():
            if d.is_dir() and d.name.lower() in SPLIT_ALIASES:
                pairs.append((SPLIT_ALIASES[d.name.lower()], d, ds / "labels" / d.name))
    for split, idir, ldir in pairs:
        for img in sorted(idir.iterdir()):
            if img.suffix.lower() in IMAGE_EXT:
                yield split, img, _yolo_lines(ldir / f"{img.stem}.txt", names)


def read_coco(ds: Path):
    """Format c) : boîtes COCO [x, y, w, h] en pixels -> YOLO normalisé."""
    for d in sorted(ds.iterdir()):
        ann = d / "_annotations.coco.json"
        if not (d.is_dir() and d.name.lower() in SPLIT_ALIASES and ann.exists()):
            continue
        coco = json.loads(ann.read_text(encoding="utf-8"))
        cats = {c["id"]: c["name"] for c in coco["categories"]}
        by_img = defaultdict(list)
        for a in coco["annotations"]:
            by_img[a["image_id"]].append(a)
        for im in coco["images"]:
            path = d / im["file_name"]
            if not path.exists() or path.suffix.lower() not in IMAGE_EXT:
                continue
            W, H = im["width"], im["height"]
            boxes = []
            for a in by_img[im["id"]]:
                x, y, w, h = a["bbox"]
                x0, y0, x1, y1 = max(x, 0) / W, max(y, 0) / H, min(x + w, W) / W, min(y + h, H) / H
                if x1 > x0 and y1 > y0:
                    boxes.append((cats[a["category_id"]], ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)))
            yield SPLIT_ALIASES[d.name.lower()], path, boxes


def dataset_reader(ds: Path):
    if (ds / "data.yaml").exists():
        return read_yolo(ds)
    if any((d / "_annotations.coco.json").exists() for d in ds.iterdir() if d.is_dir()):
        return read_coco(ds)
    return None


def merge(sources: list[Path], out: Path, test_ratio: float, max_negatives: float, caps: dict[str, int] | None = None) -> dict:
    caps = caps or {}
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
        reader = dataset_reader(ds)
        if reader is None:
            print(f"! {ds.name} : format non reconnu, ignoré", file=sys.stderr)
            continue
        samples = list(reader)
        if not samples:
            print(f"! {ds.name} : aucune image trouvée, ignoré", file=sys.stderr)
            continue
        has_test = any(s == "test" for s, _, _ in samples)
        prefix = norm(ds.name)[:24]
        cap = caps.get(ds.name)
        if cap is not None:  # garde un sous-ensemble stable du train
            train = sorted((x for x in samples if x[0] == "train"), key=lambda x: hashlib.md5(x[1].name.encode()).hexdigest())
            keep = {id(x) for x in train[:cap]}
            samples = [x for x in samples if x[0] != "train" or id(x) in keep]

        seen, kept, dropped = set(), {}, set()
        for split, img, src_boxes in samples:
            if split == "train" and not has_test and held_out(img.name, test_ratio):
                split = "test"
            lines = []
            for name, box in src_boxes:
                seen.add(name)
                target = SYNONYMS.get(norm(name))
                if target is None:
                    dropped.add(name)
                    continue
                kept[name] = target
                c = CLASSES.index(target)
                lines.append(f"{c} " + " ".join(f"{v:.6f}" for v in box))
                boxes[split][target] += 1
            stem = f"{prefix}__{img.stem}"
            if not lines:
                negatives_pool[split].append((img, stem))
                continue
            shutil.copy2(img, out / "images" / split / f"{stem}{img.suffix.lower()}")
            (out / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            images[split] += 1
        report.append({"dataset": ds.name, "kept": kept, "dropped": sorted(dropped)})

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
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows (cp1252)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sources", nargs="+", type=Path, help="dossiers des jeux téléchargés")
    ap.add_argument("--out", type=Path, default=Path("ai/datasets/merged"))
    ap.add_argument("--test-ratio", type=float, default=0.10)
    ap.add_argument("--max-negatives", type=float, default=0.10, help="part d'images sans boîte (par rapport aux positives)")
    ap.add_argument("--cap", action="append", default=[], metavar="NOM=N", help="max d'images de train pour ce jeu")
    args = ap.parse_args()

    sources = [p for p in args.sources if p.is_dir() and not p.name.startswith((".", "_"))]
    if not sources:
        sys.exit("Aucun dossier de jeu de données trouvé.")
    caps = {k: int(v) for k, v in (c.split("=", 1) for c in args.cap)}
    stats = merge(sources, args.out, args.test_ratio, args.max_negatives, caps)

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
