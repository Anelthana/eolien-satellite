"""Troisième essai laser (docs/protocole_laser.md) : photos NAIP prises le jour d'un relevé laser USGS, et points autour des machines.

Le dossier --work contient eoliennes.csv (id, lon, lat, tags : éoliennes d'OpenStreetMap). Dans l'ordre :

python scripts/48_laser_us_data.py jours --work us       # jours de vol laser autour de chaque machine -> laser.csv
python scripts/48_laser_us_data.py photos --work us      # photos NAIP de ces jours-là -> couples.csv
python scripts/48_laser_us_data.py points --work us --projet CA_SierraNevada_10_2022 --jour 2022-07-02
python scripts/48_laser_us_data.py vignettes --work us   # 300 m de photo autour de chaque machine
"""

import argparse
import datetime as dt
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import laspy
import numpy as np
import pandas as pd
import requests
from pyproj import Transformer
from scipy.spatial import cKDTree

EPT = "https://s3-us-west-2.amazonaws.com/usgs-lidar-public/"
STAC = "https://planetarycomputer.microsoft.com/api/"
NEAR = 70  # rayon gardé autour d'une machine (m)
web = requests.Session()


def get(url, **k):
    for i in range(4):
        try:
            r = web.request("POST" if "json" in k else "GET", url, timeout=40, **k)
            if r.status_code in (200, 403, 404):
                return r if r.status_code == 200 else None
        except requests.RequestException:
            pass
        time.sleep(2 * i)
    raise RuntimeError(url)


def gps0(day):
    """Début du jour (UTC) en temps GPS ajusté, celui des fichiers laser."""
    return (dt.datetime.fromisoformat(day) - dt.datetime(1980, 1, 6)).total_seconds() - 1e9 + 18


def mercator(t):
    return np.c_[Transformer.from_crs(4326, 3857, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())]


def releves():
    names, tok = [], {}
    while True:
        r = get(EPT, params={"list-type": 2, "delimiter": "/", **tok}).text
        names += re.findall(r"<Prefix>([^<]+)/</Prefix>", r)
        m = re.search(r"<NextContinuationToken>([^<]+)", r)
        if not m:
            return names
        tok = {"continuation-token": m[1]}


def jours(a):
    """Le nœud racine d'un relevé échantillonne tout le relevé : ses heures GPS donnent les jours de vol autour de chaque machine."""
    t = pd.read_csv(a.work / "eoliennes.csv")
    X, c = mercator(t), np.cos(np.radians(t.lat.to_numpy()))

    def one(n):
        e = get(f"{EPT}{n}/ept.json")
        e = e.json() if e else {}
        if e.get("srs", {}).get("horizontal") != "3857":
            return []
        b = e["boundsConforming"]
        k = np.flatnonzero((X[:, 0] > b[0]) & (X[:, 0] < b[3]) & (X[:, 1] > b[1]) & (X[:, 1] < b[4]))
        r = get(f"{EPT}{n}/ept-data/0-0-0-0.laz") if len(k) else None
        if r is None:
            return []
        p = laspy.read(io.BytesIO(r.content))
        P = np.c_[p.x, p.y, p.gps_time]
        P = P[np.isfinite(P[:, 2]) & (P[:, 2] > 1e7) & (P[:, 2] < 1e9)]  # au-dessous : heure de la semaine, jour inconnu
        if len(P) < 12:
            return []
        day = np.floor((P[:, 2] + 1e9 - 18) / 86400).astype(int)
        D, near = cKDTree(P[:, :2]).query(X[k], k=12)
        D *= c[k, None]
        return [(t.id[i], n, str(dt.date(1980, 1, 6) + dt.timedelta(days=int(v)))) for i, d, o in zip(k, D, near) if d[0] < 3000 for v in np.unique(day[o[d < 6000]])]

    with ThreadPoolExecutor(12) as p:
        L = [r for q in p.map(one, releves()) for r in q]
    pd.DataFrame(L, columns=["id", "projet", "jour"]).merge(t[["id", "lon", "lat"]], on="id").to_csv(a.work / "laser.csv", index=False)


def photos(a):
    j = pd.read_csv(a.work / "laser.csv")
    j["cx"], j["cy"], j["mois"] = np.floor(j.lon / 0.25), np.floor(j.lat / 0.25), j.jour.str[:7]

    def one(g):
        body = dict(collections=["naip"], bbox=[g.lon.min() - 1e-4, g.lat.min() - 1e-4, g.lon.max() + 1e-4, g.lat.max() + 1e-4],
                    datetime=f"{g.jour.min()}T00:00:00Z/{g.jour.max()}T23:59:59Z", limit=250)
        return [(q["properties"]["datetime"][:10], *q["bbox"], q["assets"]["image"]["href"]) for q in get(STAC + "stac/v1/search", json=body).json()["features"]]

    with ThreadPoolExecutor(8) as p:
        L = [r for q in p.map(one, [g for _, g in j.groupby(["cx", "cy", "mois"])]) for r in q]
    m = j.merge(pd.DataFrame(L, columns=["jour", "x0", "y0", "x1", "y1", "url"]).drop_duplicates(), on="jour")
    m["bord"] = np.minimum.reduce([m.lon - m.x0, m.x1 - m.lon, m.lat - m.y0, m.y1 - m.lat])
    m = m[m.bord > 0].sort_values("bord", ascending=False).drop_duplicates(["id", "jour", "projet"])
    m[["id", "lon", "lat", "projet", "jour", "url"]].to_csv(a.work / "couples.csv", index=False)
    print(m.groupby(["projet", "jour"]).id.nunique())


