"""Quelles éoliennes sont à l'arrêt ? La règle des essais 34 et 37, sur vos propres résultats (docs/exploitation.md).

    eolien run scene.tif --positions parc.csv --out resultats --acquired 2024-03-07T10:32:00Z
    python scripts/113_find_stopped.py resultats/*.csv --out arretees.csv

Le vent vient des colonnes de « eolien run » si elles sont remplies, sinon d'ERA5 par Open-Meteo : gratuit, sans clé, et seules la position arrondie et
la date sont envoyées. Une machine signalée n'est pas face au vent ; ni la cause ni la durée ne se lisent sur une image.
"""
import argparse
import csv
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np

from eolien.fusion import diff
from eolien.sun import parse_time
from eolien.tables import number, read_table

CONF, WIND, OFF, NEXT, OTHERS, NEAR, TIME = 0.8, 5.0, 60.0, 45.0, 3, 20.0, 3600.0  # règle de l'essai 34 ; voisines : km et secondes, comme l'essai 37
NEEDED = ("id", "lon", "lat", "status", "yaw_image_deg", "confidence", "acquired")
FIELDS = ["id", "lon", "lat", "acquired", "yaw_deg", "wind_from_deg", "wind_speed_ms", "off_wind_deg", "neighbours", "off_neighbours_deg", "verdict"]


def era5(lat, lon, when, seen={}):  # noqa: B006 - une réponse par maille et par jour
    """(vitesse m/s, direction d'où vient le vent) à 100 m, entre les deux heures qui encadrent la photo."""
    key = (round(lat * 4) / 4, round(lon * 4) / 4, f"{when:%Y-%m-%d}")
    if key not in seen:
        url = f"https://archive-api.open-meteo.com/v1/archive?latitude={key[0]}&longitude={key[1]}&start_date={key[2]}&end_date={key[2]}&hourly=wind_speed_100m,wind_direction_100m&wind_speed_unit=ms&models=era5"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
            h = json.load(r)["hourly"]
        if None in h["wind_speed_100m"]:
            raise ValueError(f"vent ERA5 absent le {key[2]} : il paraît avec quelques jours de retard ; donnez --wind-from et --wind-speed à « eolien run »")
        seen[key] = np.array(h["wind_speed_100m"]) * np.exp(1j * np.radians(h["wind_direction_100m"]))
    t = when.hour + when.minute / 60
    k = min(int(t), 22)
    z = (1 - t + k) * seen[key][k] + (t - k) * seen[key][k + 1]
    return float(abs(z)), float(np.degrees(np.angle(z)) % 360)


def load(files):
    """Lectures acceptées. La direction est celle de l'image seule : le parc ne doit pas avoir retourné une machine qui lui tourne le dos."""
    out = []
    for f in files:
        names, rows = read_table(f)
        if lost := [k for k in NEEDED if k not in names]:
            raise ValueError(f"{f} : ce n'est pas un CSV écrit par « eolien run » (colonne absente : {', '.join(lost)})")
        for _, r in rows:
            if r["status"] != "ok":
                continue
            if not r["acquired"]:
                raise ValueError(f"{f} : heure de prise absente ; relancez « eolien run » avec --acquired")
            own = r.get("wind_from_deg") and r.get("wind_speed_ms")
            out.append(dict(id=r["id"], lon=number(r["lon"]), lat=number(r["lat"]), when=parse_time(r["acquired"]), acquired=r["acquired"], yaw_deg=number(r["yaw_image_deg"]), confidence=number(r["confidence"]),
                            wind=(number(r["wind_speed_ms"]), number(r["wind_from_deg"])) if own else None))
    return out


def find(rows, wind=era5):
    """(machines jugées, alertes). Verdicts : « à l'arrêt » (de travers du vent et des voisines), « à vérifier » (vent du modèle seul), « vent douteux » (tournée comme ses voisines)."""
    yaw, t = np.array([r["yaw_deg"] for r in rows]), np.array([r["when"].timestamp() for r in rows])
    lon, lat = np.array([r["lon"] for r in rows]), np.array([r["lat"] for r in rows])
    judged, out = 0, []
    for i, r in enumerate(rows):
        if r["confidence"] < CONF:
            continue
        speed, origin = r["wind"] or wind(r["lat"], r["lon"], r["when"])
        if speed < WIND:
            continue
        judged += 1
        if abs(off := float(diff(yaw[i], origin))) < OFF:
            continue
        far = np.hypot((lon - lon[i]) * math.cos(math.radians(lat[i])), lat - lat[i]) * 111
        v = yaw[(far <= NEAR) & (far > 0.02) & (np.abs(t - t[i]) <= TIME)]
        gap = float(diff(yaw[i], v[0] + np.median(diff(v, v[0])))) if len(v) >= OTHERS else None
        same = len(v) >= 2 and (np.abs(diff(v, yaw[i])) < NEXT).sum() > max(1, len(v) / 2)
        out.append(dict(id=r["id"], lon=r["lon"], lat=r["lat"], acquired=r["acquired"], yaw_deg=round(r["yaw_deg"], 1), wind_from_deg=round(origin), wind_speed_ms=round(speed, 1), off_wind_deg=round(off), neighbours=len(v),
                        off_neighbours_deg="" if gap is None else round(gap), verdict="vent douteux" if same else "à l'arrêt" if gap is not None and abs(gap) >= NEXT else "à vérifier"))
    return judged, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", nargs="+", type=Path, help="CSV écrits par « eolien run »")
    ap.add_argument("--out", type=Path, default=Path("arretees.csv"))
    a = ap.parse_args()
    try:
        read = load(a.results)
        judged, rows = find(read)
    except (OSError, ValueError) as e:
        sys.exit(str(e))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{judged} jugées sur {len(read)} lectures acceptées ; les autres : lecture moins nette, ou vent sous {WIND:.0f} m/s")
    for v in ("à l'arrêt", "à vérifier", "vent douteux"):
        print(f"  {v} : {sum(r['verdict'] == v for r in rows)}")


if __name__ == "__main__":
    main()
