"""Éoliennes visibles dans les archives satellite fines et libres de droits (CC BY 4.0).

  lister    noms de toutes les tuiles Satellogic EarthView (1 m, juillet - décembre 2022, 7,1 M d'images, environ 4 min) -> satellogic.txt
  machines  éoliennes d'OpenStreetMap dans le monde entier, par Overture (environ 4 min) -> turbines.parquet
  croiser   machines à plus de 20 m du bord d'une tuile -> results/satellogic_vues.csv

Une tuile fait 384 m de côté ; son nom donne la date, l'heure, le satellite, la zone UTM et le coin haut gauche.
"""
import argparse
import concurrent.futures as cf
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

BUCKET = "https://satellogic-earthview.s3.us-west-2.amazonaws.com"
OVERTURE = "overturemaps-us-west-2/release/{}/theme=base/type=infrastructure/"
SIDE, EDGE = 384, 20


def page(url):
    for k in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60).read().decode()
        except OSError:
            if k == 4:
                raise
            time.sleep(1 + k)


def ls(prefix, delimiter=""):
    token, keys, folders = "", [], []
    while True:
        q = {"prefix": prefix, "list-type": 2, "max-keys": 1000} | ({"delimiter": delimiter} if delimiter else {}) | ({"continuation-token": token} if token else {})
        t = page(f"{BUCKET}/?{urllib.parse.urlencode(q)}")
        keys += re.findall(r"<Key>([^<]*)</Key>", t)
        folders += re.findall(r"<CommonPrefixes><Prefix>([^<]*)", t)
        m = re.search(r"<NextContinuationToken>([^<]*)", t)
        if not m:
            return keys, folders
        token = m[1]


def lister(a):
    jobs, n = [f"{z}region={d}" for z in ls("data/json/", "/")[1] for d in range(1, 10)], 0
    with cf.ThreadPoolExecutor(48) as ex, open(a.work / "satellogic.txt", "w") as f:
        for keys, _ in ex.map(ls, jobs):
            n += len(keys)
            f.writelines(k.rsplit("/", 1)[1] + "\n" for k in keys)
    print(n, "tuiles")


def machines(a):
    import pyarrow.compute as pc
    import pyarrow.fs as fs
    import pyarrow.parquet as pq
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", connect_timeout=15, request_timeout=60)
    files = [f.path for f in s3.get_file_info(fs.FileSelector(OVERTURE.format(a.overture))) if f.path.endswith(".parquet")]

    def read(job):
        for k in range(4):
            try:
                p = pq.ParquetFile(job[0], filesystem=s3)
                q = p.read_row_group(job[1], columns=["class", "subtype"])
                m = pc.and_(pc.equal(q["subtype"], "power"), pc.equal(q["class"], "generator"))
                if not pc.any(m).as_py():
                    return None
                r = p.read_row_group(job[1], columns=["id", "bbox", "source_tags"]).filter(m).to_pandas()
                r = r[r.source_tags.astype(str).str.contains("wind", case=False)]
                b = pd.DataFrame(r.bbox.tolist(), index=r.index)
                return pd.DataFrame(dict(id=r.id, lon=(b.xmin + b.xmax) / 2, lat=(b.ymin + b.ymax) / 2)) if len(r) else None
            except OSError:
                if k == 3:
                    raise
                time.sleep(1 + k)
    with cf.ThreadPoolExecutor(12) as ex:
        counts = ex.map(lambda f: pq.ParquetFile(f, filesystem=s3).metadata.num_row_groups, files)
        jobs = [(f, g) for f, n in zip(files, counts, strict=True) for g in range(n)]
        R = pd.concat([r for r in ex.map(read, jobs) if r is not None]).drop_duplicates("id")
    R.to_parquet(a.work / "turbines.parquet", index=False)
    print(len(R), "éoliennes")


def croiser(a):
    from pyproj import Transformer
    from scipy.spatial import cKDTree
    D = pd.read_csv(a.work / "satellogic.txt", sep="_", header=None, names=["jour", "heure", "satellite", "zone", "est", "nord", "fin"],
                    dtype=dict(jour=str, heure=str, zone=str))
    D, T, out = D[D.fin == "metadata.json"], pd.read_parquet(a.work / "turbines.parquet"), []
    for z, q in D.groupby("zone"):
        north, n = z[-1] == "N", int(z[:-1])
        t = T[(((T.lon - n * 6 + 183 + 180) % 360 - 180).abs() < 4) & ((T.lat >= -1) if north else (T.lat <= 1))]
        if not len(t):
            continue
        x, y = Transformer.from_crs(4326, (32600 if north else 32700) + n, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())
        corner = q[["est", "nord"]].drop_duplicates().to_numpy()
        hit = cKDTree(corner + [SIDE / 2, -SIDE / 2]).query_ball_point(np.c_[x, y], SIDE / 2 - EDGE, p=np.inf)
        r = [(i, lon, lat, min(X - e, e + SIDE - X, N - Y, Y - N + SIDE), e, N) for i, lon, lat, X, Y, h in zip(t.id, t.lon, t.lat, x, y, hit, strict=True)
             for e, N in corner[h]]
        out.append(pd.DataFrame(r, columns=["id", "lon", "lat", "bord_m", "est", "nord"]).merge(q.drop(columns="fin"), on=["est", "nord"]))
    R = pd.concat(out).sort_values("bord_m", ascending=False).drop_duplicates(["id", "jour", "heure"]).sort_values(["id", "jour", "heure"])
    R.round(dict(lon=6, lat=6, bord_m=0)).to_csv("results/satellogic_vues.csv", index=False)
    print(len(D), "tuiles ;", len(R), "vues de", R.id.nunique(), "machines ; à plus de 60 m du bord :", (R.bord_m >= 60).sum(), "vues de", R[R.bord_m >= 60].id.nunique())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lister", "machines", "croiser"])
    ap.add_argument("--work", type=Path, default=Path("data/satellite_libre"))
    ap.add_argument("--overture", default="2026-12-16.0")
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    dict(lister=lister, machines=machines, croiser=croiser)[a.etape](a)
