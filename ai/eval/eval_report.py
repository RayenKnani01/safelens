"""Exactitude du rapport IA (POST /report) sur un jeu de 40 notes de terrain annotées.

Champs évalués : type d'incident, gravité (matrice 5×5 comme le back-end), lieu cité.
Objectif du cahier des charges : ≥ 85 % de champs corrects.

    python ai/eval/eval_report.py            # service IA sur http://127.0.0.1:8001
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from common import SERVICE, norm, save

ORDER = ["low", "medium", "high", "critical"]


def severity(p: int, c: int) -> str:
    s = max(1, min(5, p)) * max(1, min(5, c))
    return "critical" if s >= 15 else "high" if s >= 10 else "medium" if s >= 5 else "low"


def place_ok(expected: str, got: str, note: str) -> bool:
    e, g = norm(expected), norm(got)
    if not e:
        return not g  # note sans lieu : le bon résultat est de ne rien inventer
    return bool(g) and (e in g or g in e or e in norm(note) and any(w in g for w in e.split() if len(w) > 2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=SERVICE)
    ap.add_argument("--cases", default=str(Path(__file__).with_name("report_cases.json")))
    ap.add_argument("--name", default="report_accuracy", help="nom du fichier de résultats")
    args = ap.parse_args()
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))

    rows, by_lang, confusion = [], defaultdict(Counter), Counter()
    with httpx.Client(timeout=180) as http:
        for c in cases:
            t = time.time()
            r = http.post(f"{args.url}/report", json={"transcript": c["note"], "language": c["language"]})
            r.raise_for_status()
            out = r.json()["proposal"]
            sev = severity(out["probability"], out["consequence"])
            ok = {
                "type": out["type"] == c["type"],
                "severity": sev == c["severity"],
                "severity_near": abs(ORDER.index(sev) - ORDER.index(c["severity"])) <= 1,
                "place": any(place_ok(x, out.get("place", ""), c["note"]) for x in [c["place"], *c.get("place_alt", [])]),
            }
            group = c["id"].rstrip("0123456789")
            for k, v in ok.items():
                by_lang[group][k] += v
            by_lang[group]["n"] += 1
            if not ok["type"]:
                confusion[f'{c["type"]} → {out["type"]}'] += 1
            rows.append({"id": c["id"], "expected": {k: c[k] for k in ("type", "severity", "place")},
                         "got": {"type": out["type"], "severity": sev, "place": out.get("place", ""), "p": out["probability"], "c": out["consequence"]},
                         "ok": ok, "seconds": round(time.time() - t, 2)})
            mark = "".join("✓" if ok[k] else "✗" for k in ("type", "severity", "place"))
            print(f'{c["id"]:6} {mark}  {out["type"]:10} {sev:8} {out.get("place", "")[:40]}')

    n = len(rows)
    acc = {k: sum(r["ok"][k] for r in rows) / n for k in ("type", "severity", "severity_near", "place")}
    fields = (acc["type"] + acc["severity"] + acc["place"]) / 3
    summary = {
        "cases": n,
        "accuracy": {k: round(v, 3) for k, v in acc.items()},
        "field_accuracy": round(fields, 3),
        "target": 0.85,
        "meets_target": fields >= 0.85,
        "by_group": {g: {k: round(v / c["n"], 3) for k, v in c.items() if k != "n"} | {"n": c["n"]} for g, c in by_lang.items()},
        "type_confusions": dict(confusion.most_common()),
        "mean_seconds": round(sum(r["seconds"] for r in rows) / n, 2),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    save(args.name, {"summary": summary, "rows": rows})


if __name__ == "__main__":
    main()
