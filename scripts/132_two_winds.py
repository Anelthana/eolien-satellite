"""La colonne « winds » de « eolien offsets » sépare-t-elle un défaut de la machine d'un vent dévié sur place ? (docs/protocole_solutions.md, essai 57)

    python scripts/132_two_winds.py juger    # sans image -> results/deux_vents_bilan.json

Un défaut est ajouté à de vraies lectures : par tous les vents (la machine), ou par un seul (une colline, une voisine).
Lectures : scripts/63_cbers.py (Amérique du Sud) et scripts/67_yearly_photos.py (Pays-Bas et Flandre).
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import offsets as o

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results" / "deux_vents_bilan.json"
FILES = dict(amerique_du_sud=("cbers_lectures.csv", "cbers_autres_lectures.csv"), pays_bas_et_flandre=("annuel_lectures.csv",))
LEAST, SIZES, JUDGED, ALERT, HOLDS = 10, (10, 15), 15, "écart persistant", "tient par deux vents"


def table(files):
    d = pd.concat([pd.read_csv(ROOT / "results" / f) for f in files], ignore_index=True)
    d = d[(d.statut == "ok") & (d.accord >= o.MIN_SUPPORT) & d.ecart_outil.notna()]
    return d.assign(face=(d.lu - d.ecart_outil) % 360)


def command(gaps, faces, at):
    """Le verdict de la commande sur un parc : {machine: ligne}. Un écart de plus de 45° ne compte pas."""
    keep = {m: np.abs(v) <= o.MAX_DEVIATION for m, v in gaps.items()}
    seen = {m: list(v[keep[m]]) for m, v in gaps.items()}
    rows, _ = o.judge(seen, {m: len(v) for m, v in gaps.items()}, o.turns(seen, at), {m: list(faces[m][keep[m]]) for m in gaps})
    return {r["id"]: r for r in rows}


def trial(d):
    plain, seen = Counter(), {(size, kind): Counter() for size in SIZES for kind in ("tous_les_vents", "un_seul_vent")}
    for _, g in d.groupby("parc"):
        by = dict(list(g.groupby("m")))
        gaps, faces, at = {m: q.ecart_outil.to_numpy() for m, q in by.items()}, {m: q.face.to_numpy() for m, q in by.items()}, {m: (q.lon.iloc[0], q.lat.iloc[0]) for m, q in by.items()}
        before = command(gaps, faces, at)
        plain.update(r["winds"] for r in before.values() if r["verdict"] == ALERT)
        for m, r in before.items():
            groups = o.opposed(faces[m]) if r["dates"] >= LEAST and r["verdict"] != ALERT else None
            if groups is None:
                continue
            near, far = (np.abs(o.diff(faces[m], o.middle(faces[m][g]))) for g in groups)
            one = near < far
            plain["machines_essayees"] += 1
            for size in SIZES:
                for sign in (-1, 1):
                    for kind, days in (("tous_les_vents", np.ones(len(one), bool)), ("un_seul_vent", one), ("un_seul_vent", ~one)):
                        after = command(gaps | {m: gaps[m] + sign * size * days}, faces, at)[m]
                        seen[size, kind].update(["essais", *([after["winds"], "signales"] if after["verdict"] == ALERT else [])])
    return plain, seen


def judge():
    out, all_plain, every = {}, Counter(), {}
    for name, files in FILES.items():
        plain, seen = trial(table(files))
        all_plain.update(plain)
        for k, v in seen.items():
            every.setdefault(k, Counter()).update(v)
        out[name] = shown(plain, seen)
    out["ensemble"] = shown(all_plain, every)
    share = {kind: every[JUDGED, kind][HOLDS] / max(every[JUDGED, kind]["signales"], 1) for kind in ("tous_les_vents", "un_seul_vent")}
    out |= {"136": all_plain["machines_essayees"] >= 100, "137": share["tous_les_vents"] >= 0.8, "138": share["un_seul_vent"] <= 0.1}
    out["chili"] = chile()
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def chile():
    """Le parc de l'essai 56, toutes dates réunies, par la commande elle-même : les machines qu'elle signale."""
    d = table(("cbers_lectures.csv", "chili_2020_lectures.csv")).query("parc == 'atacama'")
    by = dict(list(d.groupby("m")))
    rows = command({m: q.ecart_outil.to_numpy() for m, q in by.items()}, {m: q.face.to_numpy() for m, q in by.items()}, {m: (q.lon.iloc[0], q.lat.iloc[0]) for m, q in by.items()})
    return [dict(machine=int(m), dates=r["dates"], ecart=round(r["offset_deg"], 1), vents=r["winds"], par_vent=r["offset_by_wind"]) for m, r in rows.items() if r["verdict"] == ALERT]


def shown(plain, seen):
    return dict(sans_defaut_ajoute=dict(sorted(plain.items())), defaut_ajoute={f"{s} deg, {k}": dict(sorted(v.items())) | dict(part_qui_tient=round(v[HOLDS] / max(v["signales"], 1), 3)) for (s, k), v in seen.items()})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("juger",))
    p.parse_args()
    print(json.dumps(judge(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
