"""Taux d'erreur de mots (WER) de la transcription sur Google FLEURS (licence CC-BY 4.0).

Télécharge N extraits du jeu de test (fr_fr, ar_eg) depuis Hugging Face, les envoie au service
(POST /transcribe, donc la vraie chaîne Whisper sur GPU) et compare au texte de référence.
Le derja tunisien n'est pas dans FLEURS : enregistrer quelques notes et utiliser --dir.

    pip install huggingface_hub jiwer httpx
    python ai/eval/eval_wer.py --n 100
    python ai/eval/eval_wer.py --dir mes_notes_derja --lang ar   # fichiers x.wav + x.txt
"""
from __future__ import annotations

import argparse
import csv
import io
import tarfile
import time
from pathlib import Path

import httpx
import jiwer
from huggingface_hub import hf_hub_download

from common import SERVICE, norm, save

FLEURS = {"fr": "fr_fr", "ar": "ar_eg", "en": "en_us"}
CACHE = Path(__file__).resolve().parent / ".cache"


def fleurs_samples(lang: str, n: int) -> list[tuple[str, bytes, str]]:
    code = FLEURS[lang]
    tsv = hf_hub_download("google/fleurs", f"data/{code}/test.tsv", repo_type="dataset", cache_dir=CACHE)
    refs: dict[str, str] = {}
    with open(tsv, encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            refs.setdefault(row[1], row[2])  # fichier → transcription brute
    tar = hf_hub_download("google/fleurs", f"data/{code}/audio/test.tar.gz", repo_type="dataset", cache_dir=CACHE)
    out = []
    with tarfile.open(tar) as t:
        for m in t:
            name = Path(m.name).name
            if m.isfile() and name in refs:
                out.append((name, t.extractfile(m).read(), refs[name]))
                if len(out) >= n:
                    break
    return out


def dir_samples(folder: str, n: int) -> list[tuple[str, bytes, str]]:
    out = []
    for audio in sorted(Path(folder).iterdir()):
        ref = audio.with_suffix(".txt")
        if audio.suffix.lower() in {".wav", ".m4a", ".mp3", ".ogg"} and ref.exists():
            out.append((audio.name, audio.read_bytes(), ref.read_text(encoding="utf-8")))
    return out[:n]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=SERVICE)
    ap.add_argument("--langs", default="fr,ar")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--dir", help="dossier de notes personnelles (audio + .txt)")
    ap.add_argument("--lang", default="ar", help="langue des notes de --dir")
    args = ap.parse_args()

    jobs = {f"{args.lang}_perso": (args.lang, dir_samples(args.dir, args.n))} if args.dir else \
        {lang: (lang, fleurs_samples(lang, args.n)) for lang in args.langs.split(",")}

    report = {}
    with httpx.Client(timeout=300) as http:
        for key, (lang, samples) in jobs.items():
            refs, hyps, audio_s, calc_s, rows = [], [], 0.0, 0.0, []
            for name, data, ref in samples:
                t = time.time()
                r = http.post(f"{args.url}/transcribe", files={"file": (name, io.BytesIO(data))}, data={"language": lang})
                r.raise_for_status()
                out = r.json()
                calc_s += time.time() - t
                audio_s += out.get("duration") or 0
                refs.append(norm(ref))
                hyps.append(norm(out.get("text", "")))
                rows.append({"file": name, "ref": refs[-1], "hyp": hyps[-1], "wer": round(jiwer.wer(refs[-1], hyps[-1] or "-"), 3)})
            wer = jiwer.wer(refs, [h or "-" for h in hyps])
            cer = jiwer.cer(refs, [h or "-" for h in hyps])
            report[key] = {"samples": len(rows), "wer": round(wer, 3), "cer": round(cer, 3), "audio_seconds": round(audio_s, 1),
                           "real_time_factor": round(calc_s / audio_s, 3) if audio_s else None, "worst": sorted(rows, key=lambda r: -r["wer"])[:5]}
            print(f"{key}: WER {wer:.1%}  CER {cer:.1%}  ({len(rows)} extraits, RTF {report[key]['real_time_factor']})")
    save("wer" if not args.dir else "wer_perso", report)


if __name__ == "__main__":
    main()
