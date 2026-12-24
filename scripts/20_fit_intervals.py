"""Intervalles livrés : ajustés sur toutes les vignettes satellite annotées, angle de visée fourni.

La couverture est estimée honnêtement, en laissant de côté une prise de vue entière à chaque fois.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.angles import summary
from eolien.engine import MODELS, Engine
from eolien.fusion import Interval
from eolien.pipeline import Settings, expected_shift

ap = argparse.ArgumentParser()
ap.add_argument("--sets", nargs="+", required=True, help="étiquettes.csv=dossier_vignettes")
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--out", required=True)
a = ap.parse_args()
e, T = Engine(threads=a.threads), []
for q in a.sets:
    csv, chips = q.split("=")
    d = pd.read_csv(csv, dtype={"catalog": str})
    d = d[d.status == "ok"].reset_index(drop=True)
    I = [cv2.imread(f"{chips}/{f}") for f in d.file]
    m = I[0].shape[0] / 2 - 0.5
    S = [expected_shift(Settings(off_nadir=o, view_azimuth=v)) for o, v in zip(d.off_nadir, d.view_az)]
    r = e.predict(I, 0.25, [(m + x / 0.25, m - y / 0.25) for x, y in S])
    d["pred"], d["conf"], d["jeu"] = r["yaw"], r["conf"], Path(csv).stem
    d["err"] = np.abs((d.pred - d.yaw + 180) % 360 - 180)
    d["axe"] = np.minimum(d.err, 180 - d.err)
    T.append(d)
    k = d.conf >= 0.6
    for n, g in (("tout", d), ("accepte", d[k])):
        s = summary(g.pred.values, g.yaw.values)
        print(Path(csv).stem, n, len(g), {j: round(float(s[j]), 3) for j in ("med", "mae", "acc10", "flip")})
T = pd.concat(T, ignore_index=True)
ok = np.zeros(len(T), bool)
for c in T.catalog.unique():
    t = T.catalog == c
    ok[t] = T.axe[t] <= Interval.fit(T.conf[~t], T.axe[~t])(T.conf[t])
iv = Interval.fit(T.conf, T.axe)
f = MODELS / "calibration.json"
c = json.loads(f.read_text()) | dict(conf_edges=iv.edges.round(4).tolist(), half_width_90=iv.width.round(1).tolist(), n=len(T),
                                     source="toutes les vignettes satellite annotées ; erreur d'axe (modulo 180)",
                                     coverage_leave_one_acquisition_out=round(float(ok.mean()), 3))
f.write_text(json.dumps(c, indent=1, ensure_ascii=False))
json.dump(c, open(a.out, "w"), indent=1, ensure_ascii=False)
print(c)
