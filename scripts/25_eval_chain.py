"""La chaîne de production, de bout en bout, sur les images satellite annotées.

``scenes`` reconstitue une scène géoréférencée par prise de vue à partir des vignettes de 440 m, et deux manifestes : avec et sans
angle de visée. On les lit par la commande livrée, quelle que soit sa version :
    eolien run --manifest <dossier>/lot_angle.csv --out <sorties>
``noter`` compare des dossiers de sorties aux azimuts annotés, toutes prises confondues.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from rasterio.windows import Window

from eolien.fusion import diff
from eolien.pipeline import grid_to_true, utm_epsg

G = 0.25  # pas des vignettes, m


def scenes(a):
    out, lots = Path(a.out), []
    out.mkdir(parents=True, exist_ok=True)
    d = pd.concat([pd.read_csv(f, dtype={"catalog": str}) for f in a.labels])
    d = d[d.split.isin(a.split)]
    there = np.array([(Path(a.chips) / f).exists() for f in d.file])
    print(f"{there.sum()} vignettes sur {len(d)}")
    d, g = d[there], max(a.gsd, G)
    for c, q in d.groupby("catalog"):
        epsg = utm_epsg(q.lon.iloc[0], q.lat.iloc[0])
        t = Transformer.from_crs(4326, epsg, always_xy=True)
        x, y = t.transform(q.lon.values, q.lat.values)
        x0, y1 = np.floor(x.min() - 230), np.ceil(y.max() + 230)
        w, h, truth = int((x.max() + 230 - x0) / g) + 1, int((y1 - y.min() + 230) / g) + 1, []
        with rasterio.open(out / f"{c}.tif", "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs=f"EPSG:{epsg}", tiled=True,
                           transform=from_origin(x0, y1, g, g), compress="deflate", zlevel=1, SPARSE_OK=True, BIGTIFF="IF_SAFER") as o:
            for px, py, r in zip(x, y, q.itertuples(), strict=True):
                im = cv2.imread(f"{a.chips}/{r.file}")
                if g > G:  # flou d'optique, puis sous-échantillonnage
                    im = cv2.resize(cv2.GaussianBlur(im, (0, 0), 0.42 * g / G), None, fx=G / g, fy=G / g, interpolation=cv2.INTER_AREA)
                n, mid = im.shape[0], (520 if r.split == "oblique" else 320) - 0.5  # centre des vignettes annotées
                at = Window(round((px - x0) / g - n / 2), round((y1 - py) / g - n / 2), n, n)
                o.write(np.maximum(im[..., ::-1].transpose(2, 0, 1), 1), window=at)
                truth.append(dict(id=f"{r.k}_{int(r.turbine)}", lon=r.lon, lat=r.lat, etat=r.status, east=(r.hx - mid) * G, north=(mid - r.hy) * G,
                                  vrai=(r.yaw - grid_to_true(t, r.lon, r.lat)) % 360 if r.status == "ok" else np.nan))
        pd.DataFrame(truth).to_csv(out / f"{c}.csv", index=False)
        r = q.iloc[0]
        lots.append(dict(scene=f"{c}.tif", positions=f"{c}.csv", off_nadir=r.off_nadir, view_azimuth=r.view_az, acquired=r.datetime.replace(" ", "T"),
                         split=r.split))
    lots = pd.DataFrame(lots)
    lots.to_csv(out / "lot_angle.csv", index=False)
    lots.drop(columns=["off_nadir", "view_azimuth"]).to_csv(out / "lot_sans.csv", index=False)
    print(len(lots), "scènes")


def load(folder, truth):
    """Sorties d'un passage de la chaîne, avec l'azimut annoté."""
    T = []
    for f in sorted(Path(folder).glob("*.csv")):
        r, t = (pd.read_csv(p, dtype={"id": str}) for p in (f, Path(truth) / f.name))
        T.append(r.merge(t[["id", "vrai", "etat", "east", "north"]], on="id").assign(prise=f.stem))
    d = pd.concat(T, ignore_index=True)
    d["err"] = np.abs(diff(d.yaw_deg, d.vrai))
    return d[d.etat == "ok"]


def note(d):
    """Une machine sans azimut compte comme une erreur dans les parts, jamais dans les médianes."""
    ok, far = d[d.status == "ok"], np.hypot(d.hub_east_m - d.east, d.hub_north_m - d.north)
    r = dict(n=len(d), lues=int(d.err.notna().sum()), mediane=d.err.median(), sous_10=(d.err <= 10).mean(), inversions=(d.err > 150).mean(),
             moyeu_sous_5m=(far < 5).mean(), acceptees=len(ok), acceptees_mediane=ok.err.median(), acceptees_sous_10=(ok.err <= 10).mean(),
             acceptees_plus_30=int((ok.err > 30).sum()), acceptees_inversees=int((ok.err > 150).sum()), couverture_90=(np.abs((ok.err + 90) % 180 - 90) <= ok.half_width_90_deg).mean())
    if "machine_yaw_deg" in d:
        for k, c in (("machine", "machine_yaw_deg"), ("ombre", "shadow_yaw_deg")):
            e = np.abs(diff(d[c].astype(float), d.vrai))
            r[k] = dict(lues=int(e.notna().sum()), mediane=round(float(e.median()), 1), plus_30=int((e > 30).sum()))
    return {k: round(float(v), 3) if isinstance(v, float) else v for k, v in r.items()}


def noter(a):
    res, part = {}, pd.read_csv(Path(a.verite) / "lot_angle.csv", dtype=str).assign(prise=lambda q: q.scene.str[:-4]).set_index("prise").split
    for f in a.sorties:
        d = load(f, a.verite)
        res[Path(f).name] = dict(toutes=note(d), **{k: note(d[d.prise.map(part) == k]) for k in part.unique()})
        for k, v in res[Path(f).name].items():
            print(Path(f).name, k, json.dumps(v, ensure_ascii=False))
        for _, r in d[(d.status == "ok") & (d.err > 30)].iterrows():
            print(f"   acceptée à tort : {r.prise} {r.id}, lu {r.yaw_deg:.0f}°, annoté {r.vrai:.0f}°, confiance {r.confidence:.2f}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")


ap = argparse.ArgumentParser(description=__doc__)
sub = ap.add_subparsers(required=True)
p = sub.add_parser("scenes")
p.add_argument("--chips", required=True, help="vignettes de 440 m à 0,25 m (12_fetch_maxar.py)")
p.add_argument("--labels", nargs="+", default=["data/real_labels_satellite.csv", "data/real_labels_oblique.csv"])
p.add_argument("--split", nargs="+", default=["dev"], help="dev, test, oblique")
p.add_argument("--gsd", type=float, default=G, help="résolution simulée, m")
p.add_argument("--out", required=True)
p.set_defaults(fn=scenes)
p = sub.add_parser("noter")
p.add_argument("sorties", nargs="+")
p.add_argument("--verite", required=True, help="dossier écrit par « scenes »")
p.add_argument("--out")
p.set_defaults(fn=noter)
a = ap.parse_args()
a.fn(a)
