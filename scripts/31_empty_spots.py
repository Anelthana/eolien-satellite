"""Tire au hasard des lieux sans éolienne, à télécharger ensuite avec 27_fetch_ign.py.

De 700 à 3 000 m d'un parc, à plus de 600 m de toute éolienne connue : carrefours, villages, haies, cultures.
Les lieux restent dans le même jeu (apprentissage, réglage, test) que leur parc.
"""
import argparse
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

spec = importlib.util.spec_from_file_location("fetch", Path(__file__).with_name("27_fetch_ign.py"))
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)


def plan(lon, lat):
    return np.c_[np.asarray(lon) * 111320 * np.cos(np.radians(46.5)), np.asarray(lat) * 110570]


ap = argparse.ArgumentParser()
ap.add_argument("--turbines", required=True)
ap.add_argument("--coverage", required=True)
ap.add_argument("--source", choices=["PLEIADES", "SPOT"], required=True)
ap.add_argument("--splits", nargs="+", default=["train", "val"])
ap.add_argument("--per-park", type=int, default=1)
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--out", required=True)
a = ap.parse_args()
T, C, rng, R = pd.read_csv(a.turbines), pd.read_csv(a.coverage).set_index("parc"), np.random.default_rng(a.seed), []
near, ple = cKDTree(plan(T.lon, T.lat)), [c for c in C if c.startswith("PLEIADES")]
for p, g in T.groupby("parc"):
    s = fetch.split(g.lon.median(), g.lat.median())
    if s not in a.splits or not ((C.loc[p, ple] > 0.05).any() if a.source == "PLEIADES" else C["SPOT.2019"][p] > 0.5):
        continue
    k = 0
    for _ in range(60):
        q, r, t = g.iloc[rng.integers(len(g))], rng.uniform(700, 3000), rng.uniform(0, 2 * np.pi)
        lat, lon = q.lat + r * np.cos(t) / 110570, q.lon + r * np.sin(t) / (111320 * np.cos(np.radians(q.lat)))
        if near.query(plan([lon], [lat]))[0][0] > 600 and fetch.split(lon, lat) == s:
            R.append((f"vide-{a.source[0]}{len(R):05d}", lon, lat, p))
            k += 1
        if k == a.per_park:
            break
d = pd.DataFrame(R, columns=["id", "lon", "lat", "parc"])
d.to_csv(a.out, index=False)
print(a.source, len(d), "lieux,", d.parc.nunique(), "parcs")
