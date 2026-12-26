"""Images libres pour l'apprentissage (docs/protocole_libre.md), dans la forme attendue par 41_label_world.py.

  tirage      éoliennes USWTDB hors des zones d'examen, réunies en carrés de 1,2 km, et leurs photos NAIP -> naip/scenes.csv
  photos      découpe ces carrés dans les photos NAIP (domaine public) -> naip/tif
  heure       heure de chaque photo d'après l'ombre des mâts -> naip/heures.csv
  satellite   tuiles Satellogic autour des vues de results/satellogic_vues.csv, réunies par prise -> satellogic_train et satellogic_exam
  mosaiques   réunit ces tuiles ; images.csv, vent.csv (vide), positions et manifeste sc_<part>/lot.csv
  scenes      la même chose pour les photos NAIP datées
"""
import argparse
import concurrent.futures as cf
import hashlib
import io
import json
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

USWTDB = "https://zenodo.org/api/records/23094856/files/usgsuswtdb-2019-01.zip/content"
EARTHVIEW = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/"
STAC = "https://planetarycomputer.microsoft.com/api/"
CELL, HALF = 1200.0, 700.0  # carré de tirage et demi-côté de la photo découpée, en mètres
SMALL = 40.0  # diamètre de rotor : au-dessous, petite machine
NEAR = [(0.0, 0.0)] + [(i, j) for i in np.arange(-4, 4.1, 2) for j in np.arange(-4, 4.1, 2) if i or j]
web = requests.Session()


def get(url, **k):
    for i in range(5):
        try:
            r = web.request("POST" if "json" in k else "GET", url, timeout=60, headers={"User-Agent": "eolien-research/1.0"}, **k)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(1 + 2 * i)
    raise RuntimeError(url)


def far(lon, lat, X, km):
    """Vrai pour chaque point à plus de ``km`` de tous les points ``X`` (lon, lat)."""
    from scipy.spatial import cKDTree

    def ball(p):
        a, b = np.radians(p).T
        return 6371 * np.c_[np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)]
    return cKDTree(ball(np.asarray(X, float))).query(ball(np.c_[lon, lat]))[0] > km


def machines(a):
    f = a.work / "uswtdb.csv"
    if not f.exists():
        z = zipfile.ZipFile(io.BytesIO(get(USWTDB).content))
        n = next(n for n in z.namelist() if n.lower().endswith(".csv") and "uswtdb" in n.lower())
        f.write_bytes(z.read(n))
    t = pd.read_csv(f, encoding="latin-1").rename(columns=dict(xlong="lon", ylat="lat", t_rd="rotor", t_hh="moyeu"))
    return t[["case_id", "t_state", "p_year", "rotor", "moyeu", "lon", "lat"]]


