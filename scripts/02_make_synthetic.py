"""Génère un jeu synthétique (images uint8 + azimuts) sur fonds réels."""
import argparse
import glob
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

from eolien.simulator import sample


def work(a):
    files, n, seed, gsd, px, src = a
    cv2.setNumThreads(1)
    rng = np.random.default_rng(seed)
    X, y = np.empty((n, px, px, 3), np.uint8), np.empty(n, np.float32)
    f = src / gsd
    need = int(np.ceil(px / f))
    for i in range(n):
        b = cv2.imread(files[rng.integers(len(files))])
        o = rng.integers(0, b.shape[0] - need + 1, 2)
        b = np.rot90(b[o[0]:o[0] + need, o[1]:o[1] + need], rng.integers(4))
        b = cv2.resize(b[:, ::-1] if rng.random() < 0.5 else b, (px, px), interpolation=cv2.INTER_AREA)
        X[i], t = sample(b, gsd, rng)
        y[i] = t.yaw
    return X, y


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", required=True, help="glob des fonds PNG")
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gsd", type=float, default=0.5)
    ap.add_argument("--px", type=int, default=192)
    ap.add_argument("--src-gsd", type=float, default=0.25)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    files = sorted(glob.glob(a.bg))
    # Fonds séparés entre entraînement et test : la graine fixe la partition.
    files = [f for i, f in enumerate(files) if (i % 10 == 0) == (a.seed >= 1000)]
    k = a.workers * 4
    jobs = [(files, a.n // k, a.seed * 100 + j, a.gsd, a.px, a.src_gsd) for j in range(k)]
    with ProcessPoolExecutor(a.workers) as ex:
        R = list(ex.map(work, jobs))
    np.save(a.out + "_x.npy", np.concatenate([r[0] for r in R]))
    np.save(a.out + "_y.npy", np.concatenate([r[1] for r in R]))
    print(len(files), "fonds ;", sum(len(r[1]) for r in R), "images ->", a.out)
