"""Référence sans apprentissage : segmentation claire + moments + asymétrie.

1. objets clairs et peu saturés (chapeau haut-de-forme sur la luminance) ;
2. direction dominante par balayage de profils projetés : vue de dessus, les
   pales tracent une ligne perpendiculaire à l'axe de la nacelle ;
3. levée d'ambiguïté 180° : la nacelle est du côté opposé au vent.
"""
import cv2
import numpy as np


def estimate(img: np.ndarray, gsd: float) -> tuple[float, float]:
    """Renvoie (azimut estimé, score de confiance). ``img`` en BGR uint8."""
    f = img.astype(np.float32)
    lum, sat = f.min(2), np.ptp(f, axis=2)
    k = int(round(7 / gsd)) | 1
    th = cv2.morphologyEx(lum, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    w = np.clip(th - 0.5 * sat - 1.5 * th.std(), 0, None)
    n = img.shape[0]
    yy, xx = np.mgrid[:n, :n]
    w = w * np.exp(-((xx - n / 2) ** 2 + (yy - n / 2) ** 2) / (2 * (28 / gsd) ** 2))
    if w.sum() < 1e-3:
        return 0.0, 0.0
    ys, xs = np.nonzero(w > np.percentile(w[w > 0], 40))
    v = w[ys, xs]
    best = (-1.0, 0.0, 0.0)
    bins = np.arange(-n, n + 1)
    for d in np.arange(0, 180, 1.0):
        a = np.deg2rad(d)
        # coordonnée le long de l'azimut d ; une ligne perpendiculaire donne un pic
        s = xs * np.sin(a) - ys * np.cos(a)
        h = np.histogram(s, bins, weights=v)[0]
        h = np.convolve(h, [0.5, 1, 0.5], "same")
        score = float((h ** 2).sum())
        if score > best[0]:
            best = (score, d, float(bins[h.argmax()] + 0.5))
    _, d, s0 = best
    a = np.deg2rad(d)
    s = xs * np.sin(a) - ys * np.cos(a) - s0
    t = xs * np.cos(a) + ys * np.sin(a)
    on = np.abs(s) < 1.5
    t0 = np.average(t[on], weights=v[on]) if on.any() else t.mean()
    near = (np.abs(t - t0) < 12 / gsd) & (np.abs(s) > 2 / gsd) & (np.abs(s) < 14 / gsd)
    m = float((v[near] * np.sign(s[near])).sum())
    yaw = d if m < 0 else d + 180.0  # la masse (nacelle) est derrière le rotor
    return yaw % 360.0, best[0] / (v.sum() ** 2 + 1e-6)
