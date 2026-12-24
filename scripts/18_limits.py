"""Limites d'emploi : résolution (dégradation simulée) et fausses alertes sur images sans éolienne."""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.angles import summary
from eolien.engine import Engine

ap = argparse.ArgumentParser()
ap.add_argument("--sat", default="data/real_labels_satellite.csv")
ap.add_argument("--sat-chips", required=True)
ap.add_argument("--air", nargs="+", default=["data/real_labels_dev.csv", "data/real_labels_test.csv"])
ap.add_argument("--air-chips", required=True)
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
e, res = Engine(threads=a.threads), dict(resolution=[])
d = pd.read_csv(a.sat)
d = d[d.status == "ok"]
I = [cv2.imread(f"{a.sat_chips}/{f}") for f in d.file]
for g in (0.31, 0.5, 0.8, 1.0, 1.5, 2.0, 3.0):
    n = round(640 * 0.25 / g)
    J = [im if g < 0.4 else cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA) for im in I]
    r = e.predict(J, 0.25 if g < 0.4 else 160 / n)
    k, s = r["conf"] >= 0.6, summary(r["yaw"], d.yaw.values)
    q = summary(r["yaw"][k], d.yaw.values[k])
    res["resolution"].append(dict(gsd=g, med=s["med"], acc10=s["acc10"], flip=s["flip"], part=float(k.mean()), med_ok=q["med"], acc10_ok=q["acc10"], flip_ok=q["flip"]))
print(pd.DataFrame(res["resolution"]).round(3).to_string(index=False))
b = pd.concat(map(pd.read_csv, a.air))
b = b[~b.status.isin(["ok", "ambiguous", "ambigu"])]
r = e.predict([cv2.imread(f"{a.air_chips}/{f}") for f in b.file], 0.25)
bad = r["presence"] >= 0.5
res["sans_eolienne_aerien"] = dict(n=len(b), fausses=int(bad.sum()), fausses_acceptees=int((bad & (r["conf"] >= 0.6)).sum()))
print(res["sans_eolienne_aerien"], r["presence"].round(2).tolist())
json.dump(res, open(a.out, "w"), indent=1)
