"""Photos satellite datées du monde entier : archive « Functional Map of the World » (fMoW), classe « wind_farm ».

Un lieu = une éolienne, photographiée à plusieurs dates par WorldView, GeoEye ou QuickBird (0,3 à 0,6 m, 2002 à 2017), avec l'heure à
la seconde, le soleil et l'angle de visée. Licence des images : usage non commercial ; l'éditeur précise que les algorithmes appris
dessus n'en sont pas des œuvres dérivées. Elles ne sont donc pas redistribuées ici. Tout est public, sans compte.

  index     fiches des images, et partage géographique fixé d'avance -> images.csv
  images    télécharge les vignettes RVB -> img/ (1,1 Go)
  vent      vent ERA5 à 100 m, au lieu et à l'heure de chaque prise -> vent.csv
  machines  éoliennes d'OpenStreetMap (diffusion Overture) autour des lieux -> osm.csv
  scenes    une scène géoréférencée par image, ses positions et le manifeste de ``eolien run`` -> sc_<part>/
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import multiprocessing as mp
import os
import re
import tarfile
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.sun import parse_time, sun

ROOT = "https://spacenet-dataset.s3.amazonaws.com/Hosted-Datasets/fmow/fmow-rgb/"
OVERTURE = "overturemaps-us-west-2/release/{}/theme=base/type=infrastructure/"
FIELDS = ("gsd", "img_width", "img_height", "mean_pixel_height", "mean_pixel_width", "country_code", "cloud_cover", "timestamp",
          "target_azimuth_dbl", "sun_azimuth_dbl", "sun_elevation_dbl", "off_nadir_angle_dbl", "sensor_platform_name")


def get(url, tries=4):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research"}), timeout=60).read()
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(1 + k)


def km(lon, lat, lon0, lat0):
    return np.hypot((lon - lon0) * np.cos(np.radians(lat0)) * 111.3, (lat - lat0) * 111.3)


def split(cell, french):
    """Moitié apprentissage, 15 % réglage, 35 % test, par maille de 1°. Les parcs français, déjà appris, ne servent jamais de test."""
    h = int(hashlib.md5(("eolien-fmow-" + cell).encode(), usedforsecurity=False).hexdigest(), 16) % 1000 / 1000
    s = "train" if h < 0.5 else "val" if h < 0.65 else "test"
    return "train" if french and s == "test" else s


def index(a):
    """Lit l'archive des fiches en flux : rien n'est extrait sur le disque."""
    rows, req = [], urllib.request.Request(ROOT + a.archive, headers={"User-Agent": "eolien-research"})
    with urllib.request.urlopen(req, timeout=120) as h, tarfile.open(fileobj=h, mode="r|bz2") as t:
        for m in t:
            if not (m.isfile() and re.match(r"(train|val)/wind_farm/", m.name) and m.name.endswith("_rgb.json")):
                continue
            d = json.load(t.extractfile(m))
            box = next((b for b in d["bounding_boxes"] if b.get("category") == "wind_farm"), None)
            if box:
                rows.append(dict(chemin=m.name, boite=box["box"], lieu=box.get("raw_location") or d.get("raw_location"), **{k: d.get(k) for k in FIELDS}))
    D = pd.DataFrame(rows)
    corner = [np.array(re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", s), float).reshape(-1, 2) for s in D.lieu]
    box = np.array(D.boite.tolist(), float)
    x0, x1, y0, y1 = (np.array([f(p[:, i]) for p in corner]) for i, f in ((0, np.min), (0, np.max), (1, np.min), (1, np.max)))
    D["ox"], D["oy"] = x0 - box[:, 0] * D.mean_pixel_width, y1 + box[:, 1] * D.mean_pixel_height  # coin haut gauche de l'image
    D["lon"], D["lat"] = (x0 + x1) / 2, (y0 + y1) / 2
    D["file"] = [("v_" if c.startswith("val") else "t_") + c.rsplit("/", 1)[1].replace(".json", ".jpg") for c in D.chemin]
    D["lieu_id"] = [c[0] + c.split("/")[2][9:] for c in D.chemin]
    q = D.groupby("lieu_id")[["lon", "lat"]].median()
    D["maille"] = [f"{int(np.floor(q.lat[p]))}_{int(np.floor(q.lon[p]))}" for p in D.lieu_id]
    french = D.groupby("maille").country_code.apply(lambda s: (s == "FRA").any())
    D["split"] = [split(m, french[m]) for m in D.maille]
    # un lieu de test à moins de 10 km d'un lieu d'apprentissage ou de réglage sort du test
    g = D.groupby("lieu_id").agg(lon=("lon", "median"), lat=("lat", "median"), split=("split", "first"))
    t, o = g[g.split == "test"], g[g.split != "test"]
    near = [p for p, x, y in zip(t.index, t.lon, t.lat, strict=True) if km(o.lon, o.lat, x, y).min() < 10]
    D.loc[D.lieu_id.isin(near), "split"] = "val"
    D.drop(columns=["lieu"]).to_csv(a.work / "images.csv", index=False)
    print(D.groupby("split").agg(images=("file", "size"), lieux=("lieu_id", "nunique"), pays=("country_code", "nunique")).to_string())


def images(a):
    D, out = pd.read_csv(a.work / "images.csv"), a.work / "img"
    out.mkdir(exist_ok=True)

    def one(r):
        f = out / r[0]
        if not f.exists():
            data = get(ROOT + r[1].replace(".json", ".jpg"))
            if data[:2] != b"\xff\xd8":
                return 1
            tmp = f.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(f)
        return 0
    D = D[D.split.isin(a.split)]
    with cf.ThreadPoolExecutor(32) as ex:
        print(len(D), "images, échecs :", sum(ex.map(one, zip(D.file, D.chemin, strict=True))))


def era5_block(job):
    """Vent au nœud (i, j) et à ses voisins est, sud, sud-est, pour quelques heures ERA5."""
    hours, rows, cols = job
    from eolien import era5
    g = era5.open_store()
    U, V = g["100m_u_component_of_wind"], g["100m_v_component_of_wind"]

    def one(k):
        t = int((hours[k] - np.datetime64("1900-01-01T00", "h")).astype(int))
        for e in range(4):
            try:
                u, v = U[t], V[t]
                break
            except Exception:  # panne réseau passagère
                if e == 3:
                    raise
                time.sleep(1 + e)
        return [np.stack([w[np.ix_([i, i + 1], [j, (j + 1) % 1440])] for w in (u, v)]) for i, j in zip(rows[k], cols[k], strict=True)]
    with cf.ThreadPoolExecutor(16) as ex:
        return [one(0)] if len(hours) == 1 else list(ex.map(one, range(len(hours))))


def vent(a):
    D = pd.read_csv(a.work / "images.csv", usecols=["file", "lon", "lat", "timestamp"])
    u = pd.to_datetime(D.timestamp, utc=True).dt.tz_localize(None)
    h0, x, y = u.dt.floor("h"), (D.lon % 360) / 0.25, (90 - D.lat) / 0.25
    i, j = np.floor(y).astype(int), np.floor(x).astype(int) % 1440
    T = pd.concat([pd.DataFrame(dict(n=D.index, h=h0 + pd.Timedelta(hours=k), k=k, i=i, j=j)) for k in (0, 1)])
    G = [(np.datetime64(h, "h"), g) for h, g in T.groupby("h")]
    X, C = np.full((len(D), 2, 2, 2, 2), np.nan), [G[b:b + 48] for b in range(0, len(G), 48)]
    with mp.get_context("spawn").Pool(a.workers) as p:
        for c, r in zip(C, p.imap(era5_block, [([h for h, _ in c], [g.i.values for _, g in c], [g.j.values for _, g in c]) for c in C]), strict=True):
            for (_, g), q in zip(c, r, strict=True):
                X[g.n.values, g.k.values] = q
    fx, fy, w = x % 1, y % 1, ((u - h0).dt.total_seconds() / 3600).values[:, None]
    A = np.stack([(1 - fy) * (1 - fx), (1 - fy) * fx, fy * (1 - fx), fy * fx], 1).reshape(-1, 1, 1, 2, 2)
    Y = (X * A).sum((3, 4))
    m, ang = Y[:, 0] * (1 - w) + Y[:, 1] * w, np.degrees(np.arctan2(-Y[..., 0], -Y[..., 1]))
    D["v"], D["vent"] = np.hypot(m[:, 0], m[:, 1]), np.degrees(np.arctan2(-m[:, 0], -m[:, 1])) % 360
    D["vire"] = np.abs((ang[:, 1] - ang[:, 0] + 180) % 360 - 180)  # rotation du vent en une heure
    D[["file", "v", "vent", "vire"]].to_csv(a.work / "vent.csv", index=False)
    print("vent :", D.v.describe().round(1).to_dict())


def machines(a):
    import pyarrow.compute as pc
    import pyarrow.fs as fs
    import pyarrow.parquet as pq
    from scipy.spatial import cKDTree
    D = pd.read_csv(a.work / "images.csv").groupby("lieu_id")[["lon", "lat"]].median()
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", connect_timeout=15, request_timeout=60)
    files = [f.path for f in s3.get_file_info(fs.FileSelector(OVERTURE.format(a.overture))) if f.path.endswith(".parquet")]
    G = np.unique(np.round(np.c_[D.lon, D.lat] * 20), axis=0) / 20

    def groups(path):  # groupes de lignes dont l'emprise touche un lieu
        m = pq.ParquetFile(path, filesystem=s3).metadata
        ix, out = {m.schema.column(i).path: i for i in range(m.num_columns)}, []
        for g in range(m.num_row_groups):
            s = [m.row_group(g).column(ix["bbox." + k]).statistics for k in ("xmin", "xmax", "ymin", "ymax")]
            if ((G[:, 0] > s[0].min - 0.06) & (G[:, 0] < s[1].max + 0.06) & (G[:, 1] > s[2].min - 0.06) & (G[:, 1] < s[3].max + 0.06)).any():
                out.append((path, g))
        return out
    tree = cKDTree(np.c_[D.lon * np.cos(np.radians(D.lat)), D.lat])

    def read(job):
        q = pq.ParquetFile(job[0], filesystem=s3).read_row_group(job[1], columns=["id", "class", "subtype", "bbox", "source_tags"])
        q = q.filter(pc.equal(q["subtype"], "power"))
        if not len(q):
            return None
        b = q["bbox"].combine_chunks()
        x, y = ((b.field(k + "min").to_numpy() + b.field(k + "max").to_numpy()) / 2.0 for k in "xy")
        k = np.flatnonzero(tree.query(np.c_[x * np.cos(np.radians(y)), y])[0] * 111.3 < 1.5)
        r = q.take(k).to_pandas()
        r["lon"], r["lat"] = x[k], y[k]
        return r[r.source_tags.astype(str).str.contains("wind", case=False) & (r["class"] == "generator")][["id", "lon", "lat"]]
    with cf.ThreadPoolExecutor(12) as ex:
        jobs = sum(ex.map(groups, files), [])
        R = pd.concat([r for r in ex.map(read, jobs) if r is not None], ignore_index=True).drop_duplicates("id").reset_index(drop=True)
    # même machine saisie deux fois, à moins de 25 m
    twins = {j for _, j in cKDTree(np.c_[R.lon * np.cos(np.radians(R.lat)), R.lat] * 111320).query_pairs(25)}
    R.drop(index=list(twins)).to_csv(a.work / "osm.csv", index=False)
    print(len(R) - len(twins), "éoliennes")


def vrt(r, img):
    band = "".join(f'<VRTRasterBand dataType="Byte" band="{k}"><ColorInterp>{c}</ColorInterp><SimpleSource><SourceFilename relativeToVRT="0">'
                   f"{img / r.file}</SourceFilename><SourceBand>{k}</SourceBand></SimpleSource></VRTRasterBand>" for k, c in ((1, "Red"), (2, "Green"), (3, "Blue")))
    return (f'<VRTDataset rasterXSize="{r.img_width}" rasterYSize="{r.img_height}"><SRS>EPSG:4326</SRS><GeoTransform>{r.ox!r}, {r.mean_pixel_width!r}, 0, '
            f"{r.oy!r}, 0, {-r.mean_pixel_height!r}</GeoTransform>{band}</VRTDataset>")


def scenes(a):
    D, R = pd.read_csv(a.work / "images.csv"), pd.read_csv(a.work / "osm.csv").sort_values("lat").reset_index(drop=True)
    img, seen = (a.work / "img").resolve(), []
    pos = [sun(parse_time(t), x, y) for t, x, y in zip(D.timestamp, D.lon, D.lat, strict=True)]
    gap = np.array([(p[0] - s + 180) % 360 - 180 for p, s in zip(pos, D.sun_azimuth_dbl, strict=True)])
    print("soleil calculé - annoncé, azimut (1, 50, 99 %) :", np.percentile(gap, [1, 50, 99]).round(2))  # l'heure est-elle bien en UTC ?
    for part in a.split:
        out, lot = a.work / f"sc_{part}", []
        out.mkdir(exist_ok=True)
        for r in D[(D.split == part) & np.array([(img / f).exists() for f in D.file])].itertuples():
            n, kx = r.file[:-4], np.cos(np.radians(r.lat)) * 111320
            q = R.iloc[np.searchsorted(R.lat, r.oy - r.img_height * r.mean_pixel_height):np.searchsorted(R.lat, r.oy)]
            px, py = (q.lon - r.ox) / r.mean_pixel_width, (r.oy - q.lat) / r.mean_pixel_height
            mx, my = 40 / kx / r.mean_pixel_width, 40 / 111320 / r.mean_pixel_height  # 40 m de marge au bord
            q = q[(px > mx) & (px < r.img_width - mx) & (py > my) & (py < r.img_height - my)]
            if not len(q):
                continue
            (out / f"{n}.vrt").write_text(vrt(r, img))
            (out / f"{n}.csv").write_text("id,lon,lat\n" + "".join(f"{i},{float(x)!r},{float(y)!r}\n" for i, x, y in zip(q.id, q.lon, q.lat, strict=True)))
            gone = np.hypot((q.lon - r.lon) * kx, (q.lat - r.lat) * 111320)
            seen += [(r.file, i, g == gone.min() and g < 70) for i, g in zip(q.id, gone, strict=True)]
            # l'archive donne l'azimut du satellite vers la cible ; il nous faut l'inverse
            lot.append((f"{n}.vrt", f"{n}.csv", round(r.off_nadir_angle_dbl, 2), round((r.target_azimuth_dbl + 180) % 360, 1), r.timestamp))
        pd.DataFrame(lot, columns=["scene", "positions", "off_nadir", "view_azimuth", "acquired"]).to_csv(out / "lot.csv", index=False)
        print(part, len(lot), "scènes")
    pd.DataFrame(seen, columns=["file", "id", "cible"]).to_csv(a.work / f"positions_{'_'.join(a.split)}.csv", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["index", "images", "vent", "machines", "scenes"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"))
    ap.add_argument("--split", nargs="+", default=["train", "val"])
    ap.add_argument("--archive", default="groundtruth.tar.bz2", help="archive des fiches")
    ap.add_argument("--overture", default="2026-12-16.0", help="diffusion Overture Maps")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    dict(index=index, images=images, vent=vent, machines=machines, scenes=scenes)[a.etape](a)
