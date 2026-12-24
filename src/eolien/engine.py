"""Moteur d'inférence de production : ONNX Runtime + NumPy, sans PyTorch."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from .data import center_crop

MODELS = Path(__file__).resolve().parents[2] / "models"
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
    return np.degrees(np.arctan2((w * np.sin(c)).sum(1), (w * np.cos(c)).sum(1))) % 360, w.sum(1)


def decode_hub(z, prior=None, stride=4):
    """(x, y) du moyeu en pixels de la vue large, et probabilité de présence."""
    p = softmax(z)
    q = p[:, 1:] if prior is None else p[:, 1:] * prior
    n = int(round(np.sqrt(q.shape[1])))
    out = np.empty((len(q), 2))
    for b, h in enumerate(q.reshape(-1, n, n)):
        j, i = np.unravel_index(h.argmax(), h.shape)
        jj, ii = np.arange(max(j - 2, 0), min(j + 3, n)), np.arange(max(i - 2, 0), min(i + 3, n))
        w = h[np.ix_(jj, ii)]
        out[b] = (w.sum(0) * ii).sum() / w.sum(), (w.sum(1) * jj).sum() / w.sum()
    return (out + 0.5) * stride - 0.5, 1 - p[:, 0]


class Engine:
    """Deux étages : localisation du moyeu (vue large), puis azimut (vue fine, 8 symétries)."""

    WIDE, WIDE_GSD, FINE, FINE_GSD = 160, 0.8, 128, 0.4

    def __init__(self, models=MODELS, threads=0, batch=32):
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = threads
        models = Path(models)
        self.files = {k: models / f"{k}.onnx" for k in ("hub", "yaw")}
        self.s = {k: ort.InferenceSession(str(f), o, providers=ort.get_available_providers()) for k, f in self.files.items()}
        self.batch, self.meta = batch, json.loads((models / "calibration.json").read_text())

    def version(self):
        return {k: hashlib.sha256(f.read_bytes()).hexdigest()[:12] for k, f in self.files.items()}

    def _run(self, name, X):
        """``X`` : (n, H, W, 3) BGR uint8."""
        s = self.s[name]
        x = np.ascontiguousarray(X[..., ::-1]).transpose(0, 3, 1, 2).astype(np.float32)
        return np.concatenate([s.run(None, {"x": x[i:i + self.batch]})[0] for i in range(0, len(x), self.batch)])

    def locate(self, imgs, gsd, centers=None, prior=None):
        """Position du moyeu en pixels source de chaque vignette, et présence."""
        C = [(im.shape[1] / 2 - 0.5, im.shape[0] / 2 - 0.5) if centers is None else centers[i] for i, im in enumerate(imgs)]
        X = np.stack([center_crop(im, gsd, self.WIDE_GSD, self.WIDE, *c) for im, c in zip(imgs, C)])
        xy, p = decode_hub(self._run("hub", X), prior)
        return (xy - self.WIDE / 2) * self.WIDE_GSD / gsd + np.array(C), p

    def read_yaw(self, imgs, gsd, hubs):
        """Probabilités (n, 72) de l'azimut, moyennées sur les 8 symétries."""
        X = np.stack([center_crop(im, gsd, self.FINE_GSD, self.FINE, *h) for im, h in zip(imgs, hubs)])
        P = 0
        for k in range(8):
            t = np.rot90(X, k % 4, axes=(1, 2))
            P = P + to_canonical(softmax(self._run("yaw", t[:, :, ::-1] if k >= 4 else t)), k)
        return P / 8

    def predict(self, imgs, gsd, prior=None):
        hubs, pres = self.locate(imgs, gsd, prior=prior)
        P = self.read_yaw(imgs, gsd, hubs)
        yaw, conf = decode_yaw(P)
        return dict(yaw=yaw, conf=conf, probs=P, hub=hubs, presence=pres)


def stretch(img, lo_hi=None):
    """Ramène une image (H, W, C) quelconque en uint8 ; 8 bits inchangé."""
    if img.dtype == np.uint8:
        return img
    lo, hi = lo_hi if lo_hi is not None else np.percentile(img, [0.5, 99.5], axis=(0, 1))
    return (np.clip((img.astype(np.float32) - lo) / np.maximum(np.asarray(hi, np.float32) - lo, 1e-6), 0, 1) * 255).astype(np.uint8)


cv2.setNumThreads(1)
