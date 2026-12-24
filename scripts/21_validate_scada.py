"""Validation sur capteurs : azimut lu dans l'image contre position de nacelle SCADA.

Parc de La Haute Borne (4 Senvion MM82). SCADA Engie 2014-2015 (archive OpenOA, Zenodo 18424146),
images IGN (Géoplateforme). Deux étapes séparées pour que les lectures soient figées avant
l'ouverture des mesures : --predict puis --compare.
"""
import argparse
import json
import math
from datetime import datetime, timedelta, timezone

import cv2
import numpy as np
import pandas as pd
from pyproj import Transformer

from eolien.engine import MODELS, Engine
from eolien.pipeline import grid_to_true
from eolien.sun import sun

POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
# prise, fichier, pas (m), date ou instant UTC, ombre mesurée (est, nord) en m du pied vers le moyeu projeté
SHOTS = [("SPOT6 1,5 m", "SPOT.2014", 0.5, "2014-07-02T10:18:17", {}),
         ("SPOT6 1,5 m", "SPOT.2015", 0.5, "2015-08-22T10:16:13", {}),
         ("avion 0,2 m", "rvb2014", 0.2, "2014-09-26", dict(R80711=(-41.3, 94.4), R80790=(-42.5, 89.4))),
         ("avion 0,2 m", "rvb2014", 0.2, "2014-06-21", dict(R80721=(68.8, 27.5), R80736=(70.0, 28.8)))]


def shadow_time(day, lon, lat, shadow, conv):
    """Heure UTC à laquelle le soleil est à l'opposé de l'ombre, et hauteur prédite pour contrôle."""
    want = (math.degrees(math.atan2(*shadow)) + 180 + conv) % 360
    d0 = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    T = [d0 + timedelta(minutes=m) for m in range(5 * 60, 19 * 60)]
    t = min(T, key=lambda t: abs((sun(t, lon, lat)[0] - want + 180) % 360 - 180))
    return t, sun(t, lon, lat)[1]


def predict(a):
    e, R = Engine(a.models or MODELS, threads=a.threads), []
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    for kind, name, g, when, sh in SHOTS:
        for tid in (sh or POS):
            lon, lat = POS[tid]
            im, conv = cv2.imread(f"{a.chips}/{name}_{tid}.png"), -grid_to_true(tr, lon, lat)  # nord vrai = grille + convergence
            r = e.predict([im], g)
            row = dict(prise=kind, image=name, turbine=tid, pas_m=g, azimut_lu=round(float((r["yaw"][0] + conv) % 360), 1),
                       confiance=round(float(r["conf"][0]), 3), presence=round(float(r["presence"][0]), 3))
            if sh:
                t, el = shadow_time(when, lon, lat, sh[tid], conv)
                row |= dict(utc=t.strftime("%Y-%m-%dT%H:%M:%S"), heure="ombre", hauteur_soleil=round(el, 1),
                            hauteur_ombre=round(math.degrees(math.atan2(80, math.hypot(*sh[tid]))), 1))
            else:
                row |= dict(utc=when, heure="métadonnées")
            R.append(row)
    d = pd.DataFrame(R)
    d["accepte"] = ((d.presence >= 0.5) | ((d.presence >= 0.2) & (d.confiance >= 0.9))) & (d.confiance >= 0.6)
    d.to_csv(a.out, index=False)
    print(d.to_string(index=False))


