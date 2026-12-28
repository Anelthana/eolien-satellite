"""Le laser aérien de Wallonie contre les photos : axe des nacelles sur l'altitude de surface (docs/protocole_solutions.md, essai 15).

    python scripts/83_wallonia_laser.py lire    # demande les vignettes d'altitude, mesure les axes -> results/pays_laser.csv
    python scripts/83_wallonia_laser.py bilan   # sans image -> results/pays_laser.json

  Altitudes : Service public de Wallonie, CC BY 4.0, relevés de 2013-2014 (1 m) et de 2021-2022 (50 cm). L'image du service donne l'altitude par sa couleur ; elle n'est pas gardée.
"""
import argparse
import importlib.util
import io
import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import offsets
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
OUT, REPORT = ROOT / "results" / "pays_laser.csv", ROOT / "results" / "pays_laser.json"
URL = "https://geoservices.wallonie.be/arcgis/rest/services/RELIEF/{}/MapServer/{}?{}"
SURVEYS = {"2013-2014": ("WALLONIE_MNS_2013_2014", 1.0), "2021-2022": ("WALLONIE_MNS_2021_2022", 0.5)}
HALF, HIGH, REACH, AROUND = 40.0, 30.0, 25.0, 10.0  # demi-côté lu, hauteur au-dessus du sol, distance à la position, rayon gardé autour du centre (m)
AREA, LONG, MINUTES, OTHERS, CLOSE, DATES = (15.0, 150.0), 1.8, 30.0, 3, 20.0, 6
RAMP = {20: (29, 162, 134), 60: (25, 174, 119), 100: (18, 189, 89), 140: (11, 202, 56), 180: (1, 218, 5), 200: (22, 223, 0), 240: (68, 230, 0), 280: (116, 237, 0), 320: (173, 244, 0), 360: (227, 252, 0),
        380: (249, 254, 0), 400: (253, 242, 2), 440: (249, 223, 6), 500: (243, 192, 12), 600: (231, 146, 26), 720: (217, 91, 43)}  # couleur du service selon l'altitude (m) : 260 points demandés un à un ; au-delà de 600 m, prolongé


def sibling(name):
    sys.path.insert(0, str(Path(__file__).parent))
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ask(service, what, **query):
    r = urllib.request.Request(URL.format(service, what, urllib.parse.urlencode(query)), headers={"User-Agent": "eolien-research/1.0"})
    for left in range(4, -1, -1):
        try:
            return urllib.request.urlopen(r, timeout=40).read()
        except OSError:
            if not left:
                raise


def heights(service, step, x, y):
    """Hauteur au-dessus du sol (m) autour d'un point : la couleur la plus proche dans la palette du service donne l'altitude."""
    from PIL import Image
    n = round(2 * HALF / step)
    b = ask(service, "export", bbox=f"{x - HALF},{y - HALF},{x + HALF},{y + HALF}", bboxSR=31370, imageSR=31370, size=f"{n},{n}", format="png32", f="image")
    seen, where = np.unique(np.asarray(Image.open(io.BytesIO(b)).convert("RGB")).reshape(-1, 3), axis=0, return_inverse=True)
    z = np.arange(min(RAMP), max(RAMP) + 1)
    path = np.stack([np.interp(z, list(RAMP), [c[k] for c in RAMP.values()]) for k in range(3)], 1)
    h = z[((seen[:, None] - path[None]) ** 2).sum(2).argmin(1)][where].reshape(n, n).astype(float)
    return h - np.median(h)


def axis(h, step):
    """Grand axe (0 à 180°, sens des aiguilles depuis le haut) de la tache haute la plus grande près du centre, sa surface et son allongement ; None si rien."""
    from scipy import ndimage
    j, i = np.mgrid[:len(h), :h.shape[1]] * step + step / 2 - HALF
    up = (h >= HIGH) & (np.hypot(i, j) <= REACH + AROUND)
    name, n = ndimage.label(ndimage.binary_closing(up, np.ones((3, 3))) | up, np.ones((3, 3)))
    if not n:
        return None
    big = 1 + int(np.argmax(ndimage.sum(up, name, range(1, n + 1))))
    keep = up & (name == big)
    cx, cy = np.median(i[keep]), np.median(j[keep])
    keep &= np.hypot(i - cx, j - cy) <= AROUND
    if np.hypot(cx, cy) > REACH or keep.sum() < 5:
        return None
    w, v = np.linalg.eigh(np.cov(np.stack([i[keep], j[keep]])))
    return float(np.degrees(np.arctan2(v[0, 1], -v[1, 1])) % 180), float(keep.sum() * step * step), float(np.sqrt(w[1] / max(w[0], step * step / 12)))


def flown(x, y):
    """Jour et heure du survol de 2021-2022 (UTC) à cet endroit : milieu et étendue, en minutes depuis 1970."""
    b = ask("LIDAR_MAILLES", "0/query", geometry=f"{x},{y}", geometryType="esriGeometryPoint", inSR=31370, spatialRel="esriSpatialRelIntersects", outFields="DATE_FIRST,DATE_LAST", returnGeometry="false", f="json")
    f = json.loads(b).get("features", [])
    if not f:
        return None, None
    a, z = (f[0]["attributes"][k] / 60000 for k in ("DATE_FIRST", "DATE_LAST"))
    return (a + z) / 2, z - a


