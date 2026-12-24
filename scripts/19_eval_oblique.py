"""Second test aveugle : visée très oblique (27 à 39°), avec et sans l'angle de visée de la scène."""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.angles import summary
from eolien.engine import MODELS, Engine
from eolien.fusion import Interval
from eolien.pipeline import Settings, expected_shift

ap = argparse.ArgumentParser()
ap.add_argument("--labels", default="data/real_labels_oblique.csv")
ap.add_argument("--chips", required=True)
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--models", help="dossier des réseaux (défaut : ceux du paquet)")
ap.add_argument("--out", required=True)
a = ap.parse_args()
e, G = Engine(a.models or MODELS, threads=a.threads), 0.25
d = pd.read_csv(a.labels, dtype={"catalog": str})
d = d[d.status == "ok"].reset_index(drop=True)
I = [cv2.imread(f"{a.chips}/{f}") for f in d.file]
iv, res = Interval(e.meta["conf_edges"], e.meta["half_width_90"]), {}
mid = I[0].shape[0] / 2 - 0.5
S = [expected_shift(Settings(off_nadir=o, view_azimuth=v)) for o, v in zip(d.off_nadir, d.view_az)]
for name, C in (("sans_angle_de_visee", None), ("avec_angle_de_visee", [(mid + x / G, mid - y / G) for x, y in S])):
    r = e.predict(I, G, C)
    s, y = summary(r["yaw"], d.yaw.values), d.yaw.values
    p, c = r["presence"], r["conf"]
    k = ((p >= 0.5) | ((p >= 0.2) & (c >= 0.9))) & (c >= 0.6)
    q, h = summary(r["yaw"][k], y[k]), np.hypot(*(r["hub"] - d[["hx", "hy"]].values).T) * G
    ax = np.abs((r["yaw"] - y + 90) % 180 - 90)
    f = lambda z: {j: round(float(z[j]), 3) for j in ("med", "mae", "acc10", "flip")}
    res[name] = dict(n=len(y), tout=f(s), accepte=f(q) | {"part": round(float(k.mean()), 3)}, moyeu_sous_5m=round(float((h < 5).mean()), 3),
                     couverture_axe_90=round(float((ax <= iv(c)).mean()), 3),
                     par_prise={x: f(summary(r["yaw"][g.index], y[g.index])) | {"n": len(g)} for x, g in d.groupby("catalog")})
    print(name, json.dumps(res[name], ensure_ascii=False))
    w = np.where(np.abs((r["yaw"] - y + 180) % 360 - 180) > 12)[0]
    print("   écarts > 12° (k, estimé, annoté, confiance, présence, erreur moyeu m) :",
          [(int(d.k[i]), int(r["yaw"][i]), int(y[i]), round(float(c[i]), 2), round(float(p[i]), 2), round(float(h[i]))) for i in w])
json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False)