def cdiff(a, b):
    return (np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180


def clock_check(S, E):
    """Retard (min) qui aligne le mieux le vent SCADA sur ERA5, par saison, en suivant le suffixe horaire du fichier."""
    s = S.reset_index(drop=True).assign(t=lambda d: pd.to_datetime(d.Date_time, utc=True).dt.tz_localize(None)).groupby("t").Ws_avg.mean()
    e, out = E.ws_100m.resample("10min").interpolate(), {}
    for n, a, b in (("hiver 2014", "2014-01-05", "2014-03-25"), ("été 2014", "2014-05-01", "2014-09-30"),
                    ("hiver 2015", "2014-11-05", "2015-03-20"), ("été 2015", "2015-05-01", "2015-09-30")):
        w = s[a:b]
        out[n] = max(range(-240, 241, 10), key=lambda m: w.corr(e.reindex(w.index + pd.Timedelta(minutes=m)).set_axis(w.index)))
    return out


def compare(a):
    """Écart aux nacelles : brut, puis après correction du décalage de nord estimé sur ERA5."""
    L = pd.read_csv(a.readings, parse_dates=["utc"])
    S = pd.read_csv(f"{a.scada}/la-haute-borne-data-2014-2015.csv")
    # L'heure écrite est déjà en UTC : le suffixe +01:00/+02:00 du fichier est faux (voir clock_check).
    S["t"] = pd.to_datetime(S.Date_time.str[:19])
    S = S.drop_duplicates(["t", "Wind_turbine_name"]).set_index("t").sort_index()
    E = pd.read_csv(f"{a.scada}/era5_wind_la_haute_borne.csv", parse_dates=["datetime"]).drop_duplicates("datetime").set_index("datetime")
    E = E["2013-12":"2016-01"]
    E["dir"] = np.degrees(np.arctan2(-E.u_100, -E.v_100)) % 360
    print("retard du suffixe horaire sur ERA5 (min) :", clock_check(S, E))
    R = []
    for r in L.itertuples():
        s = S[S.Wind_turbine_name == r.turbine]
        t0 = r.utc.floor("10min")
        c, n = s.loc[t0], s.loc[t0 + pd.Timedelta("10min")]
        w = s[r.utc - pd.Timedelta("45D"):r.utc + pd.Timedelta("45D")]
        w = w[w.index.isin(E.index) & (w.P_avg > 100) & w.Ya_avg.notna()]
        x = E.loc[w.index]
        k = (x.ws_100m > 6).values
        off = float(np.median(cdiff(w.Ya_avg[k], x.dir[k])))
        h = E.loc[r.utc.round("h")]
        R.append(dict(prise=r.prise, utc=r.utc, turbine=r.turbine, accepte=r.accepte, confiance=r.confiance, lu=r.azimut_lu,
                      nacelle=round(c.Ya_avg, 1), nacelle_suivante=round(n.Ya_avg, 1), decalage_nord=round(off, 1), n_nord=int(k.sum()),
                      ecart_brut=round(float(cdiff(r.azimut_lu, c.Ya_avg)), 1), ecart_suivant=round(float(cdiff(r.azimut_lu, n.Ya_avg)), 1),
                      ecart_corrige=round(float(cdiff(r.azimut_lu, c.Ya_avg - off)), 1), vent_ms=round(c.Ws_avg, 1), puissance_kw=round(c.P_avg),
                      era5=round(h.dir), era5_ms=round(h.ws_100m, 1)))
    d = pd.DataFrame(R)
    d.to_csv(a.out, index=False)
    print(d.drop(columns=["prise"]).to_string(index=False))
    for nom, g in (("toutes", d), ("acceptées", d[d.accepte])):
        for c in ("ecart_brut", "ecart_suivant", "ecart_corrige"):
            e = g[c].abs()
            print(f"{nom:10s} n={len(g)} {c:14s} médiane {e.median():.1f}  moyenne {e.mean():.1f}  max {e.max():.1f}  <=10° {np.mean(e <= 10):.0%}  inversions {np.sum(e > 90)}")


ap = argparse.ArgumentParser()
ap.add_argument("--compare", action="store_true")
ap.add_argument("--readings", default="results/scada_lectures.csv")
ap.add_argument("--scada", help="dossier des CSV de la_haute_borne.zip")
ap.add_argument("--predict", action="store_true")
ap.add_argument("--chips")
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--models", help="dossier des réseaux (défaut : ceux du paquet)")
ap.add_argument("--out", required=True)
if __name__ == "__main__":
    a = ap.parse_args()
    (compare if a.compare else predict)(a)
