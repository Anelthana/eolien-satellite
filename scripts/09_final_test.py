"""Évaluation finale sur le jeu réel vierge (jamais consulté pendant le développement)."""
import argparse
import json

import numpy as np
import torch

from eolien.angles import err, summary
from eolien.data import load_real
from eolien.geometric import estimate
from eolien.infer import YawEstimator


def boot(p, y, n=2000):
    """Intervalle à 95 % par rééchantillonnage sur la médiane, acc10 et le taux d'inversion."""
    rng, e = np.random.default_rng(0), err(p, y)
    B = e[rng.integers(0, len(e), (n, len(e)))]
    q = lambda v: [round(float(x), 3) for x in np.percentile(v, [2.5, 97.5])]
    return dict(med=q(np.median(B, 1)), acc10=q((B <= 10).mean(1)), flip=q((B > 90).mean(1)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--weights", nargs="+", required=True, help="nom=chemin")
    ap.add_argument("--min-conf", type=float, default=0.6)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(4)
    X, d = load_real(a.labels, a.chips, 0.8, 128)
    X2, _ = load_real(a.labels, a.chips, 0.8, 192)
    y, res = d.yaw.values, {}
    preds = {"geometrique": (np.array([estimate(x, 0.8)[0] for x in X]), np.ones(len(y)))}
    for w in a.weights:
        n, p = w.split("=")
        for tta in (False, True):
            r = YawEstimator(p, tta=tta).predict(X2, 0.8)
            preds[n + ("+8sym" if tta else "")] = (r["yaw"], r["conf"])
    for n, (p, c) in preds.items():
        k = c >= a.min_conf
        res[n] = dict(tout=summary(p, y), ic95=boot(p, y), couverture=float(k.mean()), confiant=summary(p[k], y[k]) if k.any() else None,
                      par_split={s: summary(p[(d.split == s).values], y[(d.split == s).values]) for s in d.split.unique()})
        s, q = res[n]["tout"], res[n]["confiant"]
        print(f"{n:16s} n={s['n']} med {s['med']:.1f} {res[n]['ic95']['med']} MAE {s['mae']:.1f} <=5°: {s['acc5']:.2f} <=10°: {s['acc10']:.2f} "
              f"flip {s['flip']:.2f} | conf {k.mean():.0%}: med {q['med']:.1f} MAE {q['mae']:.1f} <=10°: {q['acc10']:.2f} flip {q['flip']:.2f}")
        res[n]["pires"] = [dict(k=int(d.k[i]), file=d.file[i], vrai=float(y[i]), pred=round(float(p[i]), 1), conf=round(float(c[i]), 2))
                           for i in np.argsort(-err(p, y))[:6]]
    json.dump(res, open(a.out + ".json", "w"), indent=1)
