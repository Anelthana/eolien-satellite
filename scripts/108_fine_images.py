"""Quelles images fines, déjà prises, tombent sur un parc à capteurs publics un jour où l'on pourrait vraiment juger la lecture ? (docs/solutions.md)

    pip install pandas pyarrow
    python scripts/108_fine_images.py prises                  # le catalogue public DINAMIS du CNES -> results/images_fines_prises.csv
    python scripts/108_fine_images.py juger --capteurs DOSSIER  # -> results/images_fines_capteurs.csv

DOSSIER : les mesures de Kelmarsh, Penmanshiel et Hill of Towie (kel_*.parquet, pen_*, towie_*, comme pour scripts/107) et borne_scada.parquet (La Haute Borne).
Ce script lit des fiches, pas des images : l'archive « Pléiades World Heritage » est réservée aux membres d'un organisme adhérent.
"""
import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
CATALOGUE = "https://catalogue-dinamis.data-terra.org/arlas-dinamis/arlas/explore/dinamis/_search"
FARMS = {"Penmanshiel": (55.9037, -2.2920, "pen"), "Kelmarsh": (52.4015, -0.9431, "kel"), "Hill of Towie": (57.5058, -3.0684, "towie"), "La Haute Borne": (48.4497, 5.5880, "")}
RUNNING, STILL, NEAR = 50, 10, pd.Timedelta("10min")  # kW ; la nacelle a bougé de tant de degrés au plus ; mesures à moins de tant de la prise


def cd(a, b):
    return (np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180


def prises():
    R = []
    for farm, (lat, lon, _) in FARMS.items():
        q = urllib.parse.urlencode([("f", f"_geometry_wkt:intersects:POINT({lon} {lat})"), ("size", 1000)])
        with urllib.request.urlopen(urllib.request.Request(f"{CATALOGUE}?{q}", headers={"User-Agent": "eolien-research/1.0"}), timeout=90) as r:
            hits = json.load(r)["hits"]
        for h in hits:
            m = h.get("data", h)["metadata"]
            o, name = m["ObservationContext"], (m["core"].get("identity") or {}).get("identifier") or ""
            sat = (o.get("processusUsed") or {}).get("platform") or ""
            if ":pwh:" in name or sat == "PLEIADES NEO":
                R.append(dict(parc=farm, utc=o["phenomenonTime"]["begin"][:16], satellite="Pléiades Neo" if "NEO" in sat else "Pléiades", incidence=o["eo"]["acquisition"].get("incidenceAngle"),
                              nuages=(o["eo"].get("opt") or {}).get("cloudCoverPercentage")))
    d = pd.DataFrame(R).drop_duplicates(["parc", "utc", "satellite"]).sort_values(["parc", "utc"]).round(1)
    d.to_csv(RESULTS / "images_fines_prises.csv", index=False)
    print(d.groupby(["parc", "satellite"]).size())


def sensors(folder, code):
    if code:
        return pd.concat([pd.read_parquet(f, columns=["t", "id", "p", "nac", "nmin", "nmax"]) for f in sorted(folder.glob(f"{code}_*.parquet"))])
    d = pd.read_parquet(folder / "borne_scada.parquet").rename(columns=dict(Wind_turbine_name="id", P_avg="p", Ya_avg="nac", Ya_min="nmin", Ya_max="nmax"))
    return d.assign(t=d.utc.dt.tz_localize(None))


def swept(g):
    """Arc balayé par la nacelle, passage au nord compris."""
    first = g.nac.iloc[0]
    x = np.concatenate([cd(g[c], first) for c in ("nac", "nmin", "nmax")])
    return x.max() - x.min()


def juger(folder):
    d, R = pd.read_csv(RESULTS / "images_fines_prises.csv", parse_dates=["utc"]), []
    for farm, group in d.groupby("parc"):
        s = sensors(folder, FARMS[farm][2]).dropna(subset=["nac", "nmin", "nmax", "p"])
        for r in group.itertuples():
            w = s[(s.t >= r.utc - NEAR) & (s.t <= r.utc + NEAR)]
            if len(w):
                q = pd.DataFrame([dict(p=g.p.mean(), arc=swept(g)) for _, g in w.groupby("id")])
                on = q.p > RUNNING
                R.append(dict(parc=farm, utc=r.utc.strftime("%Y-%m-%dT%H:%M"), satellite=r.satellite, incidence=r.incidence, nuages=r.nuages, mesurees=len(q), tournent=int(on.sum()), stables=int((on & (q.arc <= STILL)).sum())))
    e = pd.DataFrame(R)
    e.to_csv(RESULTS / "images_fines_capteurs.csv", index=False)
    print(e[(e.nuages <= 20) & (e.stables >= 3)].to_string(index=False))
    print(e[e.nuages <= 20].groupby("parc")[["tournent", "stables"]].agg(["size", "sum"]))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("etape", choices=["prises", "juger"])
    a.add_argument("--capteurs", type=Path)
    a = a.parse_args()
    prises() if a.etape == "prises" else juger(a.capteurs)
