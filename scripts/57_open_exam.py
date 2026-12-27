"""Bilan de la 1.5.0 sur les 2 344 photos du monde (docs/protocole_libre.md), depuis les lectures et les annotations publiées, sans image.

  python scripts/57_open_exam.py --lectures results/libre_lectures.csv --out bilan.json

``avant`` : 1.4.0 ; ``apres`` : 1.5.0. ``tire`` : cas tirés au sort parmi les lectures sûres de la première candidate, que la 1.5.0 lit de même.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

spec = importlib.util.spec_from_file_location("monde", Path(__file__).with_name("42_world_exam.py"))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)


def bilan(D):
    res, seen = dict(photos=len(D), lieux=int(D.lieu_id.nunique())), D.etat.notna()
    res["gain_points"] = round(100 * float(D.apres_ok.mean() - D.avant_ok.mean()), 2)
    # annotées et comptées : suspectes, tirées au sort, et celles que l'autre version refuse, jamais tirées
    apart = dict(avant=D.perdue, apres=D.hors_tirage & D.apres_ok)
    res["erreurs"] = {v: E.verdict(D[seen & (D.suspect | D.tire | apart[v])], v, int(D[f"{v}_ok"].sum())) for v in apart}
    for k, v in (("gagnee", "apres"), ("perdue", "avant")):
        q = D[D[k]]
        off = np.abs(diff(q[f"{v}_lu"], q.azimut))
        bad = (q.etat == "aucune") | (q.etat == "ok") & (off > E.WRONG)
        res[k] = dict(n=len(q), justes=int(((q.etat == "ok") & ~bad).sum()), fausses=int(bad.sum()), illisibles=int((q.etat == "illisible").sum()))
    for v in ("avant", "apres"):
        t = D[D.tire & D[f"{v}_ok"] & (D.etat == "ok")]
        res[f"intervalle_90_contient_{v}"] = round(float((np.abs((np.abs(diff(t[f"{v}_lu"], t.azimut)) + 90) % 180 - 90) <= t[f"{v}_marge"]).mean()), 3)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("--lectures", type=Path, default=Path("results/libre_lectures.csv"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.write_text(json.dumps(bilan(pd.read_csv(a.lectures)), indent=1, ensure_ascii=False) + "\n")
    print(a.out.read_text())
