"""Outils circulaires. Tous les azimuts sont en degrés, sens horaire depuis le nord."""
import numpy as np


def diff(a, b):
    """Écart signé a - b ramené dans [-180, 180)."""
    return (np.asarray(a, float) - np.asarray(b, float) + 180.0) % 360.0 - 180.0


def err(a, b):
    """Erreur absolue modulo 360°."""
    return np.abs(diff(a, b))


def err_axis(a, b):
    """Erreur absolue modulo 180° : l'axe est bon, avant/arrière ignoré."""
    e = err(a, b)
    return np.minimum(e, 180.0 - e)


def circ_mean(a, w=None):
    a = np.deg2rad(np.asarray(a, float))
    w = np.ones_like(a) if w is None else np.asarray(w, float)
    return float(np.rad2deg(np.arctan2((w * np.sin(a)).sum(), (w * np.cos(a)).sum())) % 360)


def summary(pred, true) -> dict:
    """Métriques du benchmark. ``flip`` = part d'inversions avant/arrière (> 90°)."""
    e, ax = err(pred, true), err_axis(pred, true)
    return dict(n=int(e.size), mae=float(e.mean()), med=float(np.median(e)), p90=float(np.percentile(e, 90)),
                acc5=float((e <= 5).mean()), acc10=float((e <= 10).mean()),
                axis_mae=float(ax.mean()), axis_med=float(np.median(ax)), flip=float((e > 90).mean()))
