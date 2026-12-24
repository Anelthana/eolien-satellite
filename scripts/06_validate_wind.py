"""Validation indépendante : azimut estimé contre vent ERA5, campagnes de courte durée.

L'heure de vol n'est pas publiée. On prend donc toutes les heures de jour
(10 h - 16 h, heure locale d'été) des dates de la campagne, et on compare l'azimut
médian du parc à la direction moyenne d'ERA5 ainsi qu'à sa plage de variation.
"""
import argparse
import glob
import json

import cv2
import numpy as np
import pandas as pd
import torch

from eolien.angles import circ_mean, err
from eolien.data import center_crop
from eolien.era5 import open_store, wind_100m
from eolien.infer import YawEstimator

ap = argparse.ArgumentParser()
ap.add_argument("--chips", required=True)
ap.add_argument("--weights", required=True)
ap.add_argument("--max-days", type=int, default=6)
ap.add_argument("--min-conf", type=float, default=0.6)
ap.add_argument("--out", required=True)
a = ap.parse_args()
torch.set_num_threads(4)
d = pd.concat(map(pd.read_csv, glob.glob(a.chips + "/*.csv"))).drop_duplicates("file")
s, e = pd.to_datetime(d.start), pd.to_datetime(d.end)
d = d[(e - s).dt.days <= a.max_days].copy()
est = YawEstimator(a.weights)
P = est.predict(np.stack([cv2.imread(f"{a.chips}/{f}") for f in d.file]), 0.25)
d["yaw"], d["conf"] = P["yaw"], P["conf"]
g, rows = open_store(), []
for c, q in d.groupby("collection"):
    k = q[q.conf >= a.min_conf]
    if len(k) < 5:
        continue
    m = circ_mean(k.yaw)
    lat, lon = k.lat.mean(), k.lon.mean()
    # minuit local = start (UTC) ; 10 h-16 h locales = +10 h a +16 h
    days = pd.date_range(q.start.iloc[0], q.end.iloc[0], freq="D").tz_localize(None)
    W = [(str(t0.date() + pd.Timedelta(days=1)), *wind_100m(g, lat, lon, (t0 + pd.Timedelta(hours=h)).to_datetime64()))
         for t0 in days for h in (10, 13, 16)]
    w = pd.DataFrame(W, columns=["jour", "v", "dir"])
    j = w.groupby("jour").apply(lambda z: pd.Series(dict(v=z.v.mean(), dir=circ_mean(z.dir, z.v))), include_groups=False)
    j["ecart"] = err(j.dir, m)
    rows.append(dict(collection=c, n=len(q), n_conf=len(k), azimut_moyen=m,
                     dispersion=float(np.median(err(k.yaw, m))), jours=j.round(1).reset_index().to_dict("records")))
    print(c, f"n={len(k)}/{len(q)} azimut moyen {m:.0f} dispersion mediane {rows[-1]['dispersion']:.1f}")
    print(j.round(1).to_string())
json.dump(rows, open(a.out, "w"), indent=1)