def tirage(a):
    t = machines(a)
    laser = pd.read_csv("results/laser_us.csv")
    world = pd.read_csv(a.fmow).groupby("lieu_id")[["lon", "lat"]].median()
    t = t[far(t.lon, t.lat, laser[["lon", "lat"]], 15) & far(t.lon, t.lat, world, 10)].copy()
    t["cy"] = np.floor(t.lat * 111320 / CELL).astype(int)
    t["cx"] = np.floor(t.lon * 111320 * np.cos(np.radians((t.cy + 0.5) * CELL / 111320)) / CELL).astype(int)
    c = t.assign(petite=t.rotor < SMALL).groupby(["cy", "cx"]).agg(n=("lon", "size"), petites=("petite", "sum"), lon=("lon", "mean"), lat=("lat", "mean"),
                                                                 annee=("p_year", "max"), rotor=("rotor", "median")).reset_index()
    rng = np.random.default_rng(0)
    small, big = c[c.petites >= 3], c[(c.petites == 0) & (c.rotor >= SMALL)]
    big = big.iloc[rng.permutation(len(big))[:a.grandes]]
    print(len(t), "machines utilisables ; carrés à petites machines", len(small), "avec", int(small.petites.sum()), "; grands tirés", len(big), "avec", int(big.n.sum()))
    c = small.assign(vues=99) if a.petites else pd.concat([small.assign(vues=a.annees), big.assign(vues=1)])
    c = c.reset_index(drop=True)
    c["bloc"] = np.floor(c.lon * 2).astype(int).astype(str) + "_" + np.floor(c.lat * 2).astype(int).astype(str)

    def photos(g):
        body = dict(collections=["naip"], bbox=[g.lon.min() - 0.01, g.lat.min() - 0.01, g.lon.max() + 0.01, g.lat.max() + 0.01], limit=1000)
        out, url = [], STAC + "stac/v1/search"
        while True:
            r = get(url, json=body).json()
            out += [(q["properties"]["datetime"][:10], q["properties"].get("gsd"), *q["bbox"], q["assets"]["image"]["href"]) for q in r["features"]]
            nxt = next((k for k in r.get("links", []) if k["rel"] == "next"), None)
            if not nxt:
                return g, out
            body = nxt.get("body", body)
    rows = []
    with cf.ThreadPoolExecutor(8) as ex:
        for g, P in ex.map(photos, [g for _, g in c.groupby("bloc")]):
            P = pd.DataFrame(P, columns=["jour", "gsd", "x0", "y0", "x1", "y1", "url"])
            for q in g.itertuples():
                mx, my = HALF / 111320 / np.cos(np.radians(q.lat)), HALF / 111320
                p = P[(P.x0 < q.lon - mx) & (P.x1 > q.lon + mx) & (P.y0 < q.lat - my) & (P.y1 > q.lat + my) & (P.jour.str[:4].astype(int) > (q.annee if q.annee > 0 else 0))]
                p = p.drop_duplicates("jour")
                for r in p.iloc[rng.permutation(len(p))[:q.vues]].itertuples():
                    rows.append(dict(cy=q.cy, cx=q.cx, lon=q.lon, lat=q.lat, n=q.n, petites=q.petites, jour=r.jour, gsd=r.gsd, url=r.url))
    R = pd.DataFrame(rows)
    R["file"] = [f"n_{y}_{x}_{j.replace('-', '')}.jpg" for y, x, j in zip(R.cy, R.cx, R.jour, strict=True)]
    R = R[R.gsd > 0.45]  # à 30 cm, quatre fois plus d'octets pour rien : les réseaux lisent à 40 et 80 cm
    if a.petites:
        R = R[~R.file.isin(pd.read_csv(a.work / "naip/images.csv").file)]
    a.naip.mkdir(exist_ok=True)
    R.to_csv(a.naip / "scenes.csv", index=False)
    t.to_csv(a.naip / "machines.csv", index=False)
    print(len(R), "photos ; vues de machines", int(R.n.sum()), "dont petites", int(R.petites.sum()))


