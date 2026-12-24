"""Jeu synthétique « satellite » à deux échelles, écrit directement sur disque.

* ``*_c.npy`` : vue large 160 px à 0,8 m (128 m) centrée sur le pied du mât -> localisateur ;
* ``*_f.npy`` : vue fine 176 px à 0,4 m centrée sur le moyeu (marge pour l'aléa de centrage) -> azimut ;
* ``*_y.npy`` : azimut, x et y du moyeu (pixels de la vue large) ; NaN s'il n'y a pas d'éolienne.
"""
import argparse
import glob
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from eolien.satsim import clouds, finish, sample_scene, snow

G, N, NC, NF = 0.4, 320, 160, 176


def work(a):
    files, i0, n, seed, out, neg = a
    cv2.setNumThreads(1)
    rng = np.random.default_rng(seed)
    C, F, Y = (np.load(out + s, mmap_mode="r+") for s in ("_c.npy", "_f.npy", "_y.npy"))
    for i in range(i0, i0 + n):
        b = cv2.imread(files[rng.integers(len(files))])
        o = rng.integers(0, b.shape[0] - 512 + 1, 2)
        b = np.rot90(b[o[0]:o[0] + 512, o[1]:o[1] + 512], rng.integers(4))
        b = cv2.resize(b[:, ::-1] if rng.random() < 0.5 else b, (N, N), interpolation=cv2.INTER_AREA)
        if rng.random() < neg:
            u = rng.random()
            im = clouds(N, rng) if u < 0.35 else snow(b.astype(np.float32), rng) if u < 0.5 else b.astype(np.float32)
            im, Y[i], h = finish(im, rng), np.nan, (N / 2, N / 2)
        else:
            im, t, h = sample_scene(b, G, rng)
            Y[i] = t.yaw, (h[0] + 0.5) / 2 - 0.5, (h[1] + 0.5) / 2 - 0.5
        C[i] = cv2.resize(im, (NC, NC), interpolation=cv2.INTER_AREA)
        M = np.float32([[1, 0, NF / 2 - 0.5 - h[0]], [0, 1, NF / 2 - 0.5 - h[1]]])
        F[i] = cv2.warpAffine(im, M, (NF, NF), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, default=0, help=">= 1000 : fonds réservés au test")
    ap.add_argument("--neg", type=float, default=0.15)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    files = [f for i, f in enumerate(sorted(glob.glob(a.bg))) if (i % 10 == 0) == (a.seed >= 1000)]
    new = np.lib.format.open_memmap
    new(a.out + "_c.npy", "w+", np.uint8, (a.n, NC, NC, 3)).flush()
    new(a.out + "_f.npy", "w+", np.uint8, (a.n, NF, NF, 3)).flush()
    new(a.out + "_y.npy", "w+", np.float32, (a.n, 3)).flush()
    k = 200
    jobs = [(files, i, min(k, a.n - i), a.seed * 10000 + i // k, a.out, a.neg) for i in range(0, a.n, k)]
    with ProcessPoolExecutor(a.workers) as ex:
        list(ex.map(work, jobs))
    y = np.load(a.out + "_y.npy")
    print(len(files), "fonds ;", a.n, "scènes dont", int(np.isnan(y[:, 0]).sum()), "sans éolienne ->", a.out)