def lire(a):
    from pyproj import Transformer

    from eolien.pipeline import grid_to_true
    to = Transformer.from_crs(4326, 31370, always_xy=True)
    d = pd.read_csv(ROOT / "results/pays_lectures.csv.gz", dtype=dict(photo=str))
    d = d[(d.source == "wl") & (d.parc.isin(a.parcs) if a.parcs else True)].drop_duplicates(["parc", "m"]).sort_values(["parc", "m"])

    def one(q):
        name, r = q
        x, y = to.transform(r.lon, r.lat)
        service, step = SURVEYS[name]
        seen = axis(heights(service, step, x, y), step)
        when = flown(x, y) if name == "2021-2022" else (None, None)
        row = dict(releve=name, parc=r.parc, m=r.m, id=r.id, minute=when[0], duree=when[1])
        return row | (dict(axe=round((seen[0] - grid_to_true(to, r.lon, r.lat)) % 180, 1), surface=round(seen[1], 1), allongement=round(seen[2], 2)) if seen else {})
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, [(s, r) for s in SURVEYS for r in d.itertuples()]))
    t = pd.DataFrame(rows)
    t["minute"], t["duree"] = t.minute.astype(float).round(1), t.duree.astype(float).round(1)
    t.to_csv(a.out, index=False)
    print(t.groupby("releve").agg(machines=("m", "size"), taches=("axe", "count")).to_string())


def half(v):
    """Écart d'axes, entre -90 et 90°."""
    return diff(2 * np.asarray(v, float), 0) / 2


def gaps(t):
    """Écart au laser de chaque machine : son axe moins l'axe médian des autres, si elles sont d'accord entre elles."""
    ok, out = t[t.axe.notna() & t.surface.between(*AREA) & (t.allongement >= LONG)], []
    for (name, parc), g in ok.groupby(["releve", "parc"]):
        for r in g.itertuples():
            o = g[g.m != r.m]
            if name == "2021-2022":
                o = o[(o.minute - r.minute).abs() <= MINUTES]
            if len(o) < OTHERS:
                continue
            v = o.axe.to_numpy()
            c = min(v, key=lambda q: np.abs(half(v - q)).sum())
            c += np.median(half(v - c))
            gap = float(half(r.axe - c))
            if (np.abs(half(v - c)) < CLOSE).mean() >= offsets.MIN_SUPPORT and abs(gap) <= offsets.MAX_DEVIATION:
                out.append(dict(releve=name, parc=parc, m=r.m, laser=round(gap, 1), autres=len(o)))
    return pd.DataFrame(out, columns=["releve", "parc", "m", "laser", "autres"])


def bilan(table=OUT):
    more, yearly, old = sibling("78_more_countries"), sibling("67_yearly_photos"), sibling("69_yearly_laser")
    d = yearly.usable(more.dated(pd.read_csv(more.READINGS, dtype=dict(photo=str)).query("source == 'wl'")))
    photo = d.groupby(["parc", "m"]).ecart_outil.agg(dates="size", photo="mean")
    t = pd.read_csv(table)
    g = gaps(t.assign(parc=t.parc + "_wl"))
    laser = g.groupby(["parc", "m"]).agg(laser=("laser", "mean"), releves=("laser", "size"))
    both = photo[photo.dates >= DATES].join(laser, how="inner").reset_index()
    out = dict(machines=int(t.groupby(["parc", "m"]).ngroups), mesures={k: int(v) for k, v in g.groupby("releve").size().items()},
               ecart_type_au_laser={k: round(float(v), 1) for k, v in g.groupby("releve").laser.std().items()}, wallonie=old.compare(both, np.random.default_rng(0)))
    e = pd.read_csv(yearly.READINGS)
    e = yearly.usable(yearly.dated(e[e.source == "nl"]))
    e = e.assign(parc=e.parc.str[:-3]).groupby(["parc", "m"]).ecart_outil.agg(dates="size", photo="mean")
    nl = e[e.dates >= 10].join(old.gaps(pd.read_csv(old.LASER)).groupby(["parc", "m"]).agg(laser=("laser", "median")), how="inner").reset_index()
    cols = ["parc", "photo", "laser"]
    out["reunies"] = old.compare(pd.concat([nl[cols], both[cols]]), np.random.default_rng(0))
    out["critere_27"] = dict(tenu=bool(out["reunies"]["intervalle_95"][0] > 0))
    out["parc_du_critere_24"] = [dict(machine=int(r.m), releve=r.releve, laser=r.laser, photo=round(float(photo.photo.get((r.parc, r.m), np.nan)), 1)) for r in g[g.parc == "049_0027_wl"].itertuples()]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "bilan"])
    ap.add_argument("--parcs", nargs="*", default=[], help="« lire » : seulement ces parcs")
    ap.add_argument("--out", type=Path, default=OUT)
    A = ap.parse_args()
    if A.etape == "lire":
        lire(A)
    else:
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(B, indent=1, ensure_ascii=False))