def noeuds(base, X, R):
    """Nœuds de l'arbre EPT qui touchent un carré de demi-côté R autour d'une des positions X, et ces positions."""
    b = get(base + "ept.json").json()["bounds"]
    H, need, todo = get(base + "ept-hierarchy/0-0-0-0.json").json(), {}, [(0, 0, 0, 0, np.arange(len(X)))]
    while todo:
        D, x, y, z, k = todo.pop()
        key = f"{D}-{x}-{y}-{z}"
        if H.get(key) == -1:
            H.update(get(f"{base}ept-hierarchy/{key}.json").json())
        if key not in H:
            continue
        need[key] = k
        w = (b[3] - b[0]) / 2 ** (D + 1)
        for dx in (0, 1):
            for dy in (0, 1):
                o = np.array([b[0] + (2 * x + dx) * w, b[1] + (2 * y + dy) * w])
                q = k[((X[k] > o - R[k, None]) & (X[k] < o + w + R[k, None])).all(1)]
                todo += [(D + 1, 2 * x + dx, 2 * y + dy, 2 * z + dz, q) for dz in (0, 1) if len(q)]
    return need


def points(a, lot=150):
    """Points du jour à plus de 15 m du sol, plus proches de la machine que de toute autre ; 1re ligne : sol et début du jour."""
    A = pd.read_csv(a.work / "eoliennes.csv")
    t = pd.read_csv(a.work / "couples.csv")
    t = t[(t.projet == a.projet) & (t.jour == a.jour)].sort_values(["lat", "lon"]).reset_index(drop=True)
    base, j0, everyone, rng = f"{EPT}{a.projet}/", gps0(a.jour), mercator(A), np.random.default_rng(0)
    (a.work / "pts").mkdir(exist_ok=True)
    for s in range(0, len(t), lot):
        g = t.iloc[s : s + lot].reset_index(drop=True)
        X, c = mercator(g), np.cos(np.radians(g.lat.to_numpy()))
        G = [[] for _ in range(len(g))]

        def one(kv, X=X, c=c, G=G):
            p = laspy.read(io.BytesIO(get(f"{base}ept-data/{kv[0]}.laz").content))
            P = np.c_[p.x, p.y, p.z, p.gps_time]
            for i in kv[1]:
                Q = P[(np.abs(P[:, :2] - X[i]) * c[i] < NEAR).all(1)]
                G[i].append(np.c_[(Q[:, :2] - X[i]) * c[i], Q[:, 2:]])

        with ThreadPoolExecutor(5) as p:
            list(p.map(one, noeuds(base, X, NEAR / c).items()))
        for i, v in enumerate(G):
            P = np.concatenate(v) if v else np.zeros((0, 4))
            r = np.hypot(P[:, 0], P[:, 1])
            if (r < 15).sum() < 5:
                continue
            sol = np.percentile(P[r < 15][:, 2], 5)
            P = P[(P[:, 3] >= j0) & (P[:, 3] < j0 + 86400) & (P[:, 2] - sol > 15) & (r < NEAR)]
            V = (everyone - X[i]) * c[i]
            for w in V[(np.hypot(*V.T) > 8) & (np.hypot(*V.T) < 150)]:
                P = P[np.hypot(P[:, 0], P[:, 1]) < np.hypot(*(P[:, :2] - w).T)]
            if len(P) >= 25:
                P = P if len(P) <= 20000 else P[rng.choice(len(P), 20000, replace=False)]
                np.save(a.work / "pts" / f"{g.id[i]}.npy", np.r_[[[sol, 0, 0, j0]], P])
        print(min(s + lot, len(t)), "/", len(t), flush=True)


def vignettes(a):
    import rasterio
    from rasterio.windows import Window

    (a.work / "ph").mkdir(exist_ok=True)
    tok = get(STAC + "sas/v1/token/naip").json()["token"]

    def one(ug):
        with rasterio.open(f"/vsicurl/{ug[0]}?{tok}") as s:
            for i, x, y in zip(ug[1].id, *Transformer.from_crs(4326, s.crs, always_xy=True).transform(ug[1].lon.to_numpy(), ug[1].lat.to_numpy())):
                r, c = s.index(x, y)
                w = Window(c - 250, r - 250, 500, 500)
                with rasterio.open(a.work / "ph" / f"{i}.tif", "w", driver="GTiff", width=500, height=500, count=3, dtype="uint8", crs=s.crs, transform=s.window_transform(w)) as d:
                    d.write(s.read((1, 2, 3), window=w, boundless=True))

    m = pd.read_csv(a.work / "couples.csv")
    m = m[[(a.work / "pts" / f"{i}.npy").exists() for i in m.id]]
    with ThreadPoolExecutor(6) as p:
        list(p.map(one, m.groupby("url")))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["jours", "photos", "points", "vignettes"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--projet")
    ap.add_argument("--jour")
    a = ap.parse_args()
    dict(jours=jours, photos=photos, points=points, vignettes=vignettes)[a.etape](a)
