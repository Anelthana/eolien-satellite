"""La vérification de l'angle de visée, sur les prises satellite réelles : angle juste, inversé, ou faux de 90°."""
import argparse
import json

import cv2
import numpy as np
import pandas as pd

from eolien.engine import Engine
from eolien.pipeline import Settings, check_view, expected_shift

ap = argparse.ArgumentParser()
ap.add_argument("--chips", required=True, help="vignettes de 440 m à 0,25 m")
ap.add_argument("--out")
a = ap.parse_args()


class Chips:
    """Même interface que la scène ouverte, à partir de vignettes : la « position » est le numéro de vignette."""
    g = 0.25

    def __init__(self, files):
        self.im = [cv2.imread(f"{a.chips}/{f}") for f in files]

    def chip(self, i, _, half_m):
        h, m = int(np.ceil(half_m / self.g)), self.im[i].shape[0] // 2
        return self.im[i][m - h:m + h, m - h:m + h]

    def metres(self, p, n):
        return float((p[0] - n / 2 + 0.5) * self.g), float(-(p[1] - n / 2 + 0.5) * self.g)


d = pd.concat([pd.read_csv(f"data/real_labels_{f}.csv", dtype={"catalog": str}) for f in ("satellite", "oblique")])
d, e, out = d[d.status == "ok"], Engine(threads=4), []
for c, q in d.groupby("catalog"):
    sc, o, v = Chips(q.file), q.off_nadir.iloc[0], q.view_az.iloc[0]
    m = np.where(q.split == "oblique", 520, 320)[0] - 0.5  # centre des vignettes annotées
    vrai = np.median(np.stack([(q.hx - m) * 0.25, (m - q.hy) * 0.25], 1), 0)  # décalage annoté du moyeu
    r = dict(catalog=c, n=len(q), off_nadir=float(o))
    for name, dv in (("juste", 0), ("inverse", 180), ("faux_90", 90)):
        got, w = check_view(sc, e, [(i, 0) for i in range(len(q))], expected_shift(Settings(off_nadir=o, view_azimuth=(v + dv) % 360)))
        r[name] = "rien à signaler" if w is None else "inversé" if "inversé" in w else "hauteur" if "hauteur" in w else "incohérent"
        r[name + "_ecart_m"] = round(float(np.hypot(got[0] - vrai[0], got[1] - vrai[1])), 1)
    out.append(r)
    print(r)
if a.out:
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
