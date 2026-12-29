"""Kelmarsh au laser, face aux capteurs de nacelle : le témoin du critère 61 (docs/protocole_solutions.md, essai 30).

    pip install laspy lazrs pandas pyproj rasterio scipy
    python scripts/102_british_laser.py lire --work DOSSIER                    # 180 Mo (Environment Agency) -> results/kelmarsh_laser.csv
    python scripts/102_british_laser.py comparer --capteurs DOSSIER            # capteurs de scripts/101_farm_sensors.py telecharger -> colonnes nacelle et ecart

Laser : National LIDAR Programme, 30 novembre 2018, © Environment Agency, Open Government Licence v3. Lecture, filtres et refus des essais laser précédents.
À Penmanshiel, le seul laser public (Écosse, phase 3, dalles NT8067 à NT8268) a été volé du 16 au 23 mai 2016, avant le premier relevé des capteurs (2 juin 2016).
"""
import argparse
import importlib
import sys
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/kelmarsh_laser.csv"
URL = "https://environment.data.gov.uk/tiles/collections/survey/national_lidar_programme_point_cloud/2018/1/SP7075"
SOURCE, EPSG = "Kelmarsh 2018", 27700


def tools(name):
    sys.path.insert(0, str(Path(__file__).parent))
    return importlib.import_module(name)


def lire(work):
    import laspy
    from pyproj import Transformer
    points, exam = tools("59_laser_points"), tools("49_laser_us_exam")
    points.COTE, points.SOURCES[SOURCE] = 2 * points.NEAR, (SOURCE, EPSG)
    for q in ("pts", "ph"):
        (work / q).mkdir(parents=True, exist_ok=True)
    pack = work / "SP7075.zip"
    if not pack.exists():
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
            pack.write_bytes(r.read())
    with zipfile.ZipFile(pack) as z:
        name = next(n for n in z.namelist() if n.endswith(".laz"))
        z.extract(name, work)
    m = pd.read_csv(ROOT / "data/parcs_britanniques.csv")
    m = m[m.parc == "Kelmarsh"]
    m["x"], m["y"] = Transformer.from_crs(4326, EPSG, always_xy=True).transform(m.lon, m.lat)
    q = laspy.read(work / name)
    cloud, xy, rows = np.c_[q.x, q.y, q.z, q.gps_time], m[["x", "y"]].to_numpy(), []
    for w in m.itertuples():
        c = cloud[(np.abs(cloud[:, 0] - w.x) < points.NEAR) & (np.abs(cloud[:, 1] - w.y) < points.NEAR)] - [w.x, w.y, 0, 0]
        c = np.c_[c, np.zeros((len(c), 3))]
        near, v = np.hypot(c[:, 0], c[:, 1]), xy - [w.x, w.y]
        far = np.hypot(*v.T)
        c = c[(near < 15) | (c[:, 2] > np.percentile(c[near < 15][:, 2], 5) + 15)]
        o = SimpleNamespace(id=w.id, lon=w.lon, lat=w.lat, x=w.x, y=w.y, source=SOURCE, case="", fichiers="")
        for k in points.couples(work, o, v[(far > 8) & (far < 2 * points.NEAR)], c):
            rows += [dict(turbine=w.id, jour=k["jour"], utc=r["utc"], laser=round(float(r["azimut"]), 1), points=r["points"], part=round(float(r["part"]), 2), marge=round(float(r["marge"]), 2), jeu=r.get("jeu")) for r in exam.passages(work / "pts" / f"{k['id']}.npy", tirages=8)]
    pd.DataFrame(rows).to_csv(OUT, index=False)


def comparer(folder):
    s, t = tools("101_farm_sensors"), pd.read_csv(OUT)
    day = pd.Timestamp(t.jour[0])
    n = s._north((folder, "Kelmarsh", day)).set_index("turbine").decalage
    d = s.load(folder, "Kelmarsh", day, 2).set_index(["id", "t"]).sort_index()
    now = [d.loc[(r.turbine, (pd.Timestamp(r.jour) + pd.Timedelta(hours=r.utc)).floor("10min"))] for r in t.itertuples()]
    t["nacelle"] = [round(float(q.nac - n[i]) % 360, 1) for q, i in zip(now, t.turbine)]
    t["rotation"] = [round(float(q.tour), 1) for q in now]
    t["ecart"] = np.round(s.cd(t.laser, t.nacelle), 1)
    t["sure"] = (t.part >= 0.6) & (t.marge >= 0.1) & (t.jeu <= 4) & (t.rotation <= 20)  # règle des essais laser
    t.to_csv(OUT, index=False)
    print(t.to_string(index=False))
    print("médiane par machine :", round(float(t[t.sure].groupby("turbine").ecart.median().median()), 1), "sur", t[t.sure].turbine.nunique(), "machines")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "comparer"])
    ap.add_argument("--work", type=Path)
    ap.add_argument("--capteurs", type=Path)
    a = ap.parse_args()
    lire(a.work) if a.etape == "lire" else comparer(a.capteurs)
