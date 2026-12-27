"""Cinquième essai laser (docs/protocole_laser.md) : photos et relevés laser des préfectures japonaises de Shizuoka et d'Ishikawa.

Données ouvertes (CC BY 4.0) lues sur Amazon S3, sans compte. Positions des machines : Overture Maps (OpenStreetMap). Dans l'ordre :

python scripts/59_laser_japan.py inventaire --work jp    # machines dont la dalle a une photo et un relevé laser -> machines.csv, fichiers.csv
python scripts/59_laser_japan.py telecharger --work jp   # ces dalles, 25 Go -> brut/
python scripts/59_laser_japan.py points --work jp        # points autour de chaque machine, un couple par jour de vol -> pts/, couples.csv
python scripts/59_laser_japan.py vignettes --work jp     # photo, 260 m de côté, ramenée à 50 cm -> ph/
"""

import argparse
import datetime as dt
import importlib
import io
import re
import shutil
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from itertools import repeat
from pathlib import Path
from types import SimpleNamespace

import laspy
import numpy as np
import pandas as pd
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
US = importlib.import_module("48_laser_us_data")
SHIZUOKA, JAPON = "https://virtual-shizuoka.s3.ap-northeast-1.amazonaws.com/", "https://japan-pointcloud.s3.ap-northeast-1.amazonaws.com/"
# campagne : seau, zone du plan japonais, dossier laser, dossier photo, emprise des machines (ouest, sud, est, nord)
CAMPAGNES = dict(shizuoka2019=(SHIZUOKA, 8, "2019/LP/Ground/", "2019/LP/Ortho/", (137.4, 34.5, 139.2, 35.7)),
                 shizuoka2020=(SHIZUOKA, 8, "2020/LP/Ground/", "2020/LP/Ortho/", (137.4, 34.5, 139.2, 35.7)),
                 shizuoka2021=(SHIZUOKA, 8, "2021/LP/Original/", "2021/LP/Ortho/", (137.4, 34.5, 139.2, 35.7)),
                 shizuoka2025=(SHIZUOKA, 8, "2025/ALB/Original/", "2025/ALB/Ortho/", (137.4, 34.5, 139.2, 35.7)),
                 ishikawa=(JAPON, 7, "Ishikawa/2024/01/LP/Original/LAS/07/", "Ishikawa/2024/01/LP/Ortho/TIFF/07/", (136.2, 36.0, 137.5, 37.7)))
NEAR, COTE, JST = 100, 260, 9 * 3600  # rayon gardé (m), côté de la photo (m), heure du Japon (s)


