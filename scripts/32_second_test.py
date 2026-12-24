"""Second test à 1,5 m (docs/protocole_images_reelles.md) : erreurs grossières parmi les lectures acceptées, à grande échelle.

    lire      lit l'ombre et la machine avec chaque version, écrit la liste des images à annoter (mélangée, sans rien indiquer)
    conclure  confronte aux annotations faites à l'œil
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
    return np.abs((np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180)


def boot(num, den, scene, n=4000):
    """Intervalle à 95 % d'une proportion, en rééchantillonnant des scènes entières."""
    t = pd.DataFrame(dict(a=num, b=den, s=scene)).groupby("s").sum().values
    r = np.random.default_rng(0)
    m = [np.divide(*t[r.integers(len(t), size=len(t))].sum(0)) for _ in range(n)]
    return np.round(np.percentile(m, [2.5, 97.5]) * 100, 2).tolist()


ap = argparse.ArgumentParser()
ap.add_argument("etape", choices=["lire", "conclure"])
ap.add_argument("--ombres", help="lire : sortie de 28_label_ign.py lire (ombre par vignette)")
ap.add_argument("--chips")
ap.add_argument("--models", nargs="+", help="nom=dossier")
ap.add_argument("--annotations", help="conclure : CSV no, statut (ok, illisible, absent), yaw")
ap.add_argument("--out", required=True, help="préfixe")
a = ap.parse_args()
s = Settings()
if a.etape == "lire":
    d = pd.read_csv(a.ombres).drop(columns=["yaw", "conf", "pres", "hub_x", "hub_y"])
    d = d.sort_values(["parc", "annee", "tirage"]).groupby(["parc", "annee"]).head(3).reset_index(drop=True)
    names = []
    for m in a.models:
        n, path = m.split("=")
        names.append(n)
        e, R = Engine(path), []
        for i in range(0, len(d), 64):
            r = e.predict([cv2.imread(f"{a.chips}/{f}") for f in d.file[i:i + 64]], float(d.gsd[0]))
            sense = [float(resolve(r["probs"][k:k + 1], r["yaw"][k:k + 1], None)["share"][0]) for k in range(len(r["yaw"]))]
            R.append(np.c_[r["yaw"], r["conf"], r["presence"], sense])
        d[[f"yaw_{n}", f"conf_{n}", f"pres_{n}", f"sens_{n}"]] = np.concatenate(R)
        p, c = d[f"pres_{n}"], d[f"conf_{n}"]
        d[f"acc_{n}"] = ((p >= s.min_presence) | ((p >= s.low_presence) & (c >= s.clear_conf))) & (c >= s.min_conf) & (d[f"sens_{n}"] >= s.min_sense)
    shade = (d.om_conf >= s.shadow_conf) & (d.om_n >= 2)
    for n in names:
        d[f"ombre_{n}"] = shade & (dang(d[f"yaw_{n}"], d.om_yaw) < 30)
    todo = np.any([d[f"acc_{n}"] & ~d[f"ombre_{n}"] for n in names], axis=0)
    rng = np.random.default_rng(2026)
    ctrl = rng.choice(np.flatnonzero(~todo & np.any([d[f"acc_{n}"] for n in names], axis=0)), 60, replace=False)
    d["controle"] = False
    d.loc[ctrl, "controle"] = True
    look = rng.permutation(np.r_[np.flatnonzero(todo), ctrl])
    d["no"] = -1
    d.loc[look, "no"] = np.arange(len(look))
    d.to_csv(a.out + "_lectures.csv", index=False, float_format="%.4g")
    d[d.no >= 0].sort_values("no")[["no", "file", "gsd"]].to_csv(a.out + "_a_annoter.csv", index=False)
    print(len(d), "images,", d.groupby(["parc", "annee"]).ngroups, "scènes ;", len(look), "à annoter à l'œil")
else:
    d = pd.read_csv(a.out + "_lectures.csv").merge(pd.read_csv(a.annotations), on="no", how="left")
    d["scene"], res = d.parc.astype(str) + "_" + d.annee.astype(str), {}
    names = [c[4:] for c in d if c.startswith("acc_")]
    for n in names:
        seen = d.no.ge(0) & d.statut.eq("ok")
        bad = d[f"acc_{n}"] & seen & (dang(d[f"yaw_{n}"], d.yaw) > 30)
        good = d[f"acc_{n}"] & np.where(seen, dang(d[f"yaw_{n}"], d.yaw) <= 30, d[f"ombre_{n}"] & d.no.lt(0))
        d[f"faux_{n}"], d[f"juge_{n}"] = bad, bad | good
        c = d.controle & d[f"acc_{n}"] & seen
        res[n] = dict(acceptees=int(d[f"acc_{n}"].sum()), jugees=int((bad | good).sum()), grossieres=int(bad.sum()),
                      taux_pct=round(100 * bad.sum() / (bad | good).sum(), 2), ic95_pct=boot(bad, bad | good, d.scene),
                      inversions=int((bad & (dang(d[f"yaw_{n}"], d.yaw) > 150)).sum()),
                      illisibles=int((d[f"acc_{n}"] & d.statut.eq("illisible")).sum()), sans_machine=int((d[f"acc_{n}"] & d.statut.eq("absent")).sum()),
                      controle=f"{int((c & bad).sum())} erreur(s) sur {int(c.sum())} lectures confirmées par l'ombre")
    b, c = names
    k = res[b]["jugees"]
    top = d[d[f"juge_{c}"]].sort_values(f"conf_{c}", ascending=False).head(k)
    res["a_nombre_egal"] = {b: res[b]["grossieres"], c: int(top[f"faux_{c}"].sum()), "lectures": k}
    res["ecart_points"] = round(res[c]["taux_pct"] - res[b]["taux_pct"], 2)
    json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))
