"""
Construit le jeu « fuites et déversements » à partir des jeux de download_leaks.py.

    python ai/scripts/build_leaks.py --avoid photos-test photos-inspections

- Garde les classes utiles, les ramène à « spill », ignore les boîtes minuscules.
- Images qui se ressemblent (même scène, même photo dans deux jeux) : toujours dans la même part, jamais à la fois
  dans l'entraînement et dans le test. Les photos de --avoid (essais du projet) sont écartées partout.
- Vidéos de bureau (des centaines d'images presque identiques) : quelques-unes, entraînement seulement.
- Personnes, casques, gilets, feu et fumée visibles sur ces photos sont annotés par le modèle précédent : sinon le
  nouveau modèle apprendrait à les ignorer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from merge_datasets import CLASSES, to_box  # noqa: E402

SPILL = CLASSES.index("spill")
VIDEO = re.compile(r"^(\d+_-?\d+-?_?(jpg)?|\d+(_jpg)?|frame\d+(_jpg)?|\d+_mp4.*|WhatsApp-Video.*)$", re.I)

# classes gardées ; priorité (la plus petite gagne quand une photo est dans deux jeux) ; variantes par image d'origine ;
# répétitions dans l'entraînement (le terrain pétrolier est rare et c'est ce qui nous intéresse).
RULES: dict[str, dict] = {
    "oilfield": dict(keep=None, prio=0, variants=1, repeat=5),
    "pipes": dict(keep={"oil_puddle", "liquid_jet_leakage", "liquid_drip_leakage"}, prio=1, variants=1, repeat=1),
    "plant": dict(keep=None, prio=2, variants=3, repeat=1),
    "floor": dict(keep=None, prio=3, variants=2, repeat=1),
    "chemical": dict(keep=None, prio=4, variants=1, repeat=2, drop=re.compile(r"^IMG_")),
    "liquid": dict(keep=None, prio=5, variants=1, repeat=1),
    "substation": dict(keep={"sly_dmyw", "sly_bjbmyw", "sly_bjbyw"}, prio=6, variants=1, repeat=1),
    "indoor": dict(keep={"Spill Detection - v2 2024-01-24 3-05pm"}, prio=7, variants=1, repeat=1),
    "corridor": dict(keep=None, prio=8, variants=1, repeat=1),
}
NEGATIVES = {"pipes": re.compile(r"^(?!067_|K36|xyxr|images-16)"), "substation": re.compile(r"")}  # tuyaux et pompes intacts, ombres


def h(s: str) -> int:
    return int(hashlib.md5(s.encode()).hexdigest(), 16)


def read(root: Path, min_area: float) -> list[dict]:
    """Une entrée par image d'origine : ses variantes, ses boîtes de fuite, si c'est une image de vidéo."""
    out = []
    for ds, rule in RULES.items():
        d = root / ds
        if not d.exists():
            print(f"! {ds} absent, ignoré", file=sys.stderr)
            continue
        names = yaml.safe_load((d / "data.yaml").read_text(encoding="utf-8"))["names"]
        names = list(names.values()) if isinstance(names, dict) else names
        groups: dict[str, list] = defaultdict(list)
        for img in sorted(d.rglob("images/*")):
            origin = img.name.split(".rf.")[0]
            if rule.get("drop") and rule["drop"].search(origin):
                continue
            lbl = img.parent.parent / "labels" / f"{img.stem}.txt"
            rows = [r.split() for r in (lbl.read_text().splitlines() if lbl.exists() else []) if r.strip()]
            boxes, others = [], set()
            for r in rows:
                name, box = names[int(r[0])], to_box(r[1:])
                if box is None:
                    continue
                if rule["keep"] is None or name in rule["keep"]:
                    if box[2] * box[3] >= min_area:
                        boxes.append(box)
                else:
                    others.add(name)
            groups[origin].append((img, boxes, others, bool(rows)))
        for origin, variants in groups.items():
            good = [v for v in variants if v[1]]
            if good:
                pick = sorted(good, key=lambda v: h(v[0].name))[: rule["variants"]]
                video = bool(VIDEO.match(origin)) and (ds != "pipes" or "oil_puddle" in {names[int(r.split()[0])] for r in
                        (pick[0][0].parent.parent / "labels" / f"{pick[0][0].stem}.txt").read_text().splitlines() if r.strip()})
                out.append(dict(ds=ds, origin=origin, items=[(v[0], v[1]) for v in pick], video=video, neg=False))
            elif ds in NEGATIVES and NEGATIVES[ds].search(origin) and not (variants[0][2] & {"gas_leakage", "fire", "smoke", "spark"}):
                if variants[0][3] and ds == "pipes" and h(origin) % 100 >= 20:
                    continue  # fissures : une sur cinq suffit
                out.append(dict(ds=ds, origin=origin, items=[(variants[0][0], [])], video=False, neg=True))
    return out


def embed(paths: list[Path], model: str, device: str, cache: Path):
    import torch
    from ultralytics import YOLO

    names = [str(p) for p in paths]
    if cache.exists():
        old = torch.load(cache)
        if old["names"] == names:
            return old["X"]

    m, vecs = YOLO(model), []
    for i in range(0, len(paths), 32):
        for v in m.embed([str(p) for p in paths[i:i + 32]], imgsz=224, device=device, verbose=False):
            vecs.append(torch.nn.functional.normalize(v.flatten().float().cpu(), dim=0))
        print(f"\r  ressemblance {min(i + 32, len(paths))}/{len(paths)}", end="", flush=True)
    print()
    X = torch.stack(vecs)
    torch.save({"names": names, "X": X}, cache)
    return X


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", type=Path, default=Path("ai/datasets/raw/leak"))
    ap.add_argument("--out", type=Path, default=Path("ai/datasets/raw/leaks_clean"))
    ap.add_argument("--teacher", default="ai/service/models/safelens_yolo11n.pt")
    ap.add_argument("--embedder", default="yolo11n.pt")
    ap.add_argument("--avoid", type=Path, nargs="*", default=[], help="dossiers de photos d'essai à ne jamais utiliser")
    ap.add_argument("--same", type=float, default=0.97, help="au-delà, deux images sont de la même scène")
    ap.add_argument("--copy", type=float, default=0.98, help="au-delà, c'est la même photo")
    ap.add_argument("--min-area", type=float, default=0.0008)
    ap.add_argument("--video", type=int, default=240, help="images de vidéo gardées au total")
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()

    entries = read(args.raw, args.min_area)
    videos = sorted((e for e in entries if e["video"]), key=lambda e: h(e["origin"]))[: args.video]
    entries = [e for e in entries if not e["video"]] + videos
    avoid = [p for d in args.avoid for p in sorted(d.rglob("*")) if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    X = embed([e["items"][0][0] for e in entries] + avoid, args.embedder, args.device, args.raw.parent / "leaks_embed.pt")
    n = len(entries)
    E, A = X[:n], X[n:]

    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    S = E @ E.T
    dropped = Counter()
    dead = set()
    if len(A):
        for i in ((E @ A.T).max(1).values > args.same).nonzero().flatten().tolist():
            dead.add(i)
            dropped["photo d'essai"] += 1
    for i, j in (S > args.same).nonzero().tolist():
        if i < j:
            parent[find(i)] = find(j)
            if S[i, j] > args.copy and i not in dead and j not in dead:
                worse = max((i, j), key=lambda k: (RULES[entries[k]["ds"]]["prio"], k))
                dead.add(worse)
                dropped["doublon"] += 1
    # Une même photo retouchée (tournée, recolorée) ressemble moins : son nom d'origine la trahit.
    named = defaultdict(list)
    for i, e in enumerate(entries):
        named[e["origin"]].append(i)
    for same in named.values():
        for i, j in zip(same, same[1:]):
            if S[i, j] > 0.8:
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(n):
        if i not in dead:
            groups[find(i)].append(i)

    # Une scène entière va dans une seule part. Les grosses familles restent dans l'entraînement : elles fausseraient le test.
    split = {}
    for g in groups.values():
        k = h(min(entries[i]["ds"] + entries[i]["origin"] for i in g)) % 100
        big = len(g) > 40 or any(entries[i]["video"] for i in g)
        for i in g:
            split[i] = "train" if big else "test" if k < 15 else "val" if k < 25 else "train"

    from ultralytics import YOLO

    teacher = YOLO(args.teacher)
    if args.out.exists():
        shutil.rmtree(args.out)
    for s in ("train", "val", "test"):
        (args.out / "images" / s).mkdir(parents=True)
        (args.out / "labels" / s).mkdir(parents=True)
    count, boxes, manifest = Counter(), Counter(), []
    for i, s in sorted(split.items()):
        e = entries[i]
        items = e["items"] if s == "train" else e["items"][:1]
        for v, (img, spill) in enumerate(items):
            lines = [f"{SPILL} " + " ".join(f"{x:.6f}" for x in b) for b in spill]
            r = teacher.predict(str(img), conf=0.55, device=args.device, verbose=False)[0]
            for c, b in zip(r.boxes.cls.tolist(), r.boxes.xywhn.tolist()):
                if int(c) != SPILL:
                    lines.append(f"{int(c)} " + " ".join(f"{x:.6f}" for x in b))
                    boxes[f"{s}:{CLASSES[int(c)]}"] += 1
            boxes[f"{s}:spill"] += len(spill)
            for k in range(RULES[e["ds"]]["repeat"] if s == "train" and spill else 1):
                stem = f"{e['ds']}_{h(img.name) % 10**10:010d}_{v}{k}"
                shutil.copy2(img, args.out / "images" / s / f"{stem}{img.suffix.lower()}")
                (args.out / "labels" / s / f"{stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
                count[f"{s}:{e['ds']}{':sans fuite' if e['neg'] else ''}"] += 1
            manifest.append({"split": s, "dataset": e["ds"], "origin": e["origin"], "scene": find(i), "boxes": len(spill)})
    (args.out / "data.yaml").write_text(yaml.safe_dump({"path": ".", "train": "images/train", "val": "images/val", "test": "images/test",
                                                        "names": dict(enumerate(CLASSES))}, sort_keys=False), encoding="utf-8")
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Écartées :", dict(dropped), "| scènes :", len(groups))
    for s in ("train", "val", "test"):
        print(f"{s:>5} :", {k.split(":", 1)[1]: c for k, c in sorted(count.items()) if k.startswith(s)},
              "| boîtes", {k.split(":")[1]: c for k, c in sorted(boxes.items()) if k.startswith(s)})


if __name__ == "__main__":
    main()
