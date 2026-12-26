"""Quatrième essai laser (docs/protocole_laser.md) : photos et relevés laser de l'État estonien, pris le même jour.

Données ouvertes de la Maa- ja Ruumiamet (geoportaal.maaruum.ee). Le dossier --work contient osm.json (éoliennes d'OpenStreetMap, réponse Overpass)
et feuilles.shp (découpage estonien au 1:10 000). Dans l'ordre :

python scripts/51_laser_estonia.py inventaire --work ee   # relevés laser et photos publiés autour de chaque machine
python scripts/51_laser_estonia.py jours --work ee        # jour de vol de chaque relevé, lu dans l'heure GPS de ses premiers points
python scripts/51_laser_estonia.py couples --work ee      # machines dont une photo a été prise le jour du laser -> couples.csv
python scripts/51_laser_estonia.py points --work ee       # points du jour autour de chaque machine -> pts/
python scripts/51_laser_estonia.py vignettes --work ee    # photo du jour, 260 m de côté, ramenée à 50 cm -> ph/

Puis 49_laser_us_exam.py mesurer | heure | lire | comparer, avec --nom laser_estonie --debut 5, et enfin :

python scripts/51_laser_estonia.py bilan --work ee        # chiffres publiés -> results/laser_estonie_bilan.json
"""

import argparse
import datetime as dt
import importlib
import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import laspy
import numpy as np
import pandas as pd
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
US = importlib.import_module("48_laser_us_data")
SITE = "https://geoportaal.maaruum.ee/index.php"
WMS = "https://kaart.maaamet.ee/wms/ajalooline"
COUCHES = dict(tava="aero", mets="mets", madal="asulad")  # type de vol laser -> couche photo de la même campagne
NEAR = 100  # rayon gardé autour d'une machine (m) : les pales vont jusqu'à 82 m
TYPES = "lidar_laz_tava", "ortofoto_eesti_rgb"  # la première liste donne tous les types de relevés


def machines(a):
    T, L = Transformer.from_crs(4326, 3301, always_xy=True), []
    for e in json.loads((a.work / "osm.json").read_text())["elements"]:
        p = e if "lat" in e else e["center"]
        x, y = T.transform(p["lon"], p["lat"])
        L.append(dict(id=e["id"], lon=p["lon"], lat=p["lat"], x=x, y=y, tags=json.dumps(e["tags"], ensure_ascii=False), dalle=f"{int(y // 1000) - 6000:03d}{int(x // 1000):03d}"))
    return pd.DataFrame(L)


def inventaire(a):
    import shapefile

    m = machines(a)
    F = [(s.shape.bbox, next(str(v) for v in s.record if re.fullmatch(r"\d{5}", str(v)))) for s in shapefile.Reader(str(a.work / "feuilles.shp"), encoding="cp1257").iterShapeRecords()]
    m["feuille"] = [next(n for (x0, y0, x1, y1), n in F if x0 <= x < x1 and y0 <= y < y1) for x, y in zip(m.x, m.y)]
    m.to_csv(a.work / "machines.csv", index=False)

    def one(q):
        r = US.web.post(f"{SITE}?lang_id=2&plugin_act=otsing&page_id={662 if q[0] == TYPES[1] else 664}", data=dict(andmetyyp=q[0], kaardiruut=q[1]), timeout=40)
        r.raise_for_status()
        return [(q[1], f) for f in sorted(set(re.findall(r"f=([\w.-]+\.(?:zip|laz))", r.text)))]

    with ThreadPoolExecutor(5) as p:
        L = [r for q in p.map(one, [(TYPES[0], n) for n in m.dalle.unique()] + [(TYPES[1], n) for n in m.feuille.unique()]) for r in q]
    pd.DataFrame(L, columns=["carte", "fichier"]).to_csv(a.work / "fichiers.csv", index=False)


def lien(f):
    n, _, t = f[:-4].split("_")
    return f"{SITE}?lang_id=1&plugin_act=otsing&kaardiruut={n}&andmetyyp=lidar_laz_{t}&dl=1&f={f}&page_id=614"


class Distant(io.RawIOBase):
    """Fichier lu par morceaux sur le serveur."""

    def __init__(self, url):
        self.url, self.pos, self.vus, self.n = url, 0, {}, 1 << 40
        self.lire(0, 65536)

    def lire(self, a, n):
        for d, b in self.vus.items():
            if d <= a < d + len(b):
                return b[a - d : a - d + n]
        r = US.web.get(self.url, headers={"Range": f"bytes={a}-{min(self.n, a + max(n, 65536)) - 1}"}, timeout=40)
        if r.status_code != 206:
            raise OSError(f"{r.status_code} {self.url}")
        self.n, self.vus[a] = int(r.headers["Content-Range"].split("/")[1]), r.content
        return r.content[:n]

    def seekable(self):
        return True

    readable = seekable

    def tell(self):
        return self.pos

    def seek(self, o, w=0):
        self.pos = o + (0, self.pos, self.n)[w]
        return self.pos

    def readinto(self, b):
        x = self.lire(self.pos, min(len(b), self.n - self.pos)) if self.pos < self.n else b""
        b[: len(x)] = x
        self.pos += len(x)
        return len(x)