def photos(a):
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window
    R, out = pd.read_csv(a.naip / "scenes.csv"), a.naip / "tif"
    out.mkdir(exist_ok=True)
    token = get(STAC + "sas/v1/token/naip").json()["token"]
    curl = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="90", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_MULTIRANGE="YES", GDAL_CACHEMAX=256, CPL_VSIL_CURL_CACHE_SIZE="16000000")

    def one(r):
        f = out / (r.file[:-4] + ".tif")
        if f.exists():
            return 1
        for k in range(3):
            try:
                with rasterio.Env(**curl), rasterio.open(f"/vsicurl/{r.url}?{token}") as s:
                    n = round(2 * HALF / s.res[0])
                    i, j = s.index(*Transformer.from_crs(4326, s.crs, always_xy=True).transform(r.lon, r.lat))
                    w = Window(j - n // 2, i - n // 2, n, n)
                    im, p = s.read((1, 2, 3), window=w, boundless=True), dict(crs=s.crs, transform=s.window_transform(w))
                with rasterio.open(f.with_suffix(".part"), "w", driver="GTiff", width=n, height=n, count=3, dtype="uint8", compress="jpeg", jpeg_quality=95, photometric="ycbcr", tiled=True, **p) as d:
                    d.write(im)
                f.with_suffix(".part").rename(f)
                return 1
            except rasterio.errors.RasterioError:
                time.sleep(1 + k)
        return 0
    with cf.ThreadPoolExecutor(24) as ex:
        print(len(R), "photos, obtenues :", sum(ex.map(one, R.itertuples())))


def score(job):
    """Contraste moyen des ombres de mât d'une photo pour chaque heure essayée : le calcul de 49_laser_us_exam.py, photo lue une seule fois."""
    import rasterio
    from pyproj import Transformer
    from scipy.ndimage import map_coordinates

    from eolien.sun import sun
    f, day, M = job
    noon = datetime.fromisoformat(day) + timedelta(hours=12 - M[0][0] / 15)
    times = [(noon + timedelta(minutes=int(k))).replace(tzinfo=UTC) for k in range(-300, 301, 6)]
    try:
        with rasterio.open(f) as s:
            im, T, inv = s.read().astype(float).mean(0), Transformer.from_crs(4326, s.crs, always_xy=True), ~s.transform
    except rasterio.errors.RasterioError:
        return None
    common, free = np.zeros((1, len(times))), np.zeros(len(times))
    for lon, lat, h in M:
        x0, y0 = T.transform(lon, lat)
        xn, yn = T.transform(lon, lat + 1e-3)
        g, P = np.arctan2(xn - x0, yn - y0), np.array([sun(t, lon, lat)[:2] for t in times])
        up, b = P[:, 1] >= 8, np.radians(P[:, 0] + 180)[:, None]
        u = np.linspace(0.25, 0.95, 30) * np.minimum(h / np.tan(np.radians(np.maximum(P[:, 1], 8))), 130)[:, None]
        # une petite ombre fait un à deux mètres de large : la position publiée ne suffit pas, on essaie aussi tout autour, à 4 m près
        D = np.array(NEAR if h < 40 else NEAR[:1])[:, :, None, None]

        def grey(k, b=b, u=u, D=D, g=g, x0=x0, y0=y0):
            e, n = D[:, 0] + u * np.sin(b) + k * np.cos(b), D[:, 1] + u * np.cos(b) - k * np.sin(b)
            c, r = inv * (x0 + e * np.cos(g) + n * np.sin(g), y0 - e * np.sin(g) + n * np.cos(g))
            return map_coordinates(im, [r - 0.5, c - 0.5], order=1, mode="nearest")
        S = np.clip(np.minimum(grey(4), grey(-4)) - grey(0), -15, 25).mean(2)
        common, free = common + np.where(up, S, -99.0), free + np.where(up, S.max(0), -99.0)  # décalage commun à la photo, ou propre à chaque machine
    return common.max(0), len(M), free, [t.isoformat() for t in times]


def heure(a):
    R, T = pd.read_csv(a.naip / "scenes.csv"), pd.read_csv(a.naip / "machines.csv")
    G, rng, jobs = {k: g for k, g in T.groupby(["cy", "cx"])}, np.random.default_rng(0), []
    for r in R.itertuples():
        g = G[r.cy, r.cx]
        g = g.iloc[rng.permutation(len(g))[:30 if a.petites else 12]]
        jobs.append((str(a.naip / "tif" / (r.file[:-4] + ".tif")), r.jour, [(x, y, h if h > 10 else 25.0) for x, y, h in zip(g.lon, g.lat, g.moyeu.fillna(0), strict=True)]))
    with cf.ProcessPoolExecutor(a.workers) as ex:
        S = list(ex.map(score, jobs, chunksize=8))
    out = []
    R["bloc"] = R.url  # une même photo : une même heure, à quelques minutes près
    for _, g in R.groupby("bloc"):
        k = [i for i in g.index if S[i] is not None]
        if not k:
            continue
        s, n = sum(S[i][0] for i in k), sum(S[i][1] for i in k)
        b = int(np.argmax(s))
        other = np.delete(s, range(max(0, b - 4), min(len(s), b + 5))).max()
        out += [dict(file=R.file[i], utc=S[i][3][b], contraste=s[b] / n, avance=(s[b] - other) / n, accord=6 * abs(b - int(np.argmax(sum(S[i][2] for i in k)))), mats=n) for i in k]
    H = pd.DataFrame(out)
    H.to_csv(a.naip / "heures.csv", index=False)
    print(len(H), "photos datées ; contraste", H.contraste.quantile([0.1, 0.5, 0.9]).round(1).tolist(), "avance", H.avance.quantile([0.1, 0.5, 0.9]).round(1).tolist())


def exam(lon, lat):
    """40 % des mailles de 1° réservées à l'examen."""
    k = f"eolien-libre-{int(np.floor(lat))}_{int(np.floor(lon))}"
    return int(hashlib.md5(k.encode(), usedforsecurity=False).hexdigest(), 16) % 1000 < 400


def satellite(a):
    V = pd.read_csv("results/satellogic_vues.csv", dtype=dict(jour=str, heure=str, zone=str))
    V["exam"] = [exam(x, y) for x, y in zip(V.lon, V.lat, strict=True)]
    world = pd.read_csv(a.fmow).groupby("lieu_id")[["lon", "lat"]].median()
    keep = V.exam | far(V.lon, V.lat, world, 10)
    print("vues", len(V), "examen", int(V.exam.sum()), "écartées près d'un lieu fMoW", int((~keep).sum()))
    V, seen = V[keep], set((a.work / "../dispo/satellogic.txt").read_text().split()) if a.noms is None else set(a.noms.read_text().split())
    want = {}
    for r in V.itertuples():  # la tuile et ses huit voisines, si elles existent
        for i in (-384, 0, 384):
            for j in (-384, 0, 384):
                n = f"{r.jour}_{r.heure}_{r.satellite}_{r.zone}_{r.est + i}_{r.nord + j}"
                if n + "_metadata.json" in seen:
                    want[n] = "exam" if r.exam else "train"
    print(len(want), "tuiles")
    for p in ("train", "exam"):
        (a.work / f"satellogic_{p}/tif").mkdir(parents=True, exist_ok=True)

    def one(q):
        n, p = q
        f = a.work / f"satellogic_{p}/tif/{n}.tif"
        if f.exists():
            return
        d, _, _, z, e, y = n.split("_")
        k = f"zone={z}/region={e}_{y}/date={d[:4]}-{d[4:6]}-{d[6:]}/{n}"
        f.with_suffix(".json").write_text(json.dumps(get(f"{EARTHVIEW}json/{k}_metadata.json").json()["properties"]))
        f.write_bytes(get(f"{EARTHVIEW}tif/{k}_VISUAL.tif").content)
    with cf.ThreadPoolExecutor(48) as ex:
        list(ex.map(one, want.items()))
    V.to_csv(a.work / "satellogic_vues.csv", index=False)


def vrt(parts, x0, y0, w, h, g, epsg):
    """Mosaïque virtuelle : ``parts`` = (fichier, colonne, ligne, largeur, hauteur)."""
    band = "".join(f'<VRTRasterBand dataType="Byte" band="{b}">' + "".join(
        f'<SimpleSource><SourceFilename relativeToVRT="0">{f}</SourceFilename><SourceBand>{b}</SourceBand><SrcRect xOff="0" yOff="0" xSize="{p}" ySize="{q}"/>'
        f'<DstRect xOff="{c}" yOff="{r}" xSize="{p}" ySize="{q}"/></SimpleSource>' for f, c, r, p, q in parts) + "</VRTRasterBand>" for b in (1, 2, 3))
    return f'<VRTDataset rasterXSize="{w}" rasterYSize="{h}"><SRS>EPSG:{epsg}</SRS><GeoTransform>{x0}, {g}, 0, {y0}, 0, {-g}</GeoTransform>{band}</VRTDataset>'


def write_part(work, part, images, spots):
    """images.csv, vent.csv sans vent, positions et manifeste, comme 40_world_archive.py."""
    I, out = pd.DataFrame(images), work / f"sc_{part}"
    for r in I.itertuples():
        s = r.file[:-4]
        (out / f"{s}.csv").write_text("id,lon,lat\n" + "".join(f"{i},{x!r},{y!r}\n" for i, x, y in spots[r.file]))
    I["split"], I["country_code"], I["cloud_cover"] = part, "", 0
    I.to_csv(work / "images.csv", index=False)
    I[["file"]].assign(v=0.0, vent=0.0, vire=99.0).to_csv(work / "vent.csv", index=False)
    s = I.file.str[:-4]
    pd.DataFrame(dict(scene=s + ".vrt", positions=s + ".csv", off_nadir=I.off_nadir_angle_dbl, view_azimuth=I.visee, acquired=I.timestamp)).to_csv(out / "lot.csv", index=False)
    print(work.name, part, len(I), "scènes,", sum(map(len, spots.values())), "vues de machines,", len({q[0] for v in spots.values() for q in v}), "machines")


def scenes(a):
    """NAIP : visée inconnue, laissée vide ; la chaîne la mesure sur les machines."""
    import rasterio
    from pyproj import Transformer
    R = pd.read_csv(a.naip / "scenes.csv").merge(pd.read_csv(a.naip / "heures.csv"), on="file")
    from eolien.sun import sun
    # les vols NAIP demandent un soleil à 30° au moins : une heure trouvée plus bas est fausse
    R["soleil"] = [sun(datetime.fromisoformat(u), x, y)[1] for u, x, y in zip(R.utc, R.lon, R.lat, strict=True)]
    # rangées serrées de petites machines : l'heure se détache mal, mais elle est bonne si les deux calculs s'accordent (en minutes)
    clear = (R.contraste > 1.5) & ((R.avance > 0.5) | (R.accord <= 18)) if a.petites else (R.contraste > 3) & (R.avance > 0.5)
    print("photos à l'heure sûre :", int(clear.sum()), "sur", len(R), "; soleil trop bas :", int((clear & (R.soleil <= 25)).sum()))
    R, T = R[clear & (R.soleil > 25)], pd.read_csv(a.naip / "machines.csv")
    (a.naip / "sc_train").mkdir(exist_ok=True)
    I, P = [], {}
    for r in R.itertuples():
        f = (a.naip / "tif" / (r.file[:-4] + ".tif")).resolve()
        with rasterio.open(f) as s:
            q = T[(abs(T.lat - r.lat) < 0.01) & (abs(T.lon - r.lon) < 0.012)]
            c, l = ~s.transform * Transformer.from_crs(4326, s.crs, always_xy=True).transform(q.lon.to_numpy(), q.lat.to_numpy())
            m = 90 / s.res[0]
            q = q[(c > m) & (c < s.width - m) & (l > m) & (l < s.height - m)]
            (a.naip / "sc_train" / (r.file[:-4] + ".vrt")).write_text(vrt([(f, 0, 0, s.width, s.height)], s.transform.c, s.transform.f, s.width, s.height, s.res[0], s.crs.to_epsg()))
        if len(q):
            P[r.file] = [(f"u{i}", float(x), float(y)) for i, x, y in zip(q.case_id, q.lon, q.lat, strict=True)]
            I.append(dict(file=r.file, lieu_id=f"{r.cy}_{r.cx}", timestamp=r.utc, off_nadir_angle_dbl=np.nan, visee=np.nan))
    write_part(a.naip, "train", I, P)


def mosaiques(a):
    """Satellogic : réunit les tuiles voisines d'une même prise, avec toutes leurs éoliennes."""
    from pyproj import Transformer
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    T, laser = pd.read_parquet(a.work / "../dispo/turbines.parquet" if a.turbines is None else a.turbines), pd.read_csv("results/laser_us.csv")[["lon", "lat"]]
    for part in ("train", "exam"):
        work, I, P = a.work / f"satellogic_{part}", [], {}
        (work / f"sc_{part}").mkdir(exist_ok=True)
        D = pd.DataFrame([(f, *f.stem.split("_")) for f in (work / "tif").glob("*.tif")], columns=["f", "jour", "heure", "sat", "zone", "e", "n"])
        D["e"], D["n"] = D.e.astype(int), D.n.astype(int)
        for (j, h, sat, z), g in D.groupby(["jour", "heure", "sat", "zone"]):
            E, zone, north = g[["e", "n"]].to_numpy(), int(z[:-1]), z[-1] == "N"
            pair = cKDTree(E).query_pairs(384.5, p=np.inf, output_type="ndarray")
            lab = connected_components(coo_matrix((np.ones(len(pair)), pair.T), (len(E), len(E))), False)[1]
            epsg = (32600 if north else 32700) + zone
            t = T[(((T.lon - zone * 6 + 183 + 180) % 360 - 180).abs() < 4) & ((T.lat > -1) if north else (T.lat < 1))]
            x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())
            for k in range(lab.max() + 1):
                q, e = g[lab == k], E[lab == k]
                x0, y0, w, v = e[:, 0].min(), e[:, 1].max(), np.ptp(e[:, 0]) + 384, np.ptp(e[:, 1]) + 384
                covered = cKDTree(e + [192, -192]).query(np.c_[x, y], p=np.inf)[0] < 192
                i = np.flatnonzero(covered & (x > x0 + 40) & (x < x0 + w - 40) & (y < y0 - 40) & (y > y0 - v + 40))
                if part == "train" and len(i):
                    i = i[far(t.lon.to_numpy()[i], t.lat.to_numpy()[i], laser, 15)]
                if not len(i):
                    continue
                m, s = json.loads(q.f.iloc[0].with_suffix(".json").read_text()), f"s_{j}_{h}_{sat}_{z}_{k}"
                (work / f"sc_{part}/{s}.vrt").write_text(vrt([(f.resolve(), c - x0, y0 - r, 384, 384) for f, c, r in zip(q.f, q.e, q.n, strict=True)], x0, y0, w, v, 1.0, epsg))
                P[s + ".jpg"] = [(t.id.iloc[u], float(t.lon.iloc[u]), float(t.lat.iloc[u])) for u in i]
                I.append(dict(file=s + ".jpg", lieu_id=f"{t.lat.iloc[i[0]]:.1f}_{t.lon.iloc[i[0]]:.1f}", timestamp=m["datetime"], off_nadir_angle_dbl=m["view:off_nadir"], visee=m["view:azimuth"]))
        write_part(work, part, I, P)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["tirage", "photos", "heure", "satellite", "mosaiques", "scenes"])
    ap.add_argument("--work", type=Path, default=Path("data/libre"))
    ap.add_argument("--fmow", type=Path, default=Path("data/monde/images.csv"), help="images.csv de 40_world_archive.py : lieux à éviter")
    ap.add_argument("--noms", type=Path, help="satellogic.txt de 53_open_satellite.py")
    ap.add_argument("--turbines", type=Path, help="turbines.parquet de 53_open_satellite.py")
    ap.add_argument("--grandes", type=int, default=1200, help="carrés à grandes machines")
    ap.add_argument("--annees", type=int, default=4, help="photos par carré à petites machines")
    ap.add_argument("--petites", action="store_true", help="second tirage, dans naip_petites : toutes les années des carrés à petites machines")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    a.naip = a.work / ("naip_petites" if a.petites else "naip")
    a.work.mkdir(parents=True, exist_ok=True)
    globals()[a.etape](a)
