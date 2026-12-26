"""Azimut des éoliennes d'Out Newton mesuré au laser (Environment Agency), référence de docs/protocole_laser.md.

    python scripts/46_laser_truth.py laser/*.zip --out results/laser_passages.csv

Les archives viennent de https://environment.data.gov.uk/survey (« LIDAR Point Cloud », dalle TA3520). Demande laspy et lazrs.
"""

import argparse
import io
import re
import zipfile
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.optimize import minimize

MACHINES = {  # position du rotor, British National Grid (EPSG:27700)
    0: (538691.2, 421602.7),
    1: (538825.3, 421181.4),
    2: (538904.0, 421515.5),
    3: (539053.7, 421169.2),
    4: (539284.0, 421163.8),
}
GROUND, LOW, HIGH = 20, 30, 90  # centile du sol, puis hauteurs gardées (m)


def explained(xy, a, c):
    """Part de chaque point expliquée par un T : rotor en travers de l'azimut ``a``, nacelle derrière."""
    f = np.array([np.sin(a), np.cos(a)])
    u, v = (xy - c) @ f, (xy - c) @ np.array([f[1], -f[0]])
    rotor = np.exp(-((u / 0.7) ** 2)) * (abs(v) < 25)
    nacelle = np.exp(-((v / 1.2) ** 4)) * (u < 3.5) * (u > -11.5)
    return np.maximum(rotor, nacelle).sum()


def search(xy, angles, side):
    m, best = np.median(xy, 0), (-1.0, 0.0, None)
    for a in angles:
        f = np.array([np.sin(a), np.cos(a)])
        for du in np.arange(-3, 12, 1.0):
            for dv in side:
                c = m + du * f + dv * np.array([f[1], -f[0]])
                best = max(best, (explained(xy, a, c), a, c), key=lambda t: t[0])
    return best


def fit(xy):
    """Azimut nacelle -> rotor, part expliquée, et ce que perd le même gabarit retourné."""
    grid = np.radians(np.arange(0, 360, 3))
    _, a, c = search(xy, grid, (-2, -1, 0, 1, 2))
    start = np.array([a, *c])
    simplex = start + np.array([[0, 0, 0], [0.05, 0, 0], [0, 0.7, 0], [0, 0, 0.7]])
    r = minimize(lambda p: -explained(xy, p[0], p[1:]), start, method="Nelder-Mead", options=dict(initial_simplex=simplex, xatol=1e-3, fatol=1e-3))
    back = [b for b in grid if np.cos(b - r.x[0]) < -np.cos(np.radians(30))]
    other = search(xy, back, (0,))[0]
    return dict(azimut=round(np.degrees(r.x[0]) % 360, 1), part=round(-r.fun / len(xy), 2), marge=round((-r.fun - other) / len(xy), 2))


def near(path):
    """Points laser autour de chaque machine : {(premier jour, dernier jour, machine): [x, y, z, heure]}."""
    import laspy

    out, spots = defaultdict(list), np.array(list(MACHINES.values()))
    lo, hi = spots.min(0) - 60, spots.max(0) + 60
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            days = re.search(r"_(20\d{6})_(20\d{6})", name)
            if not name.endswith(".laz") or not days:
                continue
            with laspy.open(io.BytesIO(z.read(name))) as src:
                if (src.header.maxs[:2] < lo).any() or (src.header.mins[:2] > hi).any():
                    continue
                timed = "gps_time" in src.header.point_format.dimension_names
                for p in src.chunk_iterator(3_000_000):
                    X = np.c_[p.x, p.y, p.z, p.gps_time if timed else np.zeros(len(p.x))]
                    for j, c in enumerate(spots):
                        k = np.hypot(*(X[:, :2] - c).T) < 40
                        if k.any():
                            out[days[1], days[2], j].append(X[k])
    return {k: np.concatenate(v) for k, v in out.items()}


def passes(X):
    """Points hauts, un lot par passage de l'avion."""
    h = X[:, 2] - np.percentile(X[:, 2], GROUND)
    q = X[(h > LOW) & (h < HIGH)]
    q = q[np.argsort(q[:, 3], kind="stable")]
    return [w for w in np.split(q, np.where(np.diff(q[:, 3]) > 10)[0] + 1) if len(w) >= 25]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("archives", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for path in a.archives:
        for (d1, d2, j), X in sorted(near(path).items()):
            for w in passes(X):
                rows.append(dict(debut=d1, fin=d2, machine=j, heure_s=round(w[:, 3].mean(), 1), points=len(w), **fit(w[:, :2])))
                print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(a.out, index=False)


if __name__ == "__main__":
    main()
