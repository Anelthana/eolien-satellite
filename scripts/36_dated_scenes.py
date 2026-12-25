"""Éoliennes françaises vues par SPOT 6-7 (IGN, 2014-2017), datées à la seconde, avec le vent de l'instant.

  dater      scène d'origine de chaque (éolienne, année) par le graphe de mosaïquage de l'IGN : son nom contient l'heure de prise.
             Vent ERA5 à 100 m, interpolé à l'endroit et à la minute. Écrit <travail>/prises.csv
  vignettes  400 m à 1 m par pixel, au plus ``--rate`` requêtes par seconde
  scenes     une scène géoréférencée par parc et par date, et le manifeste lot.csv pour ``eolien run --manifest``
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import math
import re
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.transform import from_origin
from rasterio.windows import Window

from eolien import era5

R, YEARS = 6378137.0, range(2014, 2018)
spec = importlib.util.spec_from_file_location("ign", Path(__file__).with_name("27_fetch_ign.py"))
ign = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ign)


def mercator(lon, lat):
    return R * np.radians(lon), R * np.arcsinh(np.tan(np.radians(lat)))


def graph(year, work):
    """Graphe de mosaïquage : une forme par scène d'origine."""
    f = work / f"graphe_{year}.json"
    if not f.exists():
        q = requests.get("https://data.geopf.fr/wfs/ows", timeout=300, headers={"User-Agent": ign.UA}, params=dict(
            SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature", TYPENAMES=f"ORTHOIMAGERY.ORTHO-SAT.SPOT.{year}.GRAPHE-MOSAIQUAGE:france_{year}",
            OUTPUTFORMAT="application/json", COUNT=5000))
        q.raise_for_status()
        f.write_bytes(q.content)
    return json.loads(f.read_text())["features"]


def dater(a):
    import shapely
    T, out = pd.read_csv(a.turbines), []
    P = shapely.points(*mercator(T.lon.values, T.lat.values))
    for y in YEARS:
        F = graph(y, a.work)
        G = shapely.from_geojson([json.dumps(f["geometry"]) for f in F], on_invalid="fix")
        i, j = shapely.STRtree(G).query(P, predicate="within")
        q = pd.DataFrame(dict(i=i, j=j)).drop_duplicates("i").sort_values("i")
        edge = shapely.distance(P[q.i], shapely.boundary(G[q.j])) * np.cos(np.radians(T.lat.values[q.i]))
        out.append(T.iloc[q.i].assign(annee=y, scene=[F[k]["properties"]["source_id"] for k in q.j], bord_m=edge))
    D = pd.concat(out, ignore_index=True)
    D["utc"] = pd.to_datetime(D.scene.map(lambda s: re.search(r"_(20\d{12})\d*_", s).group(1)), format="%Y%m%d%H%M%S")
    D["split"] = D.parc.map({p: ign.split(g.lon.median(), g.lat.median()) for p, g in T.groupby("parc")})
    D["file"] = [f"spot_{y}_{i[:13]}.jpg" for y, i in zip(D.annee, D.id, strict=True)]
    # un parc à cheval sur deux prises de la même année donne deux scènes : 71_2014, 71_2014b...
    n = D.groupby(["parc", "annee"]).scene.transform(lambda t: pd.factorize(t)[0])
    D["scn"] = D.parc.astype(str) + "_" + D.annee.astype(str) + np.array(["", *"bcdefgh"])[n.astype(int)]
    D["v"], D["vent"] = wind(D)
    D.to_csv(a.work / "prises.csv", index=False)
    print(len(D), "vues,", D.scn.nunique(), "scènes,", D.drop_duplicates("scn").split.value_counts().to_dict())


def wind(D):
    """(vitesse, direction d'où vient le vent) à 100 m : bilinéaire en espace, linéaire en temps, sur les composantes."""
    g, t = era5.open_store(), D.utc.values.astype("datetime64[s]").astype("int64") / 3600
    h0 = np.floor(t).astype("int64")
    H = np.unique(np.r_[h0, h0 + 1])
    i0, i1 = int((90 - D.lat.max()) * 4) - 1, int((90 - D.lat.min()) * 4) + 3
    west = math.floor(D.lon.min() * 4) / 4 - 0.25
    J = np.arange(int(west * 4), int(D.lon.max() * 4) + 3) % 1440
    origin = int(np.datetime64("1900-01-01T00", "h").astype("int64"))

    def read(h):
        for k in range(4):
            try:
                return [g[f"100m_{c}_component_of_wind"][h - origin][i0:i1][:, J] for c in "uv"]
            except OSError:
                time.sleep(1 + k)
        raise OSError(f"ERA5 illisible à l'heure {h}")

    with cf.ThreadPoolExecutor(16) as ex:
        A = np.array(list(ex.map(read, H.tolist())))  # heure, composante, lat, lon
    y, x = (90 - D.lat.values) * 4 - i0, (D.lon.values - west) * 4
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    b, c, s = y - i, x - j, t - h0

    def at(k):
        q = A[np.searchsorted(H, k)]
        r = np.arange(len(D))
        return ((1 - b) * (1 - c) * q[r, :, i, j].T + (1 - b) * c * q[r, :, i, j + 1].T + b * (1 - c) * q[r, :, i + 1, j].T + b * c * q[r, :, i + 1, j + 1].T)

    u, v = (1 - s) * at(h0) + s * at(h0 + 1)
    return np.hypot(u, v), np.degrees(np.arctan2(-u, -v)) % 360


