"""Planches d'annotation : passe 1 (vue large, moyeu), passe 2 (zoom nacelle).

Chaque tuile porte des graduations en pixels de tuile. L'annotateur note, pour
la passe 1, le moyeu ; pour la passe 2, le nez (côté rotor) et la queue de la
nacelle. L'azimut se déduit des deux points.
"""
import argparse

import cv2
import numpy as np
import pandas as pd

T = 300


def tile(path, cx, cy, half, label):
    im = cv2.imread(path)
    M = np.float32([[T / (2 * half), 0, T / 2 - cx * T / (2 * half)], [0, T / (2 * half), T / 2 - cy * T / (2 * half)]])
    im = cv2.warpAffine(im, M, (T, T), flags=cv2.INTER_CUBIC)
    for v in range(50, T, 50):
        n = 10 if v % 100 == 0 else 5
        for p, q in (((v, 0), (v, n)), ((0, v), (n, v)), ((v, T - n), (v, T)), ((T - n, v), (T, v))):
            cv2.line(im, p, q, (0, 255, 255), 1)
    cv2.putText(im, label, (12, 24), 0, 0.6, (0, 0, 0), 3)
    cv2.putText(im, label, (12, 24), 0, 0.6, (0, 255, 255), 1)
    cv2.rectangle(im, (0, 0), (T - 1, T - 1), (0, 0, 0), 1)
    return im


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--chips", required=True)
    ap.add_argument("--half-m", type=float, default=50)
    ap.add_argument("--hub", action="store_true", help="centre sur les colonnes hub_x, hub_y")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = pd.read_csv(a.csv)
    for s in range(0, len(d), 25):
        L = []
        for _, r in d.iloc[s:s + 25].iterrows():
            c = (r.hub_x, r.hub_y) if a.hub else (320, 320)
            L.append(tile(f"{a.chips}/{r.file}", *c, a.half_m / 0.25, str(r.k)))
        L += [np.zeros((T, T, 3), np.uint8)] * (-len(L) % 5)
        cv2.imwrite(f"{a.out}_{s // 25}.png", np.vstack([np.hstack(L[i:i + 5]) for i in range(0, len(L), 5)]))
