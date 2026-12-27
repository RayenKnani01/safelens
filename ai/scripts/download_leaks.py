"""
Télécharge les jeux « fuites et déversements » (Roboflow Universe, CC BY 4.0, compte gratuit).

    python ai/scripts/download_leaks.py --key-file roboflow.key

La clé (Settings → API Keys → Private API Key) reste dans un fichier local, jamais dans le dépôt.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

# Regardés un par un avant d'être retenus ; les jeux écartés et la raison sont dans ai/datasets/sources.yaml.
DATASETS = {
    "pipes": "kai-bsnlf/water-leakage-bnrzx/5",
    "oilfield": "oil-detection/oil-leak-detection/2",
    "plant": "chiranjeevi-p2jmx/oil-leak-detection-axcq4/1",
    "floor": "achraf-baya-chatti-tf4mp/oil-detector/1",
    "substation": "wwj-bjihs/oil-leakage-u9moz/1",
    "indoor": "kuanhan-fu-mri8i/leakage-fw7iy/1",
    "liquid": "vision-fz36p/liquid-spill-danhp/1",
    "chemical": "nhyan/chemical-spill-b5dmp/2",
    "corridor": "workspace-zr0q9/spills-2/1",
}


def short(stem: str) -> str:
    """Windows limite la longueur des chemins : nom raccourci, l'image d'origine (avant « .rf. ») reste reconnaissable."""
    g, _, h = stem.partition(".rf.")
    g = g if len(g) <= 44 else f"{g[:36]}-{hashlib.md5(g.encode()).hexdigest()[:7]}"
    return f"{g}.rf.{(h or 'x')[:12]}"


def unpack(data: bytes, out: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            if n.endswith("/"):
                continue
            p = PurePosixPath(n)
            name = short(p.stem) + p.suffix if p.parent.name in ("images", "labels") else p.name
            f = out / p.parent / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(z.read(n))


def fetch(name: str, ref: str, key: str, out: Path) -> str:
    dest = out / name
    if dest.exists():
        return f"{name} : déjà là"
    end = time.time() + 900
    while time.time() < end:  # l'export est préparé à la demande
        try:
            q = urllib.parse.urlencode({"api_key": key})
            r = json.loads(urllib.request.urlopen(f"https://api.roboflow.com/{ref}/yolov11?{q}", timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504):
                return f"{name} : refusé ({e.code})"
            r = {}
        except OSError:
            r = {}
        link = r.get("export", {}).get("link")
        if link:
            unpack(urllib.request.urlopen(link, timeout=600).read(), dest)
            return f"{name} : {sum(1 for _ in dest.rglob('images/*'))} images"
        time.sleep(8)
    return f"{name} : pas prêt, relancez plus tard"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key-file", type=Path, default=Path("roboflow.key"))
    ap.add_argument("--out", type=Path, default=Path("ai/datasets/raw/leak"))
    args = ap.parse_args()
    key = args.key_file.read_text().strip()
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(lambda kv: fetch(*kv, key, args.out), DATASETS.items()):
            print(line, flush=True)


if __name__ == "__main__":
    main()
