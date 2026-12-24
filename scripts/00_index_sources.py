"""Indexe les deux sources ouvertes : positions d'éoliennes (Overture/OSM) et collections LINZ."""
import argparse
import concurrent.futures as cf
import json
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs

from eolien.linz import get_json


def turbines(release, bbox):
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
    d = ds.dataset(f"overturemaps-us-west-2/release/{release}/theme=base/type=infrastructure/", filesystem=s3, format="parquet")
    f = ((pc.field("bbox", "xmin") > bbox[0]) & (pc.field("bbox", "xmax") < bbox[2])
         & (pc.field("bbox", "ymin") > bbox[1]) & (pc.field("bbox", "ymax") < bbox[3]) & (pc.field("subtype") == "power"))
    t = d.to_table(columns=["id", "class", "bbox", "height", "source_tags"], filter=f).to_pandas()
    t["tags"] = t.source_tags.astype(str)
    t = t[t.tags.str.contains("wind", case=False)].copy()
    t["lon"] = [(b["xmin"] + b["xmax"]) / 2 for b in t.bbox]
    t["lat"] = [(b["ymin"] + b["ymax"]) / 2 for b in t.bbox]
    return t[["id", "class", "lon", "lat", "height", "tags"]]


def collection(h):
    d = get_json(h)
    return dict(href=h, title=d.get("title"), bbox=d["extent"]["spatial"]["bbox"][0], time=d["extent"]["temporal"]["interval"][0],
                gsd=d.get("gsd"), n=sum(x["rel"] == "item" for x in d["links"]), lic=d.get("license"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--release", default="2026-12-16.0", help="version Overture")
    ap.add_argument("--bbox", type=float, nargs=4, default=[166, -48, 179, -34], help="ouest sud est nord (défaut : NZ)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    t = turbines(a.release, a.bbox)
    t.to_csv(out / "nz_turbines.csv", index=False)
    hrefs = [x["href"][2:] for x in get_json("catalog.json")["links"] if x["rel"] == "child" and "/rgb/" in x["href"]]
    with cf.ThreadPoolExecutor(32) as ex:
        c = list(ex.map(collection, hrefs))
    json.dump(c, open(out / "linz_collections.json", "w"))
    print(len(t), "éoliennes ;", len(c), "collections")
