"""Chargement : jeu synthétique en mémoire et vignettes réelles annotées."""
import cv2
import numpy as np


def center_crop(img, src_gsd, gsd, px, cx=None, cy=None):
    """Rééchantillonne une vignette à ``gsd`` et découpe ``px`` autour de (cx, cy) (pixels source)."""
    h = img.shape[0]
    cx, cy = (h / 2 if cx is None else cx), (h / 2 if cy is None else cy)
    s = src_gsd / gsd
    if s < 1:  # filtre anti-repliement avant sous-échantillonnage
        img = cv2.GaussianBlur(img, (0, 0), 0.4 / s)
    M = np.float32([[s, 0, px / 2 - cx * s], [0, s, px / 2 - cy * s]])
    return cv2.warpAffine(img, M, (px, px), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def load_real(labels, chips, gsd, px, src_gsd=0.25, status="ok"):
    import pandas as pd
    d = pd.read_csv(labels)
    d = d[d.status == status].reset_index(drop=True)
    X = np.stack([center_crop(cv2.imread(f"{chips}/{f}"), src_gsd, gsd, px) for f in d.file])
    return X, d


def dihedral(X, y, k):
    """Transformation exacte n° k (0-7) : rotations de 90° puis miroir est-ouest."""
    X = np.rot90(X, k % 4, axes=(1, 2))  # rot90 image = sens antihoraire
    y = (y - 90 * (k % 4)) % 360
    if k >= 4:
        X, y = X[:, :, ::-1], (-y) % 360
    return np.ascontiguousarray(X), y
