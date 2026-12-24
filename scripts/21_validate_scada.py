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

from eolien.engine import Engine
from eolien.pipeline import grid_to_true

POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
# prise, fichier, pas (m), date ou instant UTC, ombre mesurée (est, nord) en m du pied vers le moyeu projeté
SHOTS = [("SPOT6 1,5 m", "SPOT.2014", 0.5, "2014-07-02T10:18:17", {}),
         ("SPOT6 1,5 m", "SPOT.2015", 0.5, "2015-08-22T10:16:13", {}),
         ("avion 0,2 m", "rvb2014", 0.2, "2014-09-26", dict(R80711=(-41.3, 94.4), R80790=(-42.5, 89.4))),
         ("avion 0,2 m", "rvb2014", 0.2, "2014-06-21", dict(R80721=(68.8, 27.5), R80736=(70.0, 28.8)))]


def sun(t, lon, lat):
    """Azimut et hauteur du soleil (degrés), formules de l'Astronomical Almanac, ~0,01°."""
    n = (t - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400
    g, L = math.radians(357.528 + 0.9856003 * n), 280.460 + 0.9856474 * n
    lam = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
    eps = math.radians(23.439 - 4e-7 * n)
    ra, dec = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam)), math.asin(math.sin(eps) * math.sin(lam))
    h = math.radians((18.697374558 + 24.06570982441908 * n) * 15 + lon) - ra
    f = math.radians(lat)
    el = math.asin(math.sin(f) * math.sin(dec) + math.cos(f) * math.cos(dec) * math.cos(h))
    az = math.atan2(-math.sin(h), math.tan(dec) * math.cos(f) - math.sin(f) * math.cos(h))
    return math.degrees(az) % 360, math.degrees(el)


def shadow_time(day, lon, lat, shadow, conv):
    """Heure UTC à laquelle le soleil est à l'opposé de l'ombre, et hauteur prédite pour contrôle."""
    want = (math.degrees(math.atan2(*shadow)) + 180 + conv) % 360
    d0 = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    T = [d0 + timedelta(minutes=m) for m in range(5 * 60, 19 * 60)]
    t = min(T, key=lambda t: abs((sun(t, lon, lat)[0] - want + 180) % 360 - 180))
    return t, sun(t, lon, lat)[1]


def predict(a):
    e, R = Engine(threads=a.threads), []
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    for kind, name, g, when, sh in SHOTS:
        for tid in (sh or POS):
            lon, lat = POS[tid]
            im, conv = cv2.imread(f"{a.chips}/{name}_{tid}.png"), grid_to_true(tr, lon, lat)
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


ap = argparse.ArgumentParser()
ap.add_argument("--predict", action="store_true")
ap.add_argument("--chips")
ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--out", required=True)
if __name__ == "__main__":
    a = ap.parse_args()
    predict(a)
