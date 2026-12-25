"""Jeu synthétique pour la lecture de l'ombre, vue depuis le soleil (``eolien.shadow.view``).

* ``*_v.npy`` : vues de 224 pixels à 0,8 m, centrées à 95 m au-dessus du pied du mât. ``--looks`` : part des vues centrées plus bas ou
  plus haut, comme les cherche ``eolien.shadow.read`` (petites machines, positions décalées, très grands mâts) ;
* ``*_y.npy`` : azimut dans la vue, x et y du moyeu ; NaN s'il n'y a pas d'ombre, ou si la végétation la rend illisible.

``--bg`` : dossiers de fonds sans éolienne, avec leur résolution, par exemple ``data/bg=0.25 data/vide_spot=1.0``.
"""
import argparse
import glob
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from eolien.satsim import sample_sun_view
from eolien.shadow import HEIGHT, LOOKS


def work(a):
    sets, i0, n, seed, out, neg, looks = a
    cv2.setNumThreads(1)
    rng = np.random.default_rng(seed)
    X, Y = (np.load(out + s, mmap_mode="r+") for s in ("_v.npy", "_y.npy"))
    for i in range(i0, i0 + n):
        files, g = sets[rng.integers(len(sets))]
        b = np.rot90(cv2.imread(files[rng.integers(len(files))]), rng.integers(4))
        height = HEIGHT * (rng.choice(LOOKS[1:], p=[0.75, 0.25]) if rng.random() < looks else 1.0)
        X[i], t, h, ok = sample_sun_view(b[:, ::-1] if rng.random() < 0.5 else b, g, rng, rng.random() >= neg, height, 12.0 if rng.random() < looks / 2 else 4.0)
        Y[i] = (t.yaw, *h) if ok else (np.nan,) * 3


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", nargs="+", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, default=0, help=">= 1000 : fonds réservés au test")
    ap.add_argument("--neg", type=float, default=0.15)
    ap.add_argument("--looks", type=float, default=0.4)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sets = []
    for q in a.bg:
        d, g = q.split("=")
        f = sorted(glob.glob(d + "/*.png") + glob.glob(d + "/*.jpg"))
        sets.append(([x for i, x in enumerate(f) if (i % 10 == 0) == (a.seed >= 1000)], float(g)))
    new = np.lib.format.open_memmap
    new(a.out + "_v.npy", "w+", np.uint8, (a.n, 224, 224, 3)).flush()
    new(a.out + "_y.npy", "w+", np.float32, (a.n, 3)).flush()
    k = 100
    jobs = [(sets, i, min(k, a.n - i), a.seed * 10000 + i // k + 5_000_000, a.out, a.neg, a.looks) for i in range(0, a.n, k)]
    with ProcessPoolExecutor(a.workers) as ex:
        list(ex.map(work, jobs))
    y = np.load(a.out + "_y.npy")
    print([len(f) for f, _ in sets], "fonds ;", a.n, "vues dont", int(np.isnan(y[:, 0]).sum()), "sans ombre lisible ->", a.out)