def jour(f):
    """Jour UTC des premiers points ; vide pour les anciens fichiers, qui ne donnent que l'heure dans la semaine."""
    for _ in range(3):
        try:
            with laspy.open(io.BufferedReader(Distant(lien(f)), 65536), laz_backend=laspy.LazBackend.Lazrs) as r:
                if not r.header.global_encoding.gps_time_type.value:
                    return ""
                return str((dt.datetime(1980, 1, 6) + dt.timedelta(seconds=float(r.read_points(2000).gps_time.min()) + 1e9 - 18)).date())
        except Exception as e:
            echec = e
    return f"echec {type(echec).__name__}"


def jours(a):
    f = pd.read_csv(a.work / "fichiers.csv", dtype=str).fichier
    f = f[f.str.endswith(".laz")]
    with ThreadPoolExecutor(6) as p:
        pd.DataFrame(dict(fichier=f, jour=list(p.map(jour, f)))).to_csv(a.work / "jours.csv", index=False)


def periode(f):
    """Premier et dernier jour de prise de vue, d'après le nom du fichier photo."""
    m = re.search(r"_(\d{4})_(\d\d)_(\d\d)(?:-(\d\d)_(\d\d))?\.zip$", f)
    return (f"{m[1]}-{m[2]}-{m[3]}", f"{m[1]}-{m[4] or m[2]}-{m[5] or m[3]}") if m else ("", "")


def couples(a):
    m, f = pd.read_csv(a.work / "machines.csv", dtype=dict(dalle=str, feuille=str)), pd.read_csv(a.work / "fichiers.csv", dtype=str)
    j = pd.read_csv(a.work / "jours.csv", dtype=str).merge(f, on="fichier").query("jour.str.match(r'\\d{4}-', na=False)", engine="python")
    j["type"] = j.fichier.str.extract(r"_([a-z]+)\.laz")[0]
    p = f[f.fichier.str.contains("RGB_GeoTIFF")].copy()
    p["debut"], p["fin"] = zip(*map(periode, p.fichier))
    c = m.merge(j.rename(columns=dict(carte="dalle", fichier="laser")), on="dalle").merge(p.rename(columns=dict(carte="feuille", fichier="photo")), on="feuille")
    c = c[(c.debut <= c.jour) & (c.jour <= c.fin)]
    c["jour_unique"], c["machine"], c["id"] = c.debut == c.fin, c.id, c.id.astype(str) + "_" + c.jour
    c = c.sort_values("jour_unique", ascending=False).drop_duplicates("id").sort_values("id")
    c.to_csv(a.work / "couples.csv", index=False)
    c[["id", "lon", "lat", "tags"]].to_csv(a.work / "eoliennes.csv", index=False)
    print(c.groupby([c.jour.str[:4], "type", "jour_unique"]).machine.agg(["size", "nunique"]).to_string(), "\n", len(c), "couples,", c.machine.nunique(), "machines")


def points(a):
    """Comme pour les États-Unis (plus de 15 m du sol, plus près de la machine que de toute autre), dans un repère au nord vrai."""
    c, m, N = pd.read_csv(a.work / "couples.csv"), pd.read_csv(a.work / "machines.csv"), Transformer.from_crs(4326, 3301, always_xy=True)
    (a.work / "pts").mkdir(exist_ok=True)

    def one(q):
        f, g = q
        r = US.get(lien(f))
        if r is None:
            return print("absent", f, flush=True)
        p, rng = laspy.read(io.BytesIO(r.content), laz_backend=laspy.LazBackend.Lazrs), np.random.default_rng(0)
        P = np.c_[p.x, p.y, p.z, p.gps_time]
        for w in g.itertuples():
            j0, xn = US.gps0(w.jour), np.array(N.transform(w.lon, w.lat + 1e-3))
            t = np.arctan2(xn[0] - w.x, xn[1] - w.y)  # le nord de la grille n'est pas le nord vrai
            turn = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
            Q = P[(np.abs(P[:, :2] - [w.x, w.y]) < NEAR).all(1)]
            Q[:, :2] = (Q[:, :2] - [w.x, w.y]) @ turn
            h = np.hypot(Q[:, 0], Q[:, 1])
            if (h < 15).sum() < 5:
                continue
            sol = np.percentile(Q[h < 15][:, 2], 5)
            Q = Q[(Q[:, 3] >= j0) & (Q[:, 3] < j0 + 86400) & (Q[:, 2] - sol > 15) & (h < NEAR)]
            V = (m[["x", "y"]].to_numpy() - [w.x, w.y]) @ turn
            for v in V[(np.hypot(*V.T) > 8) & (np.hypot(*V.T) < 2 * NEAR)]:
                Q = Q[np.hypot(Q[:, 0], Q[:, 1]) < np.hypot(*(Q[:, :2] - v).T)]
            if len(Q) >= 25:
                Q = Q if len(Q) <= 20000 else Q[rng.choice(len(Q), 20000, replace=False)]
                np.save(a.work / "pts" / f"{w.id}.npy", np.r_[[[sol, 0, 0, j0]], Q])

    with ThreadPoolExecutor(3) as p:
        list(p.map(one, c.groupby("laser")))


