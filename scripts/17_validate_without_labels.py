"""Deux contrôles satellite qui n'utilisent aucune annotation.

1. Répétabilité : la même éolienne vue à 25 s d'intervalle sous deux angles différents.
   Pour deux lectures indépendantes de même qualité, l'erreur d'une lecture vaut l'écart / racine(2).
2. Vent : direction du parc contre ERA5 à l'heure exacte de la prise de vue.
"""
import argparse
import json

import cv2
import numpy as np
import pandas as pd
from pyproj import Transformer

from eolien.engine import Engine
from eolien.fusion import consensus, diff
from eolien.pipeline import Settings, expected_shift, grid_to_true, utm_epsg

ap = argparse.ArgumentParser()
ap.add_argument("--chips", required=True)
ap.add_argument("--wind", required=True)
ap.add_argument("--pair", nargs=2, default=["10300100E8336F00", "10300100E8599F00"])
ap.add_argument("--models", default="src/eolien/weights")
ap.add_argument("--out", required=True)
a = ap.parse_args()
W = pd.read_csv(a.wind, dtype={"catalog": str}).set_index("catalog")
d = pd.read_csv(f"{a.chips}/chips.csv", dtype={"catalog": str})
d = d[d.catalog.isin(W.index)].reset_index(drop=True)
S = [expected_shift(Settings(off_nadir=o, view_azimuth=v)) for o, v in zip(d.off_nadir, d.view_az)]
r = Engine(a.models).predict([cv2.imread(f"{a.chips}/{f}") for f in d.file], 0.25, [(319.5 + 4 * x, 319.5 - 4 * y) for x, y in S])
d["yaw"], d["conf"], d["presence"] = r["yaw"], r["conf"], r["presence"]
d["ok"] = (d.conf >= 0.6) & (d.presence >= 0.5)
x, y = (d[d.catalog == c].drop_duplicates("turbine").set_index("turbine") for c in a.pair)
j = x.index.intersection(y.index)
e = np.abs(diff(x.yaw[j], y.yaw[j]))
k = (x.ok[j] & y.ok[j]).values
res = dict(paires=len(j), ecart_median=round(float(np.median(e)), 2), inversions=int((e > 90).sum()), paires_acceptees=int(k.sum()),
           ecart_median_acceptees=round(float(np.median(e[k])), 2), p90_acceptees=round(float(np.quantile(e[k], 0.9)), 2),
           inversions_acceptees=int((e[k] > 90).sum()), erreur_par_lecture=round(float(np.median(e[k]) / 2 ** 0.5), 2), vent=[])
for c, g in d.groupby("catalog"):
    i = g.index[g.ok]
    if len(i) < 3:
        continue
    mu, s = consensus(r["probs"][i])
    w = W.loc[c]
    lon, lat = g.lon.mean(), g.lat.mean()  # vignettes en grille UTM, vent par rapport au nord vrai
    mu = (mu - grid_to_true(Transformer.from_crs(4326, utm_epsg(lon, lat), always_xy=True), lon, lat)) % 360
    res["vent"].append(dict(prise=c, date=str(w.t)[:16], n=len(g), acceptees=len(i), azimut_parc=round(mu, 1), part_alignee=round(s, 2),
                            era5=float(w.wind_from), vitesse=float(w.wind_speed), ecart=round(float(diff(mu, w.wind_from)), 1)))
json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False)
print({k: v for k, v in res.items() if k != "vent"})
print(pd.DataFrame(res["vent"]).to_string())
