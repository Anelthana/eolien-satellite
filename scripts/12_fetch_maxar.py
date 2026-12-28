"""Extrait des vignettes SATELLITE (Maxar Open Data, 0,3-0,6 m) d'éoliennes connues.

Licence CC-BY-NC-4.0 : évaluation seulement, jamais d'entraînement d'un modèle commercial.
Chaque vignette garde l'heure exacte, l'angle de visée et la position du soleil.
"""
import argparse
import concurrent.futures as cf
import json
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

import cv2
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

ROOT = "https://maxar-opendata.s3.amazonaws.com/events/{}/ard/{}/{}/{}/{}.json"
ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="3")


def get(u):
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(u, timeout=30))
        except Exception:
            time.sleep(0.5)
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--acq", help="index des acquisitions (JSON)")
    ap.add_argument("--turbines", help="parquet lon, lat, tags")
    ap.add_argument("--labels", nargs="+", help="à la place des deux précédents : refaire les vignettes des images annotées (data/real_labels_satellite.csv, data/real_labels_oblique.csv)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size-m", type=float, default=160)
    ap.add_argument("--gsd", type=float, default=0.25)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.labels:
        T = pd.concat([pd.read_csv(f, dtype=dict(catalog=str)) for f in a.labels], ignore_index=True)
        U = [ROOT.format(r.event, *r.file.split("__")[1].split("_")[:2], r.datetime[:10], r.catalog) for r in T.itertuples()]
        with cf.ThreadPoolExecutor(24) as ex:
            jobs = [(r.event, u, it, int(r.turbine), r) for r, u, it in zip(T.itertuples(), U, ex.map(get, U), strict=True) if it]
    else:
        T = pd.read_parquet(a.turbines)
        A = [q for q in json.load(open(a.acq))
             if ((T.lon > q["bbox"][0]) & (T.lon < q["bbox"][2]) & (T.lat > q["bbox"][1]) & (T.lat < q["bbox"][3])).any()]
        with cf.ThreadPoolExecutor(48) as ex:
            U = [(q["event"], u) for q in A for u in q["items"]]
            I = list(ex.map(lambda z: get(z[1]), U))
        jobs = []
        for (ev, u), it in zip(U, I):
            if not it:
                continue
            b = it["bbox"]
            for i, r in T[(T.lon > b[0]) & (T.lon < b[2]) & (T.lat > b[1]) & (T.lat < b[3])].iterrows():
                jobs.append((ev, u, it, i, r))
    px, h = round(a.size_m / a.gsd), a.size_m / 2

    def one(j):
        ev, u, it, i, r = j
        p = it["properties"]
        try:
            with rasterio.Env(**ENV), rasterio.open("/vsicurl/" + urljoin(u, it["assets"]["visual"]["href"])) as d:
                x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(r.lon, r.lat)
                w = from_bounds(x - h, y - h, x + h, y + h, d.transform)
                im = d.read([1, 2, 3], window=w, boundless=True, fill_value=0, out_shape=(3, px, px),
                            resampling=Resampling.cubic if d.res[0] > a.gsd else Resampling.average)
                res = d.res[0]
        except Exception as e:
            return dict(err=str(e)[:80])
        if (im.max(0) == 0).mean() > (0.5 if a.labels else 0.1):  # une image déjà annotée se garde, même au bord de la prise
            return dict(err="hors emprise")
        f = f"{ev[:24]}__{it['id'].replace('/', '_')}__{i}.png"
        cv2.imwrite(str(out / f), im[::-1].transpose(1, 2, 0))
        return dict(file=f, event=ev, turbine=i, lon=r.lon, lat=r.lat, datetime=p.get("datetime"), src_gsd=res,
                    pan_gsd=p.get("pan_gsd", p.get("gsd")), off_nadir=p.get("view:off_nadir"), view_az=p.get("view:azimuth"),
                    sun_az=p.get("view:sun_azimuth"), sun_el=p.get("view:sun_elevation"), platform=p.get("platform"),
                    clouds=p.get("tile:clouds_percent"), catalog=p.get("catalog_id"), tags=getattr(r, "tags", None), err=None)

    with cf.ThreadPoolExecutor(24) as ex:
        R = pd.DataFrame(list(ex.map(one, jobs)))
    ok = R[R.err.isna()].drop(columns="err").drop_duplicates(["turbine", "catalog"])
    ok.to_csv(out / "chips.csv", index=False)
    print(len(jobs), "candidats", len(ok), "vignettes", R.err.value_counts().head(3).to_dict())
    print(ok.groupby("event")[["turbine", "catalog"]].nunique())
    print(ok[["src_gsd", "off_nadir", "sun_el", "clouds"]].describe().round(2))
