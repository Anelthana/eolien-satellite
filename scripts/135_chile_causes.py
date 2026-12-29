"""Pourquoi l'éolienne du Chili est-elle de travers ? Chaque cause laisse une trace différente (docs/protocole_solutions.md, essai 58).

    pip install pandas
    python scripts/135_chile_causes.py      # sans image, depuis les lectures publiées -> results/chili_causes_bilan.json
"""
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results" / "chili_causes_bilan.json"
sys.path.insert(0, str(ROOT / "scripts"))
c = importlib.import_module("131_chile_unread_years")
M, DRAWS = 9, 5000


def interval(f, n, rng, draws=DRAWS):
    v = [f(rng.integers(0, n, n)) for _ in range(draws)]
    return [round(float(x), 2) for x in np.nanpercentile(v, [2.5, 97.5])]


def slope(x, y):
    """Pente médiane entre toutes les paires de points (Theil-Sen) : une date aberrante ne la change pas."""
    i, j = np.triu_indices(len(x), 1)
    k = np.abs(x[i] - x[j]) > 1e-6
    return float(np.median((y[i] - y[j])[k] / (x[i] - x[j])[k]))


def follows(wind, e):
    """Degrés tournés par la machine quand ses voisines tournent d'un degré.

    1 si elle suit, 0 si elle est bloquée. L'écart est comparé au vent dans chacun des deux secteurs (est, ouest) : un cercle n'a pas de pente globale.
    """
    east = (wind >= 0) & (wind < 180)
    a = np.column_stack([east, ~east, c.diff(wind, follows_centre(wind))]).astype(float)
    return 1 + float(np.linalg.lstsq(a, e, rcond=None)[0][2])


def spread(e):
    return float(np.median(np.abs(e - np.median(e))))


def gain(wind, e):
    """Part de la dispersion expliquée par un écart qui change avec la direction (un tour et un demi-tour)."""
    s = np.radians(wind)
    a = np.column_stack([np.ones(len(e)), np.sin(s), np.cos(s), np.sin(2 * s), np.cos(2 * s)])
    r = e - a @ np.linalg.lstsq(a, e, rcond=None)[0]
    return 1 - float((r**2).sum() / ((e - e.mean())**2).sum())


def one(a, m, rng, full):
    d = c.gaps(a, m)[0]
    w, e = d.vent.to_numpy(), d.ecart.to_numpy()
    h = pd.to_datetime(d.t).dt
    t = (h.year + (h.day_of_year - 1) / 365.25).to_numpy()
    b = dict(dates=len(e), ecart=round(float(np.median(e)), 1), suit=round(follows(w, e), 2), dispersion=round(spread(e), 1), par_an=round(slope(t, e), 2))
    if full:
        g = gain(w, e)
        b |= dict(suit_95=interval(lambda i: follows(w[i], e[i]), len(e), rng), par_an_95=interval(lambda i: slope(t[i], e[i]), len(e), rng, 1000), direction_explique=round(g, 3),
                  direction_hasard=round(float(np.mean([gain(rng.permutation(w), e) >= g for _ in range(DRAWS)])), 3))
    return b


def fake(kind, w, e, t, rng):
    """Une autre cause, de même taille médiane (13,8°), ajoutée à une machine normale dont on a retiré l'écart."""
    e = e - np.median(e)
    if kind == "bloquee_a_moitie":  # tourne d'un demi-degré quand le vent tourne d'un degré, et part de 13,8° à gauche
        return e - 13.8 - 0.5 * c.diff(w, follows_centre(w))
    if kind == "intermittente":  # une date sur deux : juste, ou 27,6° à gauche
        return e - 27.6 * (rng.random(len(e)) < 0.5)
    if kind == "derive":  # de 0 à 27,6° entre la première et la dernière date
        return e - 27.6 * (t - t.min()) / (t.max() - t.min())
    if kind == "relief":  # par vent d'est seulement
        return e - 27.6 * ((w >= 0) & (w < 180))
    return e - 13.8  # décalage fixe


def follows_centre(w):
    """Direction moyenne du vent dans le secteur (est ou ouest) de chaque date."""
    east, s = (w >= 0) & (w < 180), np.radians(w)
    return np.where(east, *(np.degrees(np.angle(np.exp(1j * s[k]).mean())) if k.any() else 0 for k in (east, ~east)))


def power(a, limit, rng, turns=10):
    """Après coup : sur 16 machines normales, combien de fausses causes les quatre critères écartent-ils ?"""
    out = {}
    for kind in ("decalage_fixe", "bloquee_a_moitie", "intermittente", "derive", "relief"):
        kept = []
        for m in sorted(set(a.m) - {M}):
            d = c.gaps(a, m)[0]
            w, h = d.vent.to_numpy(), pd.to_datetime(d.t).dt
            t = (h.year + (h.day_of_year - 1) / 365.25).to_numpy()
            for _ in range(turns if kind == "intermittente" else 1):
                e = fake(kind, w, d.ecart.to_numpy(), t, rng)
                s, g = interval(lambda i, e=e, w=w: follows(w[i], e[i]), len(e), rng, 300), gain(w, e)
                y = interval(lambda i, e=e, t=t: slope(t[i], e[i]), len(e), rng, 200)
                kept.append([0.9 <= follows(w, e) <= 1.1 and s[0] >= 0.8 and s[1] <= 1.2, spread(e) <= limit, y[0] <= 0 <= y[1] and y[0] >= -3 and y[1] <= 3,
                             np.mean([gain(rng.permutation(w), e) >= g for _ in range(200)]) > 0.05])
        k = np.array(kept)
        out[kind] = dict(essais=len(k), passe_les_quatre=round(float(k.all(1).mean()), 2), passe_chacun=[round(float(x), 2) for x in k.mean(0)])
    return out


def ground(near):
    """Après coup : ce que le relief peut faire au plus, tous vents confondus, d'après le calcul de l'essai 6 (déviation en sin 2θ et cos 2θ, la même pour deux vents opposés)."""
    q = pd.read_csv(ROOT / "results" / "cbers_relief.csv")
    q = q[q.parc == "atacama"].set_index("m")
    w = np.radians(np.arange(360))
    turn = {m: np.degrees(q.a[m] * np.sin(2 * w) + q.b[m] * np.cos(2 * w)) for m in q.index}
    return dict(pente_au_pied=float(q.pente[M]), deviation_max=round(float(np.abs(turn[M]).max()), 1), face_aux_voisines_max=round(float(np.abs(turn[M] - np.median([turn[m] for m in near], 0)).max()), 1),
                pire_machine_du_secteur=round(float(max(np.abs(v).max() for v in turn.values())), 1))


def main():
    a, rng = c.everything(), np.random.default_rng(58)
    s = one(a, M, rng, True)
    rest = {int(m): one(a, m, rng, False) for m in sorted(a.m.unique()) if m != M}
    b = dict(machine=s, autres=rest)
    lo, hi = s["suit_95"]
    b["139"] = 0.9 <= s["suit"] <= 1.1 and lo >= 0.8 and hi <= 1.2
    b["140"] = s["dispersion"] <= max(q["dispersion"] for q in rest.values())
    lo, hi = s["par_an_95"]
    b["141"] = lo <= 0 <= hi and lo >= -3 and hi <= 3
    b["142"] = s["direction_hasard"] > 0.05
    b["apres_coup_relief"] = ground(c.gaps(a, M)[1])
    b["apres_coup_fausses_causes"] = power(a, max(q["dispersion"] for q in rest.values()), rng)
    REPORT.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(b, ensure_ascii=False))


if __name__ == "__main__":
    main()
