"""Lectures figées contre nacelles de La Haute Borne, brutes puis recalées au nord (règle : docs/protocole_haute_borne.md)."""
import argparse
import json

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--scada", required=True, help="table parquet de scripts/33")
ap.add_argument("--era5", required=True, help="era5_wind_la_haute_borne.csv (OpenOA)")
ap.add_argument("--readings", default="results/scada_haute_borne_lectures_1.2.0.csv")
ap.add_argument("--north", default="results/scada_haute_borne_nord.json")
ap.add_argument("--out", required=True)
a = ap.parse_args()


def cd(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


def mean(v):
    return float(np.degrees(np.angle(np.exp(1j * np.radians(np.asarray(v, float))).mean())) % 360)


S = {k: g.set_index("t") for k, g in pd.read_parquet(a.scada).groupby("Wind_turbine_name")}
E = pd.read_csv(a.era5, parse_dates=["datetime"]).set_index("datetime")[["u_100", "v_100"]].resample("10min").interpolate(limit=6)
E["dir"], E["ws"] = np.degrees(np.arctan2(-E.u_100, -E.v_100)) % 360, np.hypot(E.u_100, E.v_100)
north = {(r["scene"], r["turbine"]): r for r in json.load(open(a.north))}
R = []
for r in pd.read_csv(a.readings).itertuples():
    t, g = pd.Timestamp(r.utc), S[r.turbine]
    q = g.loc[[t.floor("10min"), t.ceil("10min")]]
    w = g[t - pd.Timedelta("45D"):t + pd.Timedelta("45D")].join(E, how="inner")
    w = w[(w.ws > 6) & (w.P_avg > 50)]
    n, off, oe = mean(q.Ya_avg), north[r.scene, r.turbine]["decalage"], float(np.median(cd(w.Ya_avg, w.dir)))
    R.append(dict(scene=r.scene, turbine=r.turbine, statut=r.statut, lu=r.azimut_lu, nacelle_brute=round(n, 1), nord_sillages=off, nord_era5=round(oe, 1),
                  ecart_brut=round(float(cd(r.azimut_lu, n)), 1), ecart=round(float(cd(r.azimut_lu, n - off)), 1), ecart_era5=round(float(cd(r.azimut_lu, n - oe)), 1),
                  ecart_ombre=round(float(cd(r.azimut_ombre, n - off)), 1) if r.azimut_ombre == r.azimut_ombre else None,
                  rotation_10min=round(abs(float(cd(*q.Ya_avg.values))), 1), nacelle_min_max=round(float(((q.Ya_max - q.Ya_min) % 360).max()), 1),
                  vent_ms=round(float(q.Ws_avg.mean()), 1), puissance_kw=round(float(q.P_avg.mean()))))
d, out = pd.DataFrame(R), {}
print(d.to_string(index=False))
new = d.scene.isin(["SPOT.2016", "SPOT.2017"])
for n, m in (("neuves", new), ("2014-2015", ~new), ("toutes", new | ~new)):
    for c in ("ecart_brut", "ecart", "ecart_era5"):
        e = d[c][m].abs()
        out.setdefault(n, dict(lectures=int(m.sum())))[c] = dict(mediane=round(float(e.median()), 1), moyenne=round(float(e.mean()), 1), max=round(float(e.max()), 1),
                                                                 biais=round(float(d[c][m].median()), 1), inversions=int((e > 90).sum()), sous_10=int((e <= 10).sum()))
    print(n, out[n])
out["par_scene"] = {s: dict(mediane=float(g.ecart.abs().median()), biais=round(float(g.ecart.median()), 1), max=float(g.ecart.abs().max())) for s, g in d.groupby("scene")}
print(out["par_scene"])
d.to_csv(a.out, index=False)
json.dump(out, open(a.out.replace(".csv", ".json"), "w"), indent=1, ensure_ascii=False)