def vignettes(a):
    D, S, rate = pd.read_csv(a.work / "prises.csv"), requests.Session(), ign.Rate(a.rate)
    D, out = D[D.split.isin(a.split)], a.work / "vignettes"
    out.mkdir(exist_ok=True)
    S.headers["User-Agent"] = ign.UA

    def one(r):
        f = out / r.file
        if f.exists():
            return "ok"
        (x, m), h = mercator(r.lon, r.lat), 200 / math.cos(math.radians(r.lat))
        for k in range(3):
            rate.wait()
            try:
                q = S.get(ign.URL, timeout=40, params=dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=f"ORTHOIMAGERY.ORTHO-SAT.SPOT.{r.annee}", STYLES="",
                                                           CRS="EPSG:3857", BBOX=f"{x - h},{m - h},{x + h},{m + h}", WIDTH=400, HEIGHT=400, FORMAT="image/png"))
            except requests.RequestException:
                q = None
            im = cv2.imdecode(np.frombuffer(q.content, np.uint8), cv2.IMREAD_COLOR) if q is not None and q.ok else None
            if im is not None:
                c = im[100:-100, 100:-100]
                if ((c.max(2) == 0) | (c.min(2) == 255)).mean() > 0.3 or c.std() < 2:
                    return "vide"
                cv2.imwrite(str(f), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
                return "ok"
            time.sleep(1 + 2 * k)
        return "échec"

    with cf.ThreadPoolExecutor(40) as ex:
        print(pd.Series(list(ex.map(one, D.itertuples()))).value_counts().to_dict())


def scenes(a):
    D, out, lots = pd.read_csv(a.work / "prises.csv"), Path(a.out), []
    out.mkdir(parents=True, exist_ok=True)
    chips = a.work / "vignettes"
    D = D[D.split.isin(a.split) & np.array([(chips / f).exists() for f in D.file])]
    for s, q in D.groupby("scn"):
        g = 1 / math.cos(math.radians(q.lat.mean()))  # 1 m au sol
        x, y = mercator(q.lon.values, q.lat.values)
        x0, y1 = x.min() - 210 * g, y.max() + 210 * g
        w, h = int((x.max() + 210 * g - x0) / g) + 1, int((y1 - y.min() + 210 * g) / g) + 1
        with rasterio.open(out / f"{s}.tif", "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs="EPSG:3857", transform=from_origin(x0, y1, g, g),
                           tiled=True, compress="deflate", zlevel=1, SPARSE_OK=True) as d:
            for px, py, f in zip(x, y, q.file, strict=True):
                im = cv2.imread(str(chips / f))[..., ::-1].transpose(2, 0, 1)
                d.write(np.maximum(im, 1), window=Window(round((px - x0) / g - 200), round((y1 - py) / g - 200), 400, 400))
        q[["id", "lon", "lat"]].to_csv(out / f"{s}.csv", index=False)
        lots.append(dict(scene=f"{s}.tif", positions=f"{s}.csv", acquired=q.utc.iloc[0].replace(" ", "T") + "Z", wind_ms=round(q.v.mean(), 2)))
    pd.DataFrame(lots).to_csv(out / "lot.csv", index=False)
    print(len(lots), "scènes,", len(D), "positions")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["dater", "vignettes", "scenes"])
    ap.add_argument("--work", type=Path, required=True, help="dossier de travail")
    ap.add_argument("--turbines", default="data/ign_turbines.csv")
    ap.add_argument("--split", nargs="+", default=["train", "val"])
    ap.add_argument("--rate", type=float, default=30)
    ap.add_argument("--out", help="dossier des scènes")
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    {"dater": dater, "vignettes": vignettes, "scenes": scenes}[a.etape](a)
