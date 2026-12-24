"""Nord des nacelles par les sillages, sans image : La Haute Borne (4 Senvion MM82, 2013-2018).

Quand le vent aligne deux machines, la seconde perd de la puissance. Un modèle de sillage gaussien (Bastankhah et
Porté-Agel, 2014) prédit la direction de chaque creux à partir des seules coordonnées ; le décalage de la nacelle est
celui qui superpose les creux mesurés aux creux prédits, sur les trois voisines à la fois et tout le tour d'horizon.
Les effets lents du relief sont absorbés par trois harmoniques par paire.

--build rassemble les CSV du dépôt public travisdesell/exact (données ouvertes Engie) ; l'heure écrite y est de l'UTC.
"""
import argparse
import glob
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from pyproj import Geod

POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
COLS = ["Wind_turbine_name", "Date_time", "P_avg", "Ws_avg", "Rs_avg", "Ya_avg", "Ya_min", "Ya_max", "Wa_avg", "Va_avg"]
# scène -> période de calage stable qui la contient (sauts mensuels repérés contre ERA5)
WINDOWS = {"SPOT.2014": ("2013-12-01", "2014-10-31"), "SPOT.2015": ("2015-07-15", "2015-11-20"),
           "SPOT.2016": ("2015-12-10", "2016-12-31"), "SPOT.2017": ("2017-01-01", "2018-01-12")}
D, CT, N, STEP = 82.0, 0.8, 90, 4
G = Geod(ellps="WGS84")


def read(p):
    return pd.read_csv(p, usecols=COLS)


def build(src, out):
    with ProcessPoolExecutor(4) as ex:
        d = pd.concat(ex.map(read, sorted(glob.glob(f"{src}/turbine_*.csv")), chunksize=8))
    d["t"] = pd.to_datetime(d.Date_time.str[:19])
    d.drop(columns="Date_time").drop_duplicates(["Wind_turbine_name", "t"]).sort_values(["Wind_turbine_name", "t"]).to_parquet(out)


def speed(theta, k=0.045):
    """Vitesse relative de chaque machine (somme quadratique des déficits) pour un vent venant de ``theta``."""
    ids, u = list(POS), {}
    for j in ids:
        q = np.zeros_like(theta, float)
        for i in ids:
            if i == j:
                continue
            az, _, dist = G.inv(*POS[j], *POS[i])  # de j vers i : le sillage de i atteint j si le vent vient de là
            a = np.radians(theta - az)
            x, y = dist * np.cos(a), dist * np.sin(a)
            s = k * np.maximum(x, 1) / D + 0.25
            q += np.where(x > 2 * D, ((1 - np.sqrt(np.maximum(0, 1 - CT / (8 * s ** 2)))) * np.exp(-0.5 * (y / (s * D)) ** 2)) ** 2, 0)
        u[j] = 1 - np.sqrt(q)
    return u


FINE = np.arange(0, 360, 0.5)
MODEL = {j: 3 * np.log(v) for j, v in speed(FINE).items()}
MODEL = {j: np.real(np.fft.ifft(np.fft.fft(v) * np.fft.fft(np.roll(np.exp(-0.5 * ((FINE - 180) / 4.0) ** 2), 360) / np.exp(-0.5 * ((FINE - 180) / 4.0) ** 2).sum())))
         for j, v in MODEL.items()}  # la direction fluctue de quelques degrés en 10 minutes
CENT = np.arange(N) * STEP + STEP / 2
HARM = np.column_stack([np.ones(N)] + [f(np.radians(h * CENT)) for h in (1, 2, 3) for f in (np.cos, np.sin)])
OFFS = np.arange(-60, 30.5, 0.5)


def misfit(y, w, i, js):
    """Somme des carrés résiduels pour chaque décalage de ``OFFS``."""
    out = np.zeros(len(OFFS))
    for j, yj, wj in zip(js, y, w):
        ok = wj > 0
        sw = np.sqrt(np.minimum(wj[ok], 60))
        diff = MODEL[j] - MODEL[i]
        for n, o in enumerate(OFFS):
            m = np.interp((CENT[ok] - o) % 360, FINE, diff, period=360)
            A = np.column_stack([HARM[ok], m]) * sw[:, None]
            b = yj[ok] * sw
            c = np.linalg.lstsq(A, b, rcond=None)[0]
            if c[-1] <= 0:  # un sillage ne peut pas augmenter la puissance
                c = np.r_[np.linalg.lstsq(A[:, :-1], b, rcond=None)[0], 0]
            out[n] += ((b - A @ c) ** 2).sum()
    return out


def job(a):
    path, scene, i, t0, t1 = a
    P = {k: g.set_index("t") for k, g in pd.read_parquet(path).groupby("Wind_turbine_name")}
    js = [j for j in POS if j != i]
    q = P[i][["Ya_avg", "Ya_min", "Ya_max", "Ws_avg", "P_avg"]]
    for j in js:
        q = q.join(P[j].P_avg.rename(j), how="inner")
    q = q[t0:t1]
    q = q[q.Ws_avg.between(4.5, 10.5) & (q.P_avg > 120) & (((q.Ya_max - q.Ya_min) % 360) < 15) & (q[js] > 0).all(axis=1)]
    b, day = ((q.Ya_avg % 360) // STEP).astype(int).values, q.index.normalize()
    L = np.log(q[js].div(q.P_avg, axis=0)).values
    U, inv = np.unique(day, return_inverse=True)
    rows = [np.flatnonzero(inv == k) for k in range(len(U))]

    def est(sel):
        y, w = np.zeros((3, N)), np.zeros((3, N))
        for s in range(N):
            v = L[sel[b[sel] == s]]
            if len(v) >= 5:
                y[:, s], w[:, s] = np.median(v, axis=0), len(v)
        return float(OFFS[misfit(y, w, i, js).argmin()])
    rng = np.random.default_rng(0)
    o = est(np.arange(len(q)))
    B = [est(np.concatenate([rows[k] for k in rng.choice(len(U), len(U))])) for _ in range(40)]
    return dict(scene=scene, turbine=i, debut=t0, fin=t1, enregistrements=len(q), decalage=o, incertitude=round(1.4826 * float(np.median(np.abs(np.array(B) - np.median(B)))), 1),
                p5=float(np.percentile(B, 5)), p95=float(np.percentile(B, 95)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build")
    ap.add_argument("--scada", required=True, help="table parquet")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.build:
        build(a.build, a.scada)
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(job, [(a.scada, s, i, *w) for s, w in WINDOWS.items() for i in POS]))
    print(pd.DataFrame(R).to_string(index=False))
    json.dump(R, open(a.out, "w"), indent=1, ensure_ascii=False)
