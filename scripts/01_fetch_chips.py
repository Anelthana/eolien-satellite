"""Extrait des vignettes d'éoliennes depuis les orthophotos ouvertes LINZ.

Entrées : positions d'éoliennes (Overture/OSM, CSV lon,lat) et index des
collections LINZ. Sortie : PNG centrés + ``chips.csv`` (dates par dalle).
"""
import argparse
import concurrent.futures as cf
import json
import re
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

from eolien.linz import BASE, get_json, tile_name

ENV = dict(
    GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tiff",
    GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="2",
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--turbines", required=True)
    ap.add_argument("--collections", required=True)
    ap.add_argument("--match", required=True, help="regex sur le nom de collection")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size-m", type=float, default=160)
    ap.add_argument("--gsd", type=float, default=0.25)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--background", action="store_true",
                    help="tire des fonds sans éolienne, à 250-900 m des machines connues")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    t = pd.read_csv(a.turbines)
    tr = Transformer.from_crs(4326, 2193, always_xy=True)
    t["x"], t["y"] = tr.transform(t.lon.values, t.lat.values)
    if a.background:
        rng = np.random.default_rng(0)
        T = t[["x", "y"]].values
        r, q = rng.uniform(250, 900, (4, len(T))), rng.uniform(0, 2 * np.pi, (4, len(T)))
        P = np.concatenate([T + np.stack([r[k] * np.cos(q[k]), r[k] * np.sin(q[k])], 1) for k in range(4)])
        P = P[np.linalg.norm(P[:, None] - T[None], axis=2).min(1) > 230]
        lon, lat = tr.transform(P[:, 0], P[:, 1], direction="INVERSE")
        t = pd.DataFrame(dict(x=P[:, 0], y=P[:, 1], lon=lon, lat=lat))
    cols = [c for c in json.load(open(a.collections)) if re.search(a.match, c["href"])]
    px = int(round(a.size_m / a.gsd))
    slug = re.sub("[^a-z0-9]+", "-", a.match)
    jobs, items = [], {}
    for c in cols:
        meta = get_json(c["href"])
        names = {l["href"][2:-5] for l in meta["links"] if l["rel"] == "item"}
        scale = int(next(iter(names)).split("_")[1])
        base = c["href"].rsplit("/", 1)[0]
        for i, r in t.iterrows():
            n = tile_name(r.x, r.y, scale)
            if n in names:
                jobs.append((i, r.x, r.y, base, n, c["gsd"], names, scale))
                items[f"{base}/{n}.json"] = None
    if not jobs:
        print(a.match, "aucune éolienne dans l'emprise réelle des dalles")
        return
    with cf.ThreadPoolExecutor(a.workers) as ex:
        items = dict(zip(items, ex.map(get_json, items)))

    def one(j):
        i, x, y, base, n, gsd, names, scale = j
        h = a.size_m / 2
        # Une vignette peut chevaucher jusqu'à 4 dalles.
        tiles = {tile_name(x + sx * h, y + sy * h, scale) for sx in (-1, 1) for sy in (-1, 1)}
        img = np.zeros((3, px, px), np.uint8)
        try:
            with rasterio.Env(**ENV):
                for tn in tiles & names:
                    with rasterio.open(f"/vsicurl/{BASE}{base}/{tn}.tiff") as d:
                        w = from_bounds(x - h, y - h, x + h, y + h, d.transform)
                        b = d.read([1, 2, 3], window=w, boundless=True, fill_value=0,
                                   out_shape=(3, px, px), resampling=Resampling.average)
                        img = np.maximum(img, b)
        except Exception as e:  # réseau : on saute la vignette et on le signale
            return dict(turbine=i, err=str(e)[:120])
        if (img.max(0) == 0).mean() > 0.05:
            return dict(turbine=i, err="hors emprise")
        coll = base.split("/")[1]
        f = f"{coll}__{i:04d}.png"
        cv2.imwrite(str(out / f), img[::-1].transpose(1, 2, 0))
        p = items[f"{base}/{n}.json"]["properties"]
        return dict(file=f, turbine=i, collection=coll, src_gsd=gsd, gsd=a.gsd, x=x, y=y,
                    lon=t.lon[i], lat=t.lat[i], start=p.get("start_datetime") or p.get("datetime"),
                    end=p.get("end_datetime") or p.get("datetime"), err=None)

    with cf.ThreadPoolExecutor(a.workers) as ex:
        res = pd.DataFrame(list(ex.map(one, jobs)))
    res[res.err.isna()].drop(columns="err").to_csv(out / f"chips_{slug}.csv", index=False)
    print(a.match, "vignettes:", res.err.isna().sum(), "/", len(jobs), res.err.value_counts().head(3).to_dict())


if __name__ == "__main__":
    main()
