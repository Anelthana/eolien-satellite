"""Photos aériennes danoises (Skråfoto, 10 cm, datées à la seconde) : les machines dont la production saute étaient-elles de travers ? (docs/protocole_solutions.md, essai 27, seconde étape)

    python scripts/98_danish_photos.py lire --work DOSSIER --quoi essai    # groupes sans saut, pour la mise au point -> DOSSIER/essai.csv
    python scripts/98_danish_photos.py lire --work DOSSIER --quoi sauts    # groupes avec un saut -> results/danemark_photos.csv
    python scripts/98_danish_photos.py juger                               # sans image -> results/danemark_photos_bilan.json

Photos : Klimadatastyrelsen, Skråfoto. L'adresse du catalogue demande une clé gratuite dans l'en-tête « token » (variable DATAFORSYNINGEN_TOKEN, sauf si le réseau l'ajoute).
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
JUMPS, READ, REPORT = (ROOT / "results" / f for f in ("danemark_sauts.csv", "danemark_photos.csv", "danemark_photos_bilan.json"))
API = "https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections/skraafotos{}/items?"
YEARS = 2017, 2019, 2021, 2023, 2025
GSD, SIZE, SLOPE = 0.2, 640, 25  # vignette de 128 m, à 20 cm ; angle de vue maximal (degrés)
GROUND = 20.0  # altitude du sol supposée (m) ; 20 m d'erreur déplacent la machine de 9 m au plus, l'outil la cherche jusqu'à 64 m
TRIAL, BEST = 8, 3  # groupes sans saut lus pour la mise au point ; photos gardées par machine et par année, les plus à la verticale
CONF, SEEN, WINDOW, OTHERS, STOPPED = 0.8, 0.5, 15 * 60, 3, 45  # lecture nette ; machine vue ; secondes entre voisines ; voisines qu'il faut ; au-delà, machine à l'arrêt ou mal lue
ASKEW, STRAIGHT = 8, 4  # degrés : de travers ; droite


def photos(lon, lat, year, cache):
    """Photos à la verticale qui contiennent ce point."""
    f = cache / f"{lon:.5f}_{lat:.5f}_{year}.json"
    if not f.exists():
        q = dict(limit=100, filter=json.dumps({"contains": [{"property": "geometry"}, {"type": "Point", "coordinates": [lon, lat]}]})) | {"filter-lang": "cql-json"}
        head = {"User-Agent": "eolien-research/1.0"} | ({"token": t} if (t := os.environ.get("DATAFORSYNINGEN_TOKEN")) else {})
        with urllib.request.urlopen(urllib.request.Request(API.format(year) + urllib.parse.urlencode(q), headers=head), timeout=60) as r:
            f.write_bytes(r.read())
    return [x for x in json.loads(f.read_text())["features"] if x["properties"]["direction"] == "nadir"]


def camera(p):
    """Formule du catalogue : coordonnées du terrain -> colonne et ligne de la photo (origine en haut à gauche)."""
    R, C, inner = np.reshape(p["pers:rotation_matrix"], (3, 3)), np.array(p["pers:perspective_center"]), p["pers:interior_orientation"]
    size, (cols, rows) = inner["pixel_spacing"][0], inner["sensor_array_dimensions"]
    f, x0, y0 = inner["focal_length"] / size, cols / 2 + inner["principal_point_offset"][0] / size, rows / 2 + inner["principal_point_offset"][1] / size

    def to_pixel(xyz):
        d = (np.asarray(xyz, float) - C) @ R.T
        return x0 - f * d[..., 0] / d[..., 2] - 0.5, rows - (y0 - f * d[..., 1] / d[..., 2]) - 0.5
    return to_pixel, C, (cols, rows)


def chip(item, x, y, z):
    """Vignette nord en haut, redressée au niveau du moyeu : (image, angle de vue)."""
    import cv2
    import rasterio
    from rasterio.windows import Window
    to_pixel, C, (cols, rows) = camera(item["properties"])
    slope = float(np.degrees(np.arctan2(np.hypot(x - C[0], y - C[1]), C[2] - z)))
    if slope > SLOPE:
        return None, slope
    step = (np.arange(SIZE) - SIZE / 2 + 0.5) * GSD
    E, N = np.meshgrid(x + step, y - step)
    u, v = to_pixel(np.stack([E, N, np.full_like(E, z)], -1))
    a, b, c, d = int(u.min()) - 4, int(v.min()) - 4, int(u.max()) + 4, int(v.max()) + 4
    if a < 0 or b < 0 or c > cols or d > rows:
        return None, slope
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT="eolien-research/1.0", GDAL_HTTP_MAX_RETRY=3), rasterio.open("/vsicurl/" + item["assets"]["data"]["href"]) as s:
        k = (c - a) / ((c - a) // 2)
        raw = s.read((1, 2, 3), window=Window(a, b, c - a, d - b), out_shape=(3, (d - b) // 2, (c - a) // 2)).transpose(1, 2, 0)
    q = (d - b) / ((d - b) // 2)
    return cv2.remap(np.ascontiguousarray(raw[..., ::-1]), ((u - a + 0.5) / k - 0.5).astype("float32"), ((v - b + 0.5) / q - 0.5).astype("float32"), cv2.INTER_LINEAR), slope


def read(work, what):
    import cv2
    from pyproj import Transformer

    from eolien.engine import Engine
    m = pd.read_csv(JUMPS, dtype={"gsrn": str})
    has = m.groupby("groupe").retenu.transform("any")
    m = m[has] if what == "sauts" else m[~has & m.groupe.isin(np.random.default_rng(27).permutation(np.unique(m.groupe[~has]))[:TRIAL])]
    m = m.reset_index(drop=True)
    m["lon"], m["lat"] = Transformer.from_crs(25832, 4326, always_xy=True).transform(m.x.to_numpy(), m.y.to_numpy())
    (work / "cat").mkdir(parents=True, exist_ok=True)
    (work / "vues").mkdir(exist_ok=True)
    engine, lock = Engine(threads=2), threading.Lock()

    def one(job):
        t, year = job
        rows = []
        found = photos(t.lon, t.lat, year, work / "cat")
        if what == "sauts":
            found = sorted(found, key=lambda i: np.hypot(*(np.array(i["properties"]["pers:perspective_center"][:2]) - (t.x, t.y))) / i["properties"]["pers:perspective_center"][2])[:BEST]
        for item in found:
            file = work / "vues" / f"{t.gsrn}_{item['id']}.png"
            try:
                im, slope = chip(item, t.x, t.y, GROUND + t.moyeu)
            except Exception as e:  # une photo illisible ne doit pas arrêter les autres ; elle est comptée
                rows.append(dict(gsrn=t.gsrn, annee=year, photo=item["id"], erreur=type(e).__name__))
                continue
            if im is None:
                continue
            cv2.imwrite(str(file), im)
            with lock:
                r = engine.predict([im], GSD)
            rows.append(dict(gsrn=t.gsrn, groupe=t.groupe, annee=year, photo=item["id"], heure=item["properties"]["datetime"], vue=round(slope, 1), lu=round(float(r["yaw"][0]), 1), confiance=round(float(r["conf"][0]), 3), presence=round(float(r["presence"][0]), 3), est=round(float(r["hub"][0][0] - SIZE / 2 + 0.5) * GSD, 1), nord=round(-float(r["hub"][0][1] - SIZE / 2 + 0.5) * GSD, 1)))
        return rows
    with cf.ThreadPoolExecutor(12) as ex:
        out = pd.DataFrame([r for rows in ex.map(one, [(t, y) for t in m.itertuples() for y in YEARS]) for r in rows])
    out.to_csv(READ if what == "sauts" else work / "essai.csv", index=False)
    print(len(m), "machines", len(out), "vues", out.erreur.notna().sum() if "erreur" in out else 0, "erreurs")


def gaps(d):
    """Écart de chaque machine à ses voisines, une valeur par machine et par année."""
    d = d[(d.confiance >= CONF) & (d.presence >= SEEN)].copy()
    d["t"] = pd.to_datetime(d.heure, utc=True, format="mixed").map(lambda t: t.timestamp())
    rows = []
    for (g, year), q in d.groupby(["groupe", "annee"]):
        for r in q.itertuples():
            near = q[(q.gsrn != r.gsrn) & ((q.t - r.t).abs() <= WINDOW)]
            other = near.groupby("gsrn").lu.apply(lambda v: v.iloc[0] + np.median(diff(v, v.iloc[0])))
            if len(other) >= OTHERS:
                mid = other.iloc[0] + np.median(diff(other, other.iloc[0]))
                rows.append(dict(gsrn=r.gsrn, annee=year, jour=r.heure[:10], ecart=float(diff(r.lu, mid + np.median(diff(other, mid))))))
    e = pd.DataFrame(rows).groupby(["gsrn", "annee"]).agg(jour=("jour", "min"), ecart=("ecart", "median")).reset_index()
    return e[e.ecart.abs() <= STOPPED]


def judge():
    m = pd.read_csv(JUMPS, dtype={"gsrn": str})
    e = gaps(pd.read_csv(READ, dtype={"gsrn": str})).merge(m[["gsrn", "mois", "saut", "hasard", "retenu"]].assign(mois=m.mois.str[:7]), on="gsrn")
    rows = []
    for g, q in e.groupby("gsrn"):
        old, new, r = q.ecart[q.jour.str[:7] < q.mois], q.ecart[q.jour.str[:7] > q.mois], q.iloc[0]
        if len(old) >= 2 and len(new):
            a, b = float(old.median()), float(new.median())
            rows.append(dict(gsrn=g, mois=r.mois, saut=r.saut, retenu=bool(r.retenu), avant=a, apres=b, annees=len(old), meme=int((np.sign(old) == np.sign(a)).sum()), gain=np.sign(r.saut) * (abs(a) - abs(b)), change=abs(a - b)))
    t = pd.DataFrame(rows)
    rng, up, kept = np.random.default_rng(27), t.saut.to_numpy() > 0, t.retenu.to_numpy()

    def lead(k):
        return float(np.mean([t.gain[k & s].median() - t.gain[~k & s].median() for s in (up, ~up)]))
    real, luck = lead(kept), []
    for _ in range(5000):
        k = kept.copy()
        for s in (up, ~up):
            k[s] = rng.permutation(k[s])
        luck.append(lead(k))
    far = float(t.change[~kept].quantile(0.95))
    t["prouve"] = up & (t.annees >= 3) & (t.meme >= t.annees - 1) & (t.avant.abs() >= ASKEW) & (t.apres.abs() <= STRAIGHT) & (t.change > far)
    out = dict(jugees=len(t), hausses=int((kept & up).sum()), baisses=int((kept & ~up).sum()), temoins=int((~kept).sum()), avance=round(real, 1), hasard=round((1 + sum(v >= real for v in luck)) / 5001, 4), change_temoins_95=round(far, 1), candidates=t[t.prouve & kept].round(1).to_dict("records"), temoins_qui_passent=int((t.prouve & ~kept).sum()), temoins_en_hausse=int((up & ~kept).sum()))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("lire", "juger"))
    ap.add_argument("--work", type=Path)
    ap.add_argument("--quoi", choices=("essai", "sauts"), default="essai")
    a = ap.parse_args()
    read(a.work, a.quoi) if a.cmd == "lire" else judge()


if __name__ == "__main__":
    main()
