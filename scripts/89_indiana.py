"""Essai 19 : l'éolienne de Hoosier et ses voisines sur les photos que l'Indiana publie lui-même (docs/protocole_solutions.md, critère 33).

    pip install pandas pyproj
    python scripts/89_indiana.py lire --work us    # réseau -> results/indiana_lectures.csv
    python scripts/89_indiana.py juger             # -> results/indiana_bilan.json

Photos : Indiana Geographic Information Office, gisimageryingov sur AWS, CC0. Lues à 60 cm, comme NAIP à l'essai 17.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT = ROOT / "results/indiana_lectures.csv", ROOT / "results/indiana_bilan.json"
BASE = "/vsicurl/https://gisimageryingov.s3.amazonaws.com/imagerymosaic/statewide/"
FILES = {"2013": "2013/SPW/12in/cog/benton_2013_ortho.tif", "2018": "2018/SPW/12in/cog/benton_2018_ortho.tif", "2023": "2023/SPW/06in/cog/benton_2023_ortho.tif"}
SUSPECT, AROUND, LEVEL, NEAR, STEP, HALF = 3027658, 5000.0, 5.0, 4, 0.6, 150  # machine ; voisines : à moins de tant de mètres, moyeu à tant près, au moins tant ; pas (m) ; demi-côté lu (m)


def farm():
    t = pd.read_csv(ROOT / "results/usa_machines.csv.gz").drop_duplicates("id").set_index("id")
    me = t.loc[SUSPECT]
    far = np.hypot((t.lon - me.lon) * 111320 * np.cos(np.radians(me.lat)), (t.lat - me.lat) * 110570)
    return t[(far < AROUND) & ((t.moyeu - me.moyeu).abs() <= LEVEL)]


def lire(a):
    import rasterio
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.vrt import WarpedVRT
    from rasterio.windows import Window

    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene
    t, out, engine = farm(), [], Engine()
    x, y = Transformer.from_crs(4326, 32616, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())
    west, north = np.floor(x.min() - 300), np.ceil(y.max() + 300)
    w, h, m = int((x.max() + 300 - west) / STEP), int((north - y.min() + 300) / STEP), int(HALF / STEP)
    grid = dict(crs="EPSG:32616", transform=from_origin(west, north, STEP, STEP), width=w, height=h)
    a.work.mkdir(parents=True, exist_ok=True)
    for year, name in FILES.items():
        path = a.work / f"indiana_{year}.tif"
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1"), rasterio.open(BASE + name) as s:
            crs = s.crs if s.crs.to_epsg() else "EPSG:2968"  # Indiana ouest, en pieds
            with WarpedVRT(s, src_crs=crs, resampling=Resampling.average, **grid) as v, rasterio.open(path, "w", driver="GTiff", count=3, dtype="uint8", tiled=True, sparse_ok=True, **grid) as f:
                for c, r in zip((x - west) / STEP, (north - y) / STEP, strict=True):
                    q = Window(int(c) - m, int(r) - m, 2 * m, 2 * m)
                    f.write(v.read((1, 2, 3), window=q), window=q)
        rows, _ = process_scene(str(path), [dict(id=str(i), lon=q.lon, lat=q.lat, hub_height=q.moyeu) for i, q in t.iterrows()], engine, Settings(use_metadata=False))
        d = pd.DataFrame(rows)
        print(year, len(d), "machines", d.status.value_counts().to_dict() if "status" in d else list(d))
        out.append(d.assign(annee=year))
    keep = LINK().KEEP
    d = pd.concat(out).rename(columns=keep)
    d[["annee", "id", *keep.values()]].round(2).to_csv(READINGS, index=False)


def LINK():
    import importlib.util
    spec = importlib.util.spec_from_file_location("s85", Path(__file__).with_name("85_united_states.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def juger():
    d = pd.read_csv(READINGS)
    d, dates = d[(d.statut == "ok") & (d.accord >= 0.8)], []
    for year, g in d.groupby("annee"):
        v = g.set_index("id").lu
        rest = v.drop(SUSPECT, errors="ignore").to_numpy()
        ok = SUSPECT in v and len(rest) >= NEAR
        gap = float(diff(v[SUSPECT], rest[0] + np.median(diff(rest, rest[0])))) if ok else np.nan
        dates.append(dict(annee=int(year), lue=float(v.get(SUSPECT, np.nan)) if ok else None, voisines=len(rest), ecart=round(gap, 1) if ok else None))
    e = np.array([q["ecart"] for q in dates if q["ecart"] is not None and abs(q["ecart"]) <= 45])
    mean = round(float(e.mean()), 1) if len(e) else None
    return dict(dates=dates, dates_utiles=len(e), moyenne=mean, verdict="retrouvé" if len(e) >= 2 and (e < 0).all() and mean <= -8 else "démenti" if len(e) >= 2 and mean > -3 else "rien n'est tranché")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "juger"])
    ap.add_argument("--work", type=Path, default=Path("us"))
    A = ap.parse_args()
    if A.etape == "lire":
        lire(A)
    else:
        B = juger()
        REPORT.write_text(json.dumps(B, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(B, ensure_ascii=False, indent=1))
