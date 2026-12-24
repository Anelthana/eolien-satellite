"""Que vaut l'ombre comme second avis ? Erreurs grossières acceptées, avant et après, aux règles de la production.

Images satellite annotées, en 440 m de côté (l'ombre entière y tient). Pour provoquer assez d'erreurs, les
mêmes images sont aussi dégradées à des résolutions plus grossières (flou d'optique puis sous-échantillonnage).
"""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.engine import Engine
from eolien.fusion import diff, resolve
from eolien.pipeline import Settings, contradicts_site, expected_shift, group_sites, shadow_plausible
from eolien.sun import shadow_shift

ap = argparse.ArgumentParser()
ap.add_argument("--chips", required=True)
ap.add_argument("--labels", nargs="+", default=["data/real_labels_satellite.csv", "data/real_labels_oblique.csv"])
ap.add_argument("--split", nargs="+", default=["test", "oblique"])
ap.add_argument("--gsd", type=float, nargs="+", default=[0.25, 1.0, 1.5])
ap.add_argument("--models", default="src/eolien/weights")
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--out")
a = ap.parse_args()
d = pd.concat([pd.read_csv(f, dtype={"catalog": str}) for f in a.labels])
d = d[(d.status == "ok") & d.split.isin(a.split)].reset_index(drop=True)
I, e, s, G = [cv2.imread(f"{a.chips}/{f}") for f in d.file], Engine(a.models, a.threads), Settings(), 0.25
view = np.array([expected_shift(Settings(off_nadir=o, view_azimuth=v)) for o, v in zip(d.off_nadir, d.view_az)])
shade = np.array([shadow_shift(z, h, s.hub_height) for z, h in zip(d.sun_az, d.sun_el)])
res, T = {}, []
for g in a.gsd:
    J = I if g <= G else [cv2.resize(cv2.GaussianBlur(x, (0, 0), 0.42 * g / G), None, fx=G / g, fy=G / g, interpolation=cv2.INTER_AREA) for x in I]
    m = J[0].shape[0] / 2 - 0.5
    at = lambda o: np.stack([m + o[:, 0] / g, m - o[:, 1] / g], 1)  # noqa: B023,E731
    r, o = e.predict(J, g, at(view)), e.predict(J, g, at(shade), kind="shadow_")
    q = pd.DataFrame(dict(k=d.k, split=d.split, catalog=d.catalog, vrai=d.yaw, lu=r["yaw"], conf=r["conf"], pres=r["presence"], ombre=o["yaw"], conf_o=o["conf"],
                          pres_o=o["presence"]))
    q["loin_o"] = [not shadow_plausible(((h[0] - m) * g, (m - h[1]) * g), w) for h, w in zip(o["hub"], shade)]
    q["ok"], q["sens"], q["odd"] = False, 1.0, False
    see = np.where(q.pres >= s.low_presence)[0]
    for c in d.catalog.unique():
        for lab, i in pd.Series(see[d.catalog[see] == c]).groupby(group_sites(d.lon[see][d.catalog[see] == c], d.lat[see][d.catalog[see] == c], s.site_radius_km)) if (d.catalog[see] == c).any() else []:
            i = i.values
            z = resolve(r["probs"][i], r["yaw"][i])
            q.loc[i, "lu"], q.loc[i, "sens"] = z["yaw"], z["p_sense"]
            q.loc[i, "odd"] = [contradicts_site(None if not u >= 0.6 else float(diff(y, v)), u, w, s)
                               for y, v, u, w in zip(z["yaw"], z["consensus"], z["support"], q.conf[i])]
    q["ok"] = (q.pres >= s.low_presence) & (q.conf >= s.min_conf) & (q.sens >= s.min_sense) & ((q.pres >= s.min_presence) | (q.conf >= s.clear_conf))
    q["ombre_lue"] = (q.pres_o >= s.shadow_presence) & (q.conf_o >= s.shadow_conf) & ~q.loin_o
    q["err"], q["err_o"], q["gap"] = np.abs(diff(q.lu, q.vrai)), np.abs(diff(q.ombre, q.vrai)), np.abs(diff(q.lu, q.ombre))
    contre = q.ombre_lue & (q.gap > s.shadow_gap)
    avant = q.ok & ~q.odd
    apres = q.ok & ~contre & ~(q.odd & ~q.ombre_lue)
    f = lambda k: dict(acceptees=int(k.sum()), grossieres=int((q.err[k] > 30).sum()), med=round(float(q.err[k].median()), 1),  # noqa: B023,E731
                       sous_10=round(float((q.err[k] <= 10).mean()), 3))
    L = q[q.ombre_lue]
    res[f"{g} m"] = dict(n=len(q), avant=f(avant), apres=f(apres), bonnes_perdues=int((avant & ~apres & (q.err <= 20)).sum()),
                         ombre=dict(lue=round(float(q.ombre_lue.mean()), 3), med=round(float(L.err_o.median()), 1), sous_20=round(float((L.err_o <= 20).mean()), 3),
                                    grossieres=int((L.err_o > 30).sum())))
    print(g, json.dumps(res[f"{g} m"], ensure_ascii=False))
    T.append(q.assign(gsd=g).round(3))
if a.out:
    json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    pd.concat(T).to_csv(a.out + ".csv", index=False)
