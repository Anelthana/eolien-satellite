"""Évalue la méthode géométrique sur les mêmes images que les réseaux."""
import argparse
import json
import time

import cv2
import numpy as np

from eolien.angles import summary
from eolien.data import load_real
from eolien.geometric import estimate

ap = argparse.ArgumentParser()
ap.add_argument("--test", required=True)
ap.add_argument("--labels", required=True)
ap.add_argument("--chips", required=True)
ap.add_argument("--n-synth", type=int, default=400)
ap.add_argument("--gsd", type=float, default=0.8)
ap.add_argument("--px", type=int, default=128)
ap.add_argument("--out", required=True)
a = ap.parse_args()
cv2.setNumThreads(1)
Xt, yt = np.load(a.test + "_x.npy")[:a.n_synth], np.load(a.test + "_y.npy")[:a.n_synth]
X, d = load_real(a.labels, a.chips, a.gsd, a.px)
t = time.time()
ps = np.array([estimate(x, a.gsd)[0] for x in Xt])
lat = (time.time() - t) / len(Xt) * 1000
pr = np.array([estimate(x, a.gsd)[0] for x in X])
h = (d.split == "holdout").values
res = dict(latency_ms=lat, params_M=0, train_s=0, synth=summary(ps, yt),
           real_holdout={"droit": summary(pr[h], d.yaw[h])}, real_manawatu={"droit": summary(pr[~h], d.yaw[~h])})
json.dump(res, open(a.out + ".json", "w"), indent=1)
print(round(lat, 1), "ms/image")
for k in ("synth", "real_holdout", "real_manawatu"):
    r = res[k].get("droit", res[k])
    print(k, {u: round(v, 3) for u, v in r.items()})
