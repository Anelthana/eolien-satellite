"""Compare des versions du moteur sur le jeu IGN annoté à l'aveugle (docs/protocole_images_reelles.md).

Lecture directe seule, comme en production sans date de prise de vue : pas d'ombre, pas de contexte de parc.
Mêmes règles que la production : machine « détectée » si sa présence passe le seuil (ou, plus bas, si l'angle est très net),
lecture « acceptée » si en plus l'angle et le sens sont nets.
"""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.engine import Engine
from eolien.fusion import resolve
from eolien.pipeline import Settings


def dang(a, b):
    return np.abs((np.asarray(a) - np.asarray(b) + 180) % 360 - 180)


def boot(v, groups, n=2000, seed=0):
    """Intervalle à 95 % en rééchantillonnant des scènes entières (les machines d'une scène se ressemblent)."""
    g = [np.asarray(v)[np.asarray(groups) == k] for k in np.unique(groups)]
    r = np.random.default_rng(seed)
    m = [np.concatenate([g[i] for i in r.integers(len(g), size=len(g))]).mean() for _ in range(n)]
    return [round(float(q), 3) for q in np.percentile(m, [2.5, 97.5])]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotations", default="data/ign_test_annotations.csv")
    ap.add_argument("--images", required=True, help="CSV k, file, dos, gsd")
    ap.add_argument("--vides", nargs="*", default=[], help="dossiers de lieux sans éolienne (31_empty_spots.py)")
    ap.add_argument("--models", nargs="+", required=True, help="nom=dossier")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = pd.read_csv(a.annotations).merge(pd.read_csv(a.images)[["k", "file", "dos", "gsd"]], on="k")
    d["scene"] = d.source + d.parc.astype(str) + "_" + d.annee.astype(str)
    s, res = Settings(), {}
    for m in a.models:
        name, path = m.split("=")
        e = Engine(path)
        for g, q in d.groupby("gsd"):
            r = e.predict([cv2.imread(f"{x.dos}/{x.file}") for x in q.itertuples()], g)
            share = [float(resolve(r["probs"][i:i + 1], r["yaw"][i:i + 1], None)["share"][0]) for i in range(len(q))]
            d.loc[q.index, [f"yaw_{name}", f"conf_{name}", f"pres_{name}", f"sens_{name}"]] = np.c_[r["yaw"], r["conf"], r["presence"], share]
        for src, q in d.groupby("source"):
            p, c, ok = q[f"pres_{name}"], q[f"conf_{name}"], q.status == "ok"
            seen, conf = (p >= s.min_presence) | ((p >= s.low_presence) & (c >= s.clear_conf)), (c >= s.min_conf) & (q[f"sens_{name}"] >= s.min_sense)
            v, e_ = q.status.isin(["ok", "sens_incertain", "visible"]), dang(q[f"yaw_{name}"], q.yaw)
            t = q[ok]
            good, acc = (seen & (e_ < 30))[ok], (seen & conf)[ok]
            res.setdefault(src, {})[name] = dict(
                n_ok=int(ok.sum()), n_visibles=int(v.sum()), n_absents=int((q.status == "absent").sum()),
                detectees=round(float(seen[v].mean()), 3), fausses_detections=round(float(seen[q.status == "absent"].mean()), 3),
                detectees_et_lues=round(float(good.mean()), 3), ic95=boot(good, t.scene),
                acceptees=round(float(acc.mean()), 3), grossieres_acceptees=int((acc & (e_[ok] > 30)).sum()),
                taux_grossier_accepte=round(float((e_[ok][acc] > 30).mean()), 3) if acc.any() else None,
                inversions=int((seen[ok] & (e_[ok] > 150)).sum()), ecart_median=round(float(e_[ok][seen[ok]].median()), 1))
        for v in a.vides:
            q = pd.read_csv(f"{v}/chips.csv")
            z = [e.predict([cv2.imread(f"{v}/{f}") for f in q.file[i:i + 64]], float(q.gsd[0])) for i in range(0, len(q), 64)]
            p, c, P, y = (np.concatenate([b[k] for b in z]) for k in ("presence", "conf", "probs", "yaw"))
            share = np.array([resolve(P[i:i + 1], y[i:i + 1], None)["share"][0] for i in range(len(q))])
            seen = (p >= s.min_presence) | ((p >= s.low_presence) & (c >= s.clear_conf))
            res[q.source[0]][name] |= dict(lieux_vides=len(q), vus_a_tort=round(float(seen.mean()), 3), ic95_vides=boot(seen, q.turbine),
                                           acceptes_a_tort=round(float((seen & (c >= s.min_conf) & (share >= s.min_sense)).mean()), 3))
    d.drop(columns="dos").to_csv(a.out + ".csv", index=False, float_format="%.4g")
    json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))