def dalle(e, n, zone):
    """Feuille au 1:500 du plan japonais, 400 m sur 300 m, qui contient ce point."""
    r, c = 300000 - n, e + 160000
    return f"{zone:02d}" + chr(65 + int(r // 30000)) + chr(65 + int(c // 40000)) + f"{int(r % 30000 // 3000)}{int(c % 40000 // 4000)}{int(r % 3000 // 300)}{int(c % 4000 // 400)}"


def autour(e, n, zone, d):
    return sorted({dalle(e + i, n + j, zone) for i in (-d, 0, d) for j in (-d, 0, d)})


def feuille(d):
    """La même au 1:2500 (2 km sur 1,5 km), autre découpage des photos d'Ishikawa."""
    return d[:6] + str(1 + 2 * (int(d[6]) >= 5) + (int(d[7]) >= 5))


def liste(seau, prefixe):
    K, tok = [], {}
    while True:
        r = US.get(seau, params={"list-type": 2, "prefix": prefixe, **tok}).text
        K += re.findall(r"<Key>([^<]+)</Key>", r)
        m = re.search(r"<NextContinuationToken>([^<]+)", r)
        if not m:
            return K
        tok = {"continuation-token": m[1]}


def archive(url):
    EE = importlib.import_module("51_laser_estonia")
    return zipfile.ZipFile(io.BufferedReader(EE.Distant(url), 1 << 20))


def dalles(c, besoin):
    """Adresse et membre de chaque dalle utile : un zip par dalle à Shizuoka, une cinquantaine de dalles par zip à Ishikawa."""
    seau, _, *dossiers, _ = CAMPAGNES[c]

    def membres(u):
        with archive(u) as z:
            return [(Path(n).stem.upper(), u, n) for n in z.namelist() if n.lower().endswith((".las", ".tif"))]

    L = []
    for quoi, p in zip(("laser", "photo"), dossiers):
        with ThreadPoolExecutor(16) as ex:
            if seau == SHIZUOKA:
                K = ex.map(liste, repeat(seau), [f"{p}{s[:2]}/{s[2:4]}/{s[4:6]}/" for s in sorted({d[:6] for d in besoin})])
                R = [(Path(k).stem.upper(), seau + k, "") for q in K for k in q]
            else:
                R = [r for q in ex.map(membres, [seau + k for k in liste(seau, p) if k.endswith(".zip")]) for r in q]
        L += [(c, quoi, *r) for r in R if r[0] in besoin | {feuille(d) for d in besoin}]
    return L


def inventaire(a):
    a.work.mkdir(exist_ok=True)
    S, M, F = importlib.import_module("00_index_sources"), [], []
    lieux = {b: S.turbines(a.release, b) for b in {c[4] for c in CAMPAGNES.values()}}
    for c, (_, zone, _, _, b) in CAMPAGNES.items():
        m = lieux[b][["id", "lon", "lat", "tags"]].copy()
        m["x"], m["y"] = Transformer.from_crs(4326, 6668 + zone, always_xy=True).transform(m.lon.to_numpy(), m.lat.to_numpy())
        m["campagne"], m["dalle"] = c, [dalle(x, y, zone) for x, y in zip(m.x, m.y)]
        L = pd.DataFrame(dalles(c, {d for x, y in zip(m.x, m.y) for d in autour(x, y, zone, COTE / 2)}), columns=["campagne", "quoi", "dalle", "url", "membre"])
        nom = {q: set(g.dalle) for q, g in L.groupby("quoi")}
        m["utile"] = [d in nom["laser"] and (d in nom["photo"] or feuille(d) in nom["photo"]) for d in m.dalle]
        utile = {q for x, y in m.loc[m.utile, ["x", "y"]].to_numpy() for d in autour(x, y, zone, COTE / 2) for q in (d, feuille(d))}
        M.append(m)
        F.append(L[L.dalle.isin(utile)])
        print(c, len(m), "machines dans l'emprise,", m.utile.sum(), "avec photo et laser,", len(F[-1]), "fichiers", flush=True)
    pd.concat(M).to_csv(a.work / "machines.csv", index=False)
    pd.concat(F).to_csv(a.work / "fichiers.csv", index=False)


def lignes(d):
    return [SimpleNamespace(**r) for r in d.to_dict("records")]


def chemin(a, f):
    return a.work / "brut" / f"{f.campagne}_{f.quoi}_{f.dalle}{Path(str(f.membre)).suffix.lower() if f.membre else '.zip'}"


def telecharger(a):
    (a.work / "brut").mkdir(exist_ok=True)

    def un(f):
        p = chemin(a, f)
        if p.exists():
            return
        q = p.with_suffix(".part")
        if f.membre:
            with archive(f.url) as z:
                for n in [f.membre] + [n for n in z.namelist() if f.quoi == "photo" and n.lower() == f.membre.lower()[:-3] + "tfw"]:
                    with z.open(n) as r, open(q, "wb") as w:
                        shutil.copyfileobj(r, w, 1 << 20)
                    q.rename(p.with_suffix(Path(n).suffix.lower()))
        else:
            for k in range(4):
                try:
                    with US.web.get(f.url, stream=True, timeout=40) as r, open(q, "wb") as w:
                        r.raise_for_status()
                        shutil.copyfileobj(r.raw, w, 1 << 20)
                    if q.stat().st_size == int(r.headers["Content-Length"]):
                        break
                except OSError:
                    if k == 3:
                        raise
            q.rename(p)

    F = pd.read_csv(a.work / "fichiers.csv", keep_default_na=False)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(un, F.itertuples()))


def ouvrir(p, fin):
    if p.suffix != ".zip":
        return open(p, "rb")
    z = zipfile.ZipFile(p)
    return z.open(next(n for n in z.namelist() if n.lower().endswith(fin)))


def une(job):
    """Points d'une machine, comme pour les essais précédents : plus de 15 m du sol, plus près d'elle que de toute autre, dans un repère au nord vrai."""
    a, w, F, voisines, zone = job
    t0 = np.array(Transformer.from_crs(4326, 6668 + zone, always_xy=True).transform(w.lon, w.lat + 1e-3)) - [w.x, w.y]
    t, L = np.arctan2(*t0), []
    turn = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
    for f in F:
        with ouvrir(chemin(a, f), ".las") as h, laspy.open(h) as r:
            (sx, sy, _), (ox, oy, _) = r.header.scales, r.header.offsets
            for p in r.chunk_iterator(2_000_000):
                p = p[(np.abs(p.X - (w.x - ox) / sx) < NEAR / sx) & (np.abs(p.Y - (w.y - oy) / sy) < NEAR / sy)]
                L.append(np.c_[np.c_[p.x - w.x, p.y - w.y] @ turn, p.z, p.gps_time])
    Q = np.concatenate(L) if L else np.empty((0, 4))
    h = np.hypot(Q[:, 0], Q[:, 1])
    if (h < 15).sum() < 5:
        return []
    sol = np.percentile(Q[h < 15][:, 2], 5)
    Q = Q[(Q[:, 2] - sol > 15) & (h < NEAR)]
    for v in voisines @ turn:
        Q = Q[np.hypot(Q[:, 0], Q[:, 1]) < np.hypot(*(Q[:, :2] - v).T)]
    # jour du Japon : date complète, ou seulement jour de la semaine quand l'heure GPS repart de zéro chaque dimanche
    j, semaine, rng, C = np.floor((Q[:, 3] - 18 + JST + 1e9) / 86400) if len(Q) and Q[0, 3] > 604800 * 2 else np.floor((Q[:, 3] - 18 + JST) / 86400), len(Q) and Q[0, 3] <= 604800 * 2, np.random.default_rng(0), []
    for d in np.unique(j):
        q = Q[j == d]
        if len(q) < 25:
            continue
        date = "" if semaine else str((dt.datetime(1980, 1, 6) + dt.timedelta(days=float(d))).date())
        j0, i = d * 86400 + 18 if semaine else US.gps0(date), f"{w.id[:13]}_{w.campagne}_{int(d) % 7 if semaine else date}"
        q = q if len(q) <= 20000 else q[rng.choice(len(q), 20000, replace=False)]
        np.save(a.work / "pts" / f"{i}.npy", np.r_[[[sol, 0, 0, j0]], q])
        C.append(dict(id=i, machine=w.id, campagne=w.campagne, lon=w.lon, lat=w.lat, x=w.x, y=w.y, dalle=w.dalle, jour=date, semaine=int(d) % 7 if semaine else "", tags=w.tags))
    return [c | dict(jours=len(C)) for c in C]


def points(a):
    (a.work / "pts").mkdir(exist_ok=True)
    M, F, J = pd.read_csv(a.work / "machines.csv"), pd.read_csv(a.work / "fichiers.csv", keep_default_na=False), []
    F = F[F.quoi == "laser"]
    for c, m in M[M.campagne.isin(a.campagne)].groupby("campagne"):
        zone, f = CAMPAGNES[c][1], F[F.campagne == c]
        for w in lignes(m[m.utile]):
            v = m[["x", "y"]].to_numpy() - [w.x, w.y]
            J.append((a, w, lignes(f[f.dalle.isin(autour(w.x, w.y, zone, NEAR))]), v[(np.hypot(*v.T) > 8) & (np.hypot(*v.T) < 2 * NEAR)], zone))
    with ProcessPoolExecutor(4) as ex:
        C = pd.DataFrame([r for q in ex.map(une, J) for r in q])
    if (a.work / "couples.csv").exists():  # une campagne après l'autre, pour libérer le disque
        C = pd.concat([o := pd.read_csv(a.work / "couples.csv", keep_default_na=False), C[~C.id.isin(o.id)]])
    C.to_csv(a.work / "couples.csv", index=False)
    print(len(J), "machines,", len(C), "couples\n", C.groupby(["campagne", "jour", "semaine", "jours"]).machine.nunique().to_string())


def vignettes(a):
    import cv2
    import rasterio
    from rasterio.transform import from_origin

    (a.work / "ph").mkdir(exist_ok=True)
    F = pd.read_csv(a.work / "fichiers.csv", keep_default_na=False)
    F = F[F.quoi == "photo"]

    def une_photo(w):
        zone, im, px = CAMPAGNES[w.campagne][1], None, 0
        noms = {q for d in autour(w.x, w.y, zone, COTE / 2) for q in (d, feuille(d))}
        for f in F[(F.campagne == w.campagne) & F.dalle.isin(noms)].itertuples():
            p = chemin(a, f)
            with ouvrir(p, ".tfw") if p.suffix == ".zip" else open(p.with_suffix(".tfw"), "rb") as h:
                px, _, _, _, x0, y0 = map(float, h.read().split())
            with ouvrir(p, ".tif") as h, rasterio.open(io.BytesIO(h.read())) as s:
                n = round(COTE / px)
                im = np.zeros((n, n, 3), np.uint8) if im is None else im
                i, j = round((x0 - px / 2 - (w.x - COTE / 2)) / px), round(((w.y + COTE / 2) - (y0 + px / 2)) / px)  # colonne et ligne du coin de la dalle
                c0, r0, c1, r1 = max(0, i), max(0, j), min(n, i + s.width), min(n, j + s.height)
                if c1 > c0 and r1 > r0:
                    im[r0:r1, c0:c1] = s.read(window=((r0 - j, r1 - j), (c0 - i, c1 - i)))[:3].transpose(1, 2, 0)
        if im is None or im.std() < 5:
            return print("pas de photo", w.id, flush=True)
        im = cv2.resize(im, (520, 520), interpolation=cv2.INTER_AREA)
        with rasterio.open(a.work / "ph" / f"{w.id}.tif", "w", driver="GTiff", width=520, height=520, count=3, dtype="uint8", crs=f"EPSG:{6668 + zone}",
                           transform=from_origin(w.x - COTE / 2, w.y + COTE / 2, 0.5, 0.5)) as d:
            d.write(im.transpose(2, 0, 1))

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(une_photo, pd.read_csv(a.work / "couples.csv").itertuples()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["inventaire", "telecharger", "points", "vignettes"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--campagne", nargs="*", default=list(CAMPAGNES), choices=list(CAMPAGNES), help="étape points : seulement celles-ci")
    ap.add_argument("--release", default="2026-12-16.0", help="diffusion Overture Maps")
    a = ap.parse_args()
    globals()[a.etape](a)
