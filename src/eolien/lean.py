"""Inclinaison commune des mâts : dans une même prise de vue, tous les moyeux s'écartent du pied du même côté et d'autant.

Une seule machine peut être confondue avec un hangar ou un carrefour ; un décalage partagé par tout un parc, non. Ce module
retrouve donc l'angle de visée quand le fournisseur ne le donne pas, et le vérifie quand il le donne."""
from __future__ import annotations

import numpy as np

REACH = 112.0  # décalage le plus grand envisagé, en mètres
STEPS = sorted(((x, y) for x in (-64, 0, 64) for y in (-64, 0, 64)), key=lambda q: abs(q[0]) + abs(q[1]))  # centres de recherche, le pied d'abord


def common_shift(xy, w, sigma=6.0, reach=REACH):
    """Décalage partagé par le plus grand nombre de machines.

    ``xy`` (n, k, 2) : moyeux possibles de chaque machine, en mètres depuis le pied ; ``w`` (n, k) : leur vraisemblance, 0 à 1.
    Chaque machine donne au plus une voix à un même endroit. Renvoie (décalage, voix, soutien, soutien du meilleur rival) ; les
    soutiens sont rapportés aux machines qui ont une hypothèse sérieuse, car une position peut être celle d'une machine disparue."""
    xy, w = np.asarray(xy, float), np.asarray(w, float)
    w = np.where(np.hypot(xy[..., 0], xy[..., 1]) <= reach, w, 0)
    c = xy.reshape(-1, 2)[w.ravel() > 0.15]
    if not len(c):
        return np.zeros(2), 0.0, 0.0, 0.0
    d = np.hypot(c[:, None, None, 0] - xy[None, ..., 0], c[:, None, None, 1] - xy[None, ..., 1])
    votes = (np.exp(-0.5 * (d / sigma) ** 2) * w[None]).max(2).sum(1)
    best, top = c[votes.argmax()], votes.max()
    far = np.hypot(*(c - best).T) > 4 * sigma
    rival = votes[far].max() if far.any() else 0.0
    for _ in range(3):  # recentrage sur la médiane des moyeux qui ont voté
        q = np.where(np.hypot(xy[..., 0] - best[0], xy[..., 1] - best[1]) < 2.5 * sigma, w, 0)
        j, k = q.argmax(1), q.max(1) > 0.15
        if k.any():
            best = np.median(xy[k, j[k]], axis=0)
    n = max(1, int((w.max(1) > 0.3).sum()))
    return best, float(top), float(top / n), float(rival / n)


def candidates(engine, chips, gsd, steps, sym=None):
    """Moyeux possibles de chaque vignette centrée sur le pied : positions (n, 3 x centres, 2) en mètres (est, nord), vraisemblances."""
    c, X, W = (chips[0].shape[0] - 1) / 2, [], []
    for dx, dy in steps:
        xy, w, p = engine.locate(chips, gsd, [(c + dx / gsd, c - dy / gsd)] * len(chips), sym=sym)
        X.append((xy - c) * gsd * [1, -1])
        W.append(w * p[:, None])
    return np.concatenate(X, 1), np.concatenate(W, 1)


def measure(engine, chips, gsd):
    """Inclinaison commune de quelques machines : même sortie que ``common_shift``.

    À trois machines ou plus, leur accord vaut mieux que la moyenne des symétries, et coûte huit fois moins. La vue centrée sur
    le pied suffit presque toujours ; on ne cherche plus loin que si elle ne tranche pas nettement."""
    if len(chips) < 3:
        return common_shift(*candidates(engine, chips, gsd, STEPS))
    X, W = candidates(engine, chips, gsd, STEPS[:1], (0,))
    best = common_shift(X, W)
    if best[1] >= 1.5 and best[2] >= 0.6 and best[2] - best[3] >= 0.3:
        return best
    Y, V = candidates(engine, chips, gsd, STEPS[1:], (0,))
    return common_shift(np.concatenate([X, Y], 1), np.concatenate([W, V], 1))