def vignettes(a):
    import cv2
    import rasterio
    from rasterio.transform import from_origin

    (a.work / "ph").mkdir(exist_ok=True)

    def one(w):
        if not (a.work / "pts" / f"{w.id}.npy").exists():
            return
        k = dict(SERVICE="WMS", VERSION="1.1.1", REQUEST="GetMap", LAYERS=f"of{w.jour[:4]}{COUCHES[w.type]}", STYLES="", SRS="EPSG:3301", WIDTH=1200, HEIGHT=1200, FORMAT="image/jpeg")
        r = US.get(WMS, params=k | dict(BBOX=f"{w.x - 150},{w.y - 150},{w.x + 150},{w.y + 150}"))
        im = cv2.imdecode(np.frombuffer(r.content, np.uint8), 1) if r else None
        if im is None or im[80:-80, 80:-80].std() < 5:
            return print("pas de photo", w.id, w.type, flush=True)
        im = cv2.resize(im[80:-80, 80:-80, ::-1], (520, 520), interpolation=cv2.INTER_AREA)  # la mention de l'agence, au bord, est coupée
        with rasterio.open(a.work / "ph" / f"{w.id}.tif", "w", driver="GTiff", width=520, height=520, count=3, dtype="uint8", crs="EPSG:3301",
                           transform=from_origin(w.x - 130, w.y + 130, 0.5, 0.5)) as d:
            d.write(im.transpose(2, 0, 1))

    with ThreadPoolExecutor(4) as p:
        list(p.map(one, pd.read_csv(a.work / "couples.csv").itertuples()))


def bilan(a):
    """Ensemble principal du protocole : photo d'un seul jour, à 10 minutes au plus du laser, passages d'accord à 10° près."""
    E = importlib.import_module("49_laser_us_exam")
    d = pd.read_csv(E.RESULTS / "laser_estonie.csv").merge(pd.read_csv(a.work / "couples.csv")[["id", "machine", "jour_unique", "x", "y"]], on="id")
    d["carre"], stable = (d.x // 2000).astype(int).astype(str) + "_" + (d.y // 2000).astype(int).astype(str), d.etalement <= 10
    main = stable & d.jour_unique & (d.minutes <= 10)
    B, rng = dict(couples=len(d), passages_en_desaccord=int((~stable).sum())), np.random.default_rng(0)

    def mesures(g, e):
        x = g.loc[g[f"statut_{e}"] == "ok", f"ecart_{e}"].abs()
        return dict(acceptees=len(x) / len(g), mediane=x.median(), p90=x.quantile(0.9), plus_de_30=(x > 30).mean(), inversions=(x > 90).mean(),
                    sous_marge=(x <= g.loc[x.index, f"marge90_{e}"]).mean())

    def resume(g, e):
        x = g.loc[g[f"statut_{e}"] == "ok", f"ecart_{e}"].abs()
        r = dict(couples=len(g), machines=int(g.machine.nunique()), carres=int(g.carre.nunique()), acceptees=len(x), plus_de_30=int((x > 30).sum()), inversions=int((x > 90).sum()))
        r["mesures"] = {k: round(float(v), 4) for k, v in mesures(g, e).items()}
        P = [q for _, q in g.groupby("carre")]
        T = pd.DataFrame([mesures(pd.concat([P[k] for k in rng.integers(len(P), size=len(P))], ignore_index=True), e) for _ in range(500)])
        r["intervalle_95"] = {k: [round(float(v), 4) for v in T[k].quantile([0.025, 0.975])] for k in T}
        return r

    for e in E.ESSAIS:
        B[e] = dict(principal=resume(d[main], e), hors_principal=resume(d[stable & ~main], e) if (stable & ~main).any() else None)
        B[e]["par_rayon"] = {str(k): resume(g, e) for k, g in d[main].groupby(pd.cut(d.rayon, E.RAYONS, right=False), observed=True)}
        B[e]["par_annee"] = {k: resume(g, e) for k, g in d[main].groupby(d.jour.str[:4])}
    (E.RESULTS / "laser_estonie_bilan.json").write_text(json.dumps(B, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v["principal"] if isinstance(v, dict) else v for k, v in B.items()}, indent=1, ensure_ascii=False))
    print(d.minutes.describe(percentiles=[0.5, 0.9]).round(1).to_dict())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["inventaire", "jours", "couples", "points", "vignettes", "bilan"])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args()
    globals()[a.etape](a)
