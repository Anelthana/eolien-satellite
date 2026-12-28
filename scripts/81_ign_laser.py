"""Contre-mesure au laser de l'IGN (LiDAR HD) : comment étaient tournées les machines d'un parc à l'instant du survol, sans image et sans réseau (docs/protocole_france.md).

    python scripts/81_ign_laser.py lire --parcs 1141_1 248_1 855_1 --work laser_ign      # points autour de chaque machine, lus à distance -> laser_ign/pts
    python scripts/81_ign_laser.py juger --work laser_ign --suspectes 1141_1:2 248_1:6 855_1:0      # -> results/france_laser.csv et .json

Parcs et numéros de machines : results/france_machines.csv (74_france.py). Mesure de la direction : 49_laser_us_exam.py, sans aucun réglage.
"""
import argparse
import datetime as dt
import importlib.util
import json
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
WFS, AGENT = "https://data.geopf.fr/wfs/ows", {"User-Agent": "eolien-research/1.0"}
NEAR = 100.0  # points gardés autour d'une machine (m)


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tiles(lon, lat):
    """Dalles de points qui touchent les alentours d'une machine : (adresse, jours de vol annoncés)."""
    a, b = 0.0014, 0.0009
    q = dict(SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature", TYPENAMES="IGNF_LIDAR-HD_METADONNEE:metadata", OUTPUTFORMAT="application/json", COUNT=20, SRSNAME="EPSG:4326",
             BBOX=f"{lat - b},{lon - a},{lat + b},{lon + a},urn:ogc:def:crs:EPSG::4326")
    with urllib.request.urlopen(urllib.request.Request(f"{WFS}?{urllib.parse.urlencode(q)}", headers=AGENT), timeout=60) as r:
        return sorted({f["properties"]["url_npl"] for f in json.load(r)["features"] if f["properties"].get("url_npl")})


def one(job):
    """Points d'une machine : plus de 15 m du sol, plus près d'elle que de toute autre, au nord vrai ; un fichier par jour de vol."""
    from pyproj import Transformer
    folder, w, others = job
    to = Transformer.from_crs(4326, 2154, always_xy=True)
    x, y = to.transform(w["lon"], w["lat"])
    urls = tiles(w["lon"], w["lat"])
    P = sibling("59_laser_points").lire_dalles(SimpleNamespace(x=x, y=y, fichiers=" ".join(urls)), 2154, "")
    far = np.hypot(P[:, 0], P[:, 1])
    if (far < 15).sum() < 5:
        return w["parc"], w["m"], len(P), []
    xn, yn = to.transform(w["lon"], w["lat"] + 1e-3)
    t = np.arctan2(xn - x, yn - y)
    turn, ground = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]]), np.percentile(P[far < 15][:, 2], 5)
    Q = np.c_[P[:, :2] @ turn, P[:, 2:4]][(P[:, 2] - ground > 15) & (far < NEAR)]
    ox, oy = to.transform(others[:, 0], others[:, 1])
    for v in np.c_[ox - x, oy - y] @ turn:
        if 60 < np.hypot(*v) < 3 * NEAR:
            Q = Q[np.hypot(Q[:, 0], Q[:, 1]) < np.hypot(*(Q[:, :2] - v).T)]
    day, seen = np.floor((Q[:, 3] + 1e9 - 18) / 86400), []
    for d in np.unique(day):
        q, date = Q[day == d], str((dt.datetime(1980, 1, 6) + dt.timedelta(days=float(d))).date())
        if len(q) >= 25 and q[0, 3] > 1e7:
            q = q if len(q) <= 20000 else q[np.random.default_rng(0).choice(len(q), 20000, replace=False)]
            np.save(Path(folder) / "pts" / f"{w['parc']}-{w['m']}-{date}.npy", np.r_[[[ground, 0, 0, sibling("48_laser_us_data").gps0(date)]], q])
            seen.append(date)
    return w["parc"], w["m"], len(P), seen


def lire(a):
    (a.work / "pts").mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(ROOT / "results" / "france_machines.csv", dtype=dict(parc=str))
    others = pd.read_csv(ROOT / "data" / "ign_turbines.csv")[["lon", "lat"]].to_numpy()
    jobs = [(str(a.work), w, others[np.abs(others - [w["lon"], w["lat"]]).max(1) < 0.01]) for w in d[d.parc.isin(a.parcs)][["parc", "m", "lon", "lat"]].to_dict("records")]
    with ProcessPoolExecutor(a.processus, get_context("spawn")) as ex:
        for parc, m, n, days in ex.map(one, jobs):
            print(parc, "machine", m, n, "points,", "jours de vol :", " ".join(days) or "aucun", flush=True)


def passes(f):
    return sibling("49_laser_us_exam").passages(f, tirages=8)


def juger(a):
    """Écart de chaque machine à la médiane des autres machines du parc mesurées le même jour, à une heure près."""
    laser = sibling("49_laser_us_exam")
    with ProcessPoolExecutor(a.processus) as ex:
        L = [r for q in ex.map(passes, sorted((a.work / "pts").glob("*.npy"))) for r in q]
    d = pd.DataFrame(L)
    d[["parc", "m", "jour"]] = d.id.str.split("-", n=2, expand=True)
    d = laser.valables(d.assign(m=d.m.astype(int)))
    rows = []
    for r in d.itertuples():
        near = d[(d.parc == r.parc) & (d.jour == r.jour) & (d.m != r.m) & ((d.utc - r.utc).abs() <= 1)]
        gaps = near.assign(e=diff(near.azimut, r.azimut)).groupby("m").e.median()
        rows.append(dict(parc=r.parc, m=r.m, jour=r.jour, utc=r.utc, azimut=r.azimut, part=r.part, jeu=r.jeu, points=r.points, voisines=len(gaps), ecart=round(-float(np.median(gaps)), 1) if len(gaps) >= 3 else None))
    t = pd.DataFrame(rows).sort_values(["parc", "m", "jour", "utc"])
    t.to_csv(ROOT / "results" / "france_laser.csv", index=False)
    day = t.dropna(subset="ecart").groupby(["parc", "m", "jour"]).ecart.median().reset_index()
    named = {(p, int(m)) for p, m in (q.split(":") for q in a.suspectes)}
    is_one = np.array([(p, m) in named for p, m in zip(day.parc, day.m, strict=True)])
    out = dict(suspectes=[dict(parc=p, machine=m, jours={q.jour: q.ecart for q in day[(day.parc == p) & (day.m == m)].itertuples()}, moyenne=round(float(day[(day.parc == p) & (day.m == m)].ecart.mean()), 1)
                               if ((day.parc == p) & (day.m == m)).any() else None) for p, m in sorted(named)],
               autres=dict(machines=int((~is_one).sum()), a_plus_de_7=int((day[~is_one].ecart.abs() >= 7).sum()), ecart_median=round(float(day[~is_one].ecart.abs().median()), 1)))
    (ROOT / "results" / "france_laser.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "juger"])
    ap.add_argument("--parcs", nargs="+", default=[])
    ap.add_argument("--suspectes", nargs="+", default=[], help="parc:machine")
    ap.add_argument("--work", type=Path, default=Path("laser_ign"))
    ap.add_argument("--processus", type=int, default=4)
    A = ap.parse_args()
    dict(lire=lire, juger=juger)[A.etape](A)
