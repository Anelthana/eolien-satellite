"""Quelle résolution suffit ? Dégrade les images réelles annotées puis réévalue.

Dégradation : moyenne surfacique au pas visé puis retour à la grille du réseau.
C'est une borne optimiste : ni FTM réelle du capteur, ni atmosphère, ni flou de
bougé des pales entre bandes.
"""
import argparse
import json

import cv2
import numpy as np
import torch

from eolien.angles import summary
from eolien.data import load_real
from eolien.infer import YawEstimator

SENSORS = [(0.8, "WorldView / Pléiades (Neo)"), (1.5, "SPOT 6/7"), (3.0, "PlanetScope"),
           (5.0, "5 m"), (10.0, "Sentinel-2")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    X, d = load_real(a.labels, a.chips, 0.8, 192)  # marge pour les symétries et le bord
    est = YawEstimator(a.weights)
    res = []
    for g, name in SENSORS:
        n = max(4, round(192 * 0.8 / g))
        D = np.stack([cv2.resize(cv2.resize(x, (n, n), interpolation=cv2.INTER_AREA), (192, 192),
                                 interpolation=cv2.INTER_CUBIC) for x in X]) if g > 0.8 else X
        P = est.predict(D, 0.8)
        r = dict(gsd=g, capteur=name)
        for s in d.split.unique():
            h = (d.split == s).values
            r[s] = summary(P["yaw"][h], d.yaw.values[h])
        h, c = np.ones(len(d), bool), P["conf"]
        k = h & (c >= 0.6)
        r["tout"] = summary(P["yaw"], d.yaw.values)
        r["conf06"] = dict(couverture=float(k.sum() / h.sum()), **(summary(P["yaw"][k], d.yaw.values[k]) if k.sum() else {}))
        res.append(r)
        q, w = r["tout"], r["conf06"]
        print(f"{g:>4} m {name:28s} med {q['med']:5.1f} MAE {q['mae']:5.1f} <=10°: {q['acc10']:.2f} flip {q['flip']:.2f} | "
              f"conf>=0.6: {w['couverture']:.0%} med {w.get('med', float('nan')):.1f} MAE {w.get('mae', float('nan')):.1f}")
    json.dump(res, open(a.out + ".json", "w"), indent=1)
