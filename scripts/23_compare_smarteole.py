"""Azimuts lus sur SPOT 7 (25 avril 2020, ~10:27 UTC) contre nacelles SMARTEOLE à la minute.

Le nord des nacelles a été corrigé par les auteurs du jeu (Zenodo 7342466). --clock vérifie d'abord
que l'horodatage est en UTC en alignant le vent mesuré sur ERA5.
"""
import argparse
import concurrent.futures as cf
import json

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--scada", required=True)
ap.add_argument("--readings", default="results/scada_smarteole_lectures.csv")
ap.add_argument("--when", default="2020-04-25T10:27")
ap.add_argument("--clock", action="store_true")
ap.add_argument("--out", required=True)
a = ap.parse_args()
N = range(1, 8)
S = pd.read_csv(a.scada, usecols=["time"] + [f"{v}_{i}_avg" for v in ("nacelle_position", "wind_speed") for i in N], parse_dates=["time"])
S = S.set_index("time").sort_index()


def cdiff(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


def heading(t, half):
    q = S[t - pd.Timedelta(minutes=half):t + pd.Timedelta(minutes=half)]
    return np.array([np.degrees(np.angle(np.nanmean(np.exp(1j * np.radians(q[f"nacelle_position_{i}_avg"]))))) % 360 for i in N]), q


out = {}
if a.clock:
    from eolien import era5
    g = era5.open_store()
    w = S[[f"wind_speed_{i}_avg" for i in N]].mean(axis=1).resample("10min").mean()
    # les quatre journées complètes où le vent varie le plus
    day = w.groupby(w.index.date).agg(["std", "count"])
    D = day[day["count"] > 135].nlargest(4, "std").index
    T = [pd.Timestamp(d) + pd.Timedelta(hours=h) for d in D for h in range(24)]
    with cf.ThreadPoolExecutor(12) as ex:
        E = pd.Series([x[0] for x in ex.map(lambda t: era5.wind_100m(g, 49.84, 2.80, t.to_datetime64()), T)], index=T)
    C = {m: float(np.mean([E[str(d)].corr(w.rolling(6, center=True).mean().reindex(E[str(d)].index - pd.Timedelta(minutes=m)).set_axis(E[str(d)].index)) for d in D]))
         for m in range(-180, 181, 20)}
    out["horloge"] = dict(jours=[str(d) for d in D], retard_min=max(C, key=C.get), correlations={k: round(v, 3) for k, v in C.items()})
    print("horloge :", out["horloge"])
L, t = pd.read_csv(a.readings), pd.Timestamp(a.when)
m, q = heading(t, 1)
L["nacelle"] = m.round(1)
L["ecart"] = cdiff(L.azimut_lu, m).round(1)
L["nacelle_mobile_20min"] = [round(float(np.ptp(cdiff(heading(t, 10)[1][f"nacelle_position_{i}_avg"].dropna(), m[i - 1]))), 1) for i in N]
print(L.drop(columns=["convergence"]).to_string(index=False))
for n, k in (("toutes", L.index), ("acceptées", L.index[L.accepte]), ("sans SMV1", L.index[L.turbine != "SMV1"])):
    e = L.ecart[k].abs()
    out[n] = dict(n=len(e), mediane=round(float(e.median()), 1), moyenne=round(float(e.mean()), 1), max=round(float(e.max()), 1), sous_10=int((e <= 10).sum()), biais=round(float(np.median(L.ecart[k])), 1))
    print(n, out[n])
out["sensibilite_heure"] = {f"{k:+d} min": round(float(np.median(np.abs(cdiff(L.azimut_lu, heading(t + pd.Timedelta(minutes=k), 1)[0])[1:]))), 1) for k in (-20, -10, -5, 0, 5, 10, 20, -120, 120)}
print("médiane sans SMV1 selon l'heure :", out["sensibilite_heure"])
L.to_csv(a.out.replace(".json", ".csv"), index=False)
json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
