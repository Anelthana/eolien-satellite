"""Penmanshiel : le défaut tient-il si l'on change la façon de le calculer ? (docs/protocole_solutions.md, essai 30, « La cause »)

    python scripts/107_anemometer_check.py --capteurs capteurs      # fichiers de scripts/101_farm_sensors.py telecharger ; une minute

1. Une autre étude publique y voit 2 à 9° de l'autre côté, avec l'anémomètre de la machine, placé derrière le rotor. On refait ce calcul, aussi au parc témoin.
2. Le calcul publié, avec d'autres voisines, et rangé par direction du vent au lieu de celle de la nacelle.
3. Le même sur des puissances inventées, avec un relief inventé, sans défaut puis avec −3,5°.
Fait après coup : ce sont des contrôles, pas des critères.
"""
import argparse
import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results/britanniques_controles.csv"
PARKS, YEARS = ("Penmanshiel", "Kelmarsh"), range(2017, 2024)
WAYS = {"deux voisines, rangé par nacelle": (2, 0.01, False), "deux voisines, rangé par vent": (2, 0.01, True), "toutes les machines, rangé par vent": (20, 0.01, True), "toutes, sillages compris": (20, 9, True)}


def _farm():
    spec = importlib.util.spec_from_file_location("s101", Path(__file__).with_name("101_farm_sensors.py"))
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = _farm()


def around(a):
    a = np.radians(a)
    return np.degrees(np.arctan2(np.nanmean(np.sin(a), 1), np.nanmean(np.cos(a), 1))) % 360


def own_wind(d, ids):
    """Sommet de la puissance selon la girouette, à vent égal sur l'anémomètre de la machine : la méthode de l'autre étude, en plus simple."""
    out = []
    for i in ids:
        q = d[(d.id == i) & d.p.between(150, 1500) & (d.vane.abs() < 20) & (d.ws > 3)]
        y = np.log(q.p)
        y = y - y.groupby((q.ws * 4).round()).transform("mean")
        k = y.abs() < 0.7
        a, b, _ = np.polyfit(q.vane[k], y[k], 2)
        out.append(-b / (2 * a) - q.vane.mean() if a < 0 else np.nan)
    return np.array(out)


def joint(P, V, Y, m, near, loss, by_wind, fake=None):
    """Le calcul de l'essai 30, sans tirage. ``fake`` : puissances inventées, avec ce défaut et un relief au hasard."""
    n, dist, model = len(m), F.layout(m)[0], F.loss(m)
    true, L = around(Y + V), np.log(P)
    if fake is not None:
        rng, h = np.random.default_rng(2), np.arange(1, 7)[:, None] * np.radians(true)
        L = np.where(np.isfinite(L), -1.4 * np.radians(V - fake) ** 2 + rng.normal(0, 0.12, L.shape), np.nan)
        L += np.stack([c[0] @ np.cos(h) + c[1] @ np.sin(h) for c in rng.normal(0, 0.08, (n, 2, 6))], 1)
    wind = true if by_wind else around(Y)
    ls = np.stack([np.interp(wind, F.FINE, -v, period=360) for v in model], 1)
    rows = []
    for a, b in sorted({(min(i, j), max(i, j)) for i in range(n) for j in np.argsort(dist[i])[1:near + 1]}):
        k = np.isfinite(L[:, a] + L[:, b]) & (ls[:, a] < loss) & (ls[:, b] < loss)
        rows.append(np.c_[np.full(k.sum(), a), np.full(k.sum(), b), wind[k] // 5, L[k, a] - L[k, b], V[k, a], V[k, b]])
    t = np.vstack(rows)
    a, b, r, X = t[:, 0].astype(int), t[:, 1].astype(int), np.arange(len(t)), np.zeros((len(t), n + 2))
    X[r, a], X[r, b], X[:, n], X[:, n + 1] = t[:, 4], -t[:, 5], t[:, 5] ** 2 - t[:, 4] ** 2, np.where(np.abs(t[:, 3]) < 1.5, t[:, 3], 0)
    best, _ = F.fit(X, np.unique(t[:, 0] * 1e7 + t[:, 1] * 1e4 + t[:, 2], return_inverse=True)[1], np.ones(len(t)), n)
    return best - np.nanmean(V, 0)


def year(a):
    folder, park, y = a
    m, day = F.machines(park), pd.Timestamp(y, 7, 2)
    d, north = F.load(folder, park, day, 182), F._north((folder, park, day), 182)
    d = d[d.vane.notna()]
    d = d.assign(nac=(d.nac - d.id.map(north.set_index("turbine").decalage)) % 360)
    q = d[d.p.between(150, 1500) & (d.vane.abs() <= 20) & (d.tour <= 2)]
    P, V, Y = (F.wide(q, c, list(m.id)).to_numpy() for c in ("p", "vane", "nac"))
    found = {"son propre anémomètre": own_wind(d, list(m.id))}
    found |= {k: joint(P, V, Y, m, *w) for k, w in WAYS.items()}
    found |= {f"inventé, défaut {v}".replace(".", ","): joint(P, V, Y, m, 2, 0.01, True, v) for v in (0, -3.5)}
    return [dict(parc=park, annee=y, calcul=k, mediane=round(float(np.nanmedian(v)), 1), a_gauche=int((v < 0).sum()), machines=int(np.isfinite(v).sum())) for k, v in found.items()]


def resume(t):
    out: dict = {}
    for (way, park), g in t.groupby(["calcul", "parc"], sort=False):
        out.setdefault(way, {})[park] = dict(de=float(g.mediane.min()), a=float(g.mediane.max()), a_gauche=f"{g.a_gauche.sum()} sur {g.machines.sum()}")
    return out


def main(folder):
    with ProcessPoolExecutor(3) as ex:
        t = pd.DataFrame([r for q in ex.map(year, [(folder, p, y) for p in PARKS for y in YEARS]) for r in q])
    t.to_csv(OUT, index=False)
    print(json.dumps(resume(t), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--capteurs", type=Path, required=True)
    main(ap.parse_args().capteurs)
