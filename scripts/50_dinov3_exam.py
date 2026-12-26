"""Examen du réseau DINOv3 dans la chaîne complète (docs/protocole_dinov3.md), avec les outils de 42 et 45.

  tirer   compare 1.4.0 et candidate, tire les cas à juger et en fait des planches aveugles
  relire  second, puis troisième regard (--jugements : un fichier par regard)
  bilan   erreurs franches de chaque version, gain, finesse, lectures gagnées et perdues
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

spec = importlib.util.spec_from_file_location("gros_plan", Path(__file__).with_name("45_close_up_exam.py"))
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
E = G.E
DRAWN, FINE = 120, 8.0


def readings(a):
    D = G.readings(a)
    D["gap"] = np.abs(diff(D.avant_lu.astype(float), D.apres_lu.astype(float)))
    both, steady = D.avant_ok & D.apres_ok, (D.v >= E.WIND) & (D.vire < 25)
    D["finesse"] = both & D.gap.between(FINE, E.WRONG)
    D["suspect"] = (D.gap > E.WRONG) | D.finesse | D.apres_ok & steady & (D.apres_ecart > E.FAR)
    D["gagnee"], D["perdue"] = D.apres_ok & ~D.avant_ok, D.avant_ok & ~D.apres_ok
    return D


def tirer(a):
    D = readings(a)
    n = {k: int(D[k].sum()) for k in ("avant_ok", "apres_ok", "gagnee", "perdue", "finesse", "suspect")}
    drawn = D[D.apres_ok & ~D.suspect].sample(DRAWN, random_state=1).index
    D["tire"] = D.index.isin(drawn)
    C = D[D.suspect | D.tire | D.gagnee | D.perdue].sample(frac=1, random_state=2).reset_index(drop=True)
    C.insert(0, "no", range(len(C)))
    a.out.mkdir(parents=True, exist_ok=True)
    C.to_csv(a.out / "cas.csv", index=False)
    print(len(D), "photos", n, "; à juger", len(C))
    E.sheets(C, a, a.out / "planche", 3, 3, side=640, half=65, stretch=True)


def relire(a):
    a.sorties = ["avant", "apres"]
    E.relire(a)


def bilan(a):
    D = readings(a)
    C = pd.read_csv(a.out / "cas.csv").merge(E.settle(E.looks(a)), on="no", validate="one_to_one")
    off = {v: np.abs(diff(C[f"{v}_lu"].astype(float), C.azimut.astype(float))) for v in ("avant", "apres")}
    main = C.suspect | C.tire  # les gagnées et perdues hors tirage sont jugées à part : elles ne représentent pas l'ensemble
    res = dict(photos=len(D), lieux=int(D.lieu_id.nunique()), acceptees=dict(avant=int(D.avant_ok.sum()), apres=int(D.apres_ok.sum())),
               gain_points=round(100 * float(D.apres_ok.mean() - D.avant_ok.mean()), 2))
    res["erreurs"] = {v: E.verdict(C[main | (C.perdue if v == "avant" else False)], v, int(D[f"{v}_ok"].sum())) for v in ("avant", "apres")}
    for k, v in (("gagnee", "apres"), ("perdue", "avant")):
        q, e = C[C[k]], off[v][C[k]]
        res[k] = dict(n=len(q), justes=int(((q.etat == "ok") & (e <= E.WRONG)).sum()), fausses=int(((q.etat == "aucune") | (q.etat == "ok") & (e > E.WRONG)).sum()), illisibles=int((q.etat == "illisible").sum()))
    f = C.finesse & (C.etat == "ok")
    res["finesse"] = dict(cas=int(C.finesse.sum()), annotes=int(f.sum()), candidate_plus_proche=int((off["apres"] < off["avant"])[f].sum()))
    g = (C.gap > E.WRONG) & (C.etat == "ok")
    res["opposes"] = dict(cas=int((C.gap > E.WRONG).sum()), annotes=int(g.sum()), **{f"{v}_juste": int((off[v][g] <= E.WRONG).sum()) for v in off})
    m = C.tire & C.avant_ok & (C.etat == "ok")
    res["tirage_commun"] = dict(n=int(m.sum()), **{f"{v}_{k}": round(float(z), 3) for v in off for k, z in (("median", off[v][m].median()), ("sous_10", (off[v][m] <= 10).mean()))})
    t = C.tire & (C.etat == "ok")
    res["intervalle_90_contient"] = round(float((np.abs((off["apres"] + 90) % 180 - 90) <= C.apres_marge)[t].mean()), 3)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "bilan.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("etape", choices=["tirer", "relire", "bilan"])
    ap.add_argument("--work", type=Path, required=True, help="dossier de l'examen du gros plan (40_world_archive.py)")
    ap.add_argument("--part", default="train")
    ap.add_argument("--avant", type=Path, help="sorties de la 1.4.0")
    ap.add_argument("--apres", type=Path, help="sorties de la candidate")
    ap.add_argument("--jugements", nargs="+", type=Path, default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.lectures = None
    globals()[a.etape](a)
