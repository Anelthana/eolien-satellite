"""Regroupe les vignettes IGN étiquetées en tableaux compacts (200 m de côté) pour l'apprentissage.

Trois usages par vignette : ``yaw`` (azimut sûr), ``hub`` (position sûre), ``absent`` (négatif).
Poids : chaque scène (parc x année) compte comme la racine de son nombre de machines, pour qu'un grand parc ne domine pas.
"""
import argparse

import cv2
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--labels", nargs="+", required=True)
ap.add_argument("--chips", nargs="+", required=True, help="un dossier par fichier d'étiquettes")
ap.add_argument("--split", default="train")
ap.add_argument("--side-m", type=float, default=200)
ap.add_argument("--hard", type=float, default=3.0, help="poids des cas où l'étiquette corrige la lecture actuelle")
ap.add_argument("--out", required=True)
a = ap.parse_args()
for csv, chips in zip(a.labels, a.chips, strict=True):
    d = pd.read_csv(csv)
    d = d[(d.split == a.split) & (d.niveau != "rejet")].reset_index(drop=True)
    g = float(d.gsd[0])
    n = round(a.side_m / g)
    X = np.lib.format.open_memmap(f"{a.out}_{d.source[0]}.npy", mode="w+", dtype=np.uint8, shape=(len(d), n, n, 3))
    for i, f in enumerate(d.file):
        im = cv2.imread(f"{chips}/{f}")
        o = (im.shape[0] - n) // 2
        X[i] = im[o:o + n, o:o + n]
    X.flush()
    pos = d.niveau != "absent"
    d["x"], d["y"] = (d.hub_x - o).where(pos), (d.hub_y - o).where(pos)
    d["w"] = 1 / np.sqrt(d.groupby(["parc", "annee"]).file.transform("size"))
    hard = d.label.notna() & (((d.label - d.yaw + 180) % 360 - 180).abs() > 30) | (pos & (d.pres < 0.5))
    d.loc[hard, "w"] *= a.hard
    d[["file", "parc", "annee", "gsd", "niveau", "label", "x", "y", "w"]].to_csv(f"{a.out}_{d.source[0]}.csv", index=False, float_format="%.4f")
    print(d.source[0], len(d), d.niveau.value_counts().to_dict(), "cas difficiles", int(hard.sum()))
