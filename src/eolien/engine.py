"""Moteur d'inférence de production : ONNX Runtime + NumPy, sans PyTorch."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from .data import center_crop

MODELS = Path(__file__).resolve().parent / "weights"
NB = 72


def softmax(z):
    z = np.exp(z - z.max(1, keepdims=True))
    return z / z.sum(1, keepdims=True)


def to_canonical(p, k):
    """Probabilités prédites sur la symétrie n° ``k`` ramenées au repère d'origine (exact)."""
    if k >= 4:
        p = p[:, (-np.arange(NB)) % NB]
    return np.roll(p, (k % 4) * NB // 4, axis=1)


def decode_yaw(P, half=3):
    """(azimut, masse autour du mode) à partir des probabilités (n, 72)."""
    k = P.argmax(1)[:, None]
    idx = (k + np.arange(-half, half + 1)) % NB
    w, c = np.take_along_axis(P, idx, 1), np.deg2rad(idx * 360.0 / NB)
    return np.degrees(np.arctan2((w * np.sin(c)).sum(1), (w * np.cos(c)).sum(1))) % 360 % 360, w.sum(1)  # deux fois : -1e-14 % 360 vaut 360,0


def peaks(H, top=3, stride=4, radius=2):
    """``top`` maxima séparés de cartes (n, h, h) : positions (n, top, 2) en pixels d'entrée, et masses."""
    n, h = H.shape[:2]
    xy, w = np.full((n, top, 2), (h - 1) / 2), np.zeros((n, top))
    for b in range(n):
        m = H[b].copy()
        for t in range(top):
            j, i = np.unravel_index(m.argmax(), m.shape)
            s = np.s_[max(j - radius, 0):j + radius + 1, max(i - radius, 0):i + radius + 1]
            q = m[s]
            w[b, t] = q.sum()
            if w[b, t] <= 0:
                break
            jj, ii = np.arange(s[0].start, s[0].start + q.shape[0]), np.arange(s[1].start, s[1].start + q.shape[1])
            xy[b, t] = (q.sum(0) * ii).sum() / w[b, t], (q.sum(1) * jj).sum() / w[b, t]
            m[s] = 0
    return (xy + 0.5) * stride - 0.5, w


class Engine:
    """Deux étages : localisation du moyeu (vue large), puis azimut (vue fine).

    Deux paires de réseaux : ``""`` lit la machine, sur 8 symétries ; ``"shadow_"`` lit son ombre redressée par
    ``sun.SunView``, où seul le miroir gauche-droite est une symétrie."""

    WIDE, WIDE_GSD, FINE = 160, 0.8, 128
    FINE_GSD, SYM = {"": 0.4, "shadow_": 0.8}, {"": tuple(range(8)), "shadow_": (0, 4)}

    def __init__(self, models=MODELS, threads=0, batch=32):
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = threads
        models = Path(models)
        self.files = {k: f for k in ("hub", "yaw", "shadow_hub", "shadow_yaw") if (f := models / f"{k}.onnx").exists()}
        self.s = {k: ort.InferenceSession(str(f), o, providers=ort.get_available_providers()) for k, f in self.files.items()}
        self.batch, self.meta = batch, json.loads((models / "calibration.json").read_text())

    def version(self):
        return {k: hashlib.sha256(f.read_bytes()).hexdigest()[:12] for k, f in self.files.items()}

    def _run(self, name, X):
        """``X`` : (n, H, W, 3) BGR uint8."""
        s = self.s[name]
        x = np.ascontiguousarray(X[..., ::-1]).transpose(0, 3, 1, 2).astype(np.float32)
        return np.concatenate([s.run(None, {"x": x[i:i + self.batch]})[0] for i in range(0, len(x), self.batch)])

    def heat(self, X, kind="", sym=None):
        """Cartes (n, 40, 40) de position du moyeu et présence, pour des vues ``X`` de 160 pixels déjà à 0,8 m.

        ``sym`` : symétrie(s) à moyenner, toutes par défaut ; une seule suffit pour une recherche grossière."""
        H, none, sym = 0, 0, sym or self.SYM[kind]
        for k in sym:
            t = np.rot90(X, k % 4, axes=(1, 2))
            q = softmax(self._run(kind + "hub", t[:, :, ::-1] if k >= 4 else t))
            m = q[:, 1:].reshape(len(q), 40, 40)
            H = H + np.rot90(m[:, :, ::-1] if k >= 4 else m, -(k % 4), axes=(1, 2)) / len(sym)
            none = none + q[:, 0] / len(sym)
        return H, 1 - none

    def locate(self, imgs, gsd, centers=None, top=3, kind="", sym=None):
        """Hypothèses de position du moyeu. Renvoie (positions (n, top, 2) en pixels source, poids (n, top), présence)."""
        C = np.array([(im.shape[1] / 2 - 0.5, im.shape[0] / 2 - 0.5) if centers is None else centers[i] for i, im in enumerate(imgs)])
        H, presence = self.heat(np.stack([center_crop(im, gsd, self.WIDE_GSD, self.WIDE, *c) for im, c in zip(imgs, C, strict=True)]), kind, sym)
        xy, w = peaks(H, top)
        return (xy - self.WIDE / 2) * self.WIDE_GSD / gsd + C[:, None], w, presence

    def read_yaw(self, imgs, gsd, hubs, kind=""):
        """Probabilités (n, 72) de l'azimut, moyennées sur les symétries."""
        X = np.stack([center_crop(im, gsd, self.FINE_GSD[kind], self.FINE, *h) for im, h in zip(imgs, hubs, strict=True)])
        P, sym = 0, self.SYM[kind]
        for k in sym:
            t = np.rot90(X, k % 4, axes=(1, 2))
            P = P + to_canonical(softmax(self._run(kind + "yaw", t[:, :, ::-1] if k >= 4 else t)), k)
        return P / len(sym)

    def predict(self, imgs, gsd, centers=None, min_weight=0.1, kind=""):
        """Azimut de chaque vignette. Si la position du moyeu est ambiguë, plusieurs hypothèses sont
        lues puis mélangées : des lectures contradictoires font baisser la confiance."""
        n = len(imgs)
        xy, w, pres = self.locate(imgs, gsd, centers, kind=kind)
        w = np.where(w >= min_weight * w[:, :1], w, 0)
        i, h = np.nonzero(w)
        Q = self.read_yaw([imgs[a] for a in i], gsd, xy[i, h], kind)
        s = w[i, h] * decode_yaw(Q)[1] ** 2  # poids = plausibilité du moyeu x netteté de la lecture
        P, best, hub = np.zeros((n, NB)), np.zeros(n), xy[:, 0].copy()
        for a, b, q, v in zip(i, h, Q, s, strict=True):
            P[a] += v * q
            if v > best[a]:
                best[a], hub[a] = v, xy[a, b]
        P /= P.sum(1, keepdims=True)
        yaw, conf = decode_yaw(P)
        return dict(yaw=yaw, conf=conf, probs=P, hub=hub, presence=pres)


def stretch(img, lo_hi=None):
    """Ramène une image (H, W, C) quelconque en uint8 ; 8 bits inchangé."""
    if img.dtype == np.uint8:
        return img
    lo, hi = lo_hi if lo_hi is not None else np.percentile(img, [0.5, 99.5], axis=(0, 1))
    return (np.clip((img.astype(np.float32) - lo) / np.maximum(np.asarray(hi, np.float32) - lo, 1e-6), 0, 1) * 255).astype(np.uint8)


cv2.setNumThreads(1)
