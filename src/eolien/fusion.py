"""Contexte de parc et de vent, et intervalles calibrés (NumPy seul).

Principe : **l'image donne l'angle, le contexte ne sert qu'à départager l'avant de l'arrière.**
Un parc à l'arrêt, ou une machine en panne d'orientation, ne suit pas ses voisines : si le
consensus pouvait déplacer l'angle, il effacerait exactement les anomalies que l'on cherche.
"""
from __future__ import annotations

import numpy as np

NB = 72
CENTERS = np.arange(NB) * 360.0 / NB


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


def von_mises(mu, sigma_deg):
    """Densité par classe (somme 1) d'une direction ``mu`` connue à ``sigma_deg`` près."""
    k = 1 / np.deg2rad(sigma_deg) ** 2
    w = np.exp(k * (np.cos(np.deg2rad(CENTERS - np.asarray(mu, float)[..., None])) - 1))
    return w / w.sum(-1, keepdims=True)


def mass(P, angle, half=20.0):
    """Probabilité à moins de ``half`` degrés de ``angle`` (une valeur par ligne)."""
    return (P * (np.abs(diff(CENTERS[None], np.asarray(angle)[:, None])) <= half)).sum(1)


def rotate(P, degrees):
    """Tourne chaque distribution (n, 72) de ``degrees`` (une valeur par ligne), dans le sens horaire."""
    s = np.asarray(degrees, float) * NB / 360
    k = np.floor(s).astype(int)
    a, i = (s - k)[:, None], np.arange(NB)[None]
    return (1 - a) * np.take_along_axis(P, (i - k[:, None]) % NB, 1) + a * np.take_along_axis(P, (i - k[:, None] - 1) % NB, 1)


def blend(P, Q, a, b):
    """Produit de deux lectures indépendantes de la même machine. ``a`` et ``b`` (n,) : crédit accordé à chacune, 0 à 1.

    Le reste du crédit va à « je ne sais pas » (uniforme) : une lecture à crédit nul ne change rien, et deux lectures qui se
    contredisent laissent deux modes, donc une confiance basse."""
    a, b = np.asarray(a, float)[:, None], np.asarray(b, float)[:, None]
    F = (a * P + (1 - a) / NB) * (b * Q + (1 - b) / NB)
    return F / F.sum(1, keepdims=True)


def consensus(P, sigma=12.0, outlier=0.25, ok=None):
    """Direction dominante d'un parc. Renvoie (direction, part des machines qui la suivent)."""
    P = np.asarray(P)[slice(None) if ok is None else np.asarray(ok)]
    if len(P) < 3:
        return np.nan, 0.0
    K = von_mises(CENTERS, sigma)
    L = np.log(outlier / NB + (1 - outlier) * P @ K.T)
    s = L.sum(0)
    j = int(s.argmax())
    # affinage sous le pas de 5° : parabole sur la log-vraisemblance
    lo, c, hi = s[j - 1], s[j], s[(j + 1) % NB]
    d = 0.5 * (lo - hi) / min(lo - 2 * c + hi, -1e-9)
    mu = (CENTERS[j] + np.clip(d, -0.5, 0.5) * 360 / NB) % 360
    return float(mu), float((mass(P, np.full(len(P), mu), 25.0) > 0.5).mean())


def wind_prior(direction, speed):
    """A priori de vent : inutilisable sous 3 m/s, de plus en plus précis ensuite."""
    if direction is None or not np.isfinite(direction) or speed < 3:
        return None
    return von_mises(direction, float(np.interp(speed, [3, 6, 10], [45, 28, 20])))


def resolve(P, yaw, wind=None, min_support=0.6, trust_image=0.9, outlier=0.15, who=None):
    """Départage avant/arrière. ``P`` (n, 72), ``yaw`` angle lu dans l'image.

    Une lecture nette (``trust_image`` de la masse du bon côté) n'est jamais retournée. ``who`` (n,) : numéro de la machine vue par chaque
    lecture ; une machine listée deux fois ne vote qu'une fois.
    Renvoie un dictionnaire de colonnes."""
    P, yaw = np.asarray(P, float), np.asarray(yaw, float)
    n = len(P)
    who = np.arange(n) if who is None else np.asarray(who)
    first = np.isin(np.arange(n), np.unique(who, return_index=True)[1])
    front, back = mass(P, yaw), mass(P, yaw + 180)
    share = front / np.maximum(front + back, 1e-9)
    out, turned, cons, supp = yaw.copy(), np.zeros(n, bool), np.full(n, np.nan), np.zeros(n)
    prob = share.copy()
    for i in range(n):
        others = first & (who != who[i])  # une machine ne vote pas pour elle-même
        mu, s = consensus(P, ok=others)
        cons[i], supp[i] = mu, s
        prior = np.full(NB, 1.0 / NB)
        if s >= min_support:
            prior = prior * (outlier / NB + (1 - outlier) * von_mises(mu, 15.0))
        if wind is not None:
            prior = prior * (outlier / NB + (1 - outlier) * wind)
        j = int(round(yaw[i] / 5)) % NB
        a, b = share[i] * prior[j], (1 - share[i]) * prior[(j + NB // 2) % NB]
        prob[i] = a / max(a + b, 1e-30)
        if prob[i] < 0.5 and share[i] < trust_image:
            out[i], turned[i], prob[i] = (yaw[i] + 180) % 360, True, 1 - prob[i]
        elif share[i] >= trust_image:
            prob[i] = max(prob[i], share[i])
    return dict(yaw=out, turned=turned, p_sense=prob, consensus=cons, support=supp, share=share)


class Interval:
    """Demi-largeur d'intervalle à 90 % selon la confiance, par prédiction conforme.

    Table croissante : seuils de confiance et demi-largeurs associées."""

    def __init__(self, edges, width):
        self.edges, self.width = np.asarray(edges, float), np.asarray(width, float)

    @classmethod
    def fit(cls, conf, err, level=0.9, n_groups=3):
        conf, err = np.asarray(conf), np.asarray(err)
        edges = np.quantile(conf, np.linspace(0, 1, n_groups + 1)[1:-1])
        g, w = np.digitize(conf, edges), []
        for k in range(n_groups):
            e = np.sort(err[g == k])
            r = int(np.ceil((len(e) + 1) * level)) - 1  # rang conforme, échantillon fini
            w.append(e[r] if r < len(e) else 180.0)
        return cls(edges, np.minimum.accumulate(w))  # plus confiant = jamais plus large

    def __call__(self, conf):
        return self.width[np.digitize(conf, self.edges)]
