"""États-Unis : chercher des éoliennes mal alignées sur les photos d'avion publiques NAIP, puis les contrôler au laser (docs/protocole_solutions.md, essai 17).

    python scripts/85_united_states.py feuilles --work us          # machines, feuilles et dates de prise -> results/usa_machines.csv.gz et us/prises.csv
    python scripts/85_united_states.py lire --work us --lot 1      # télécharge et lit -> results/usa_lectures.csv.gz

  Photos : USDA, National Agriculture Imagery Program, domaine public, par le Planetary Computer de Microsoft.
  Machines : U.S. Wind Turbine Database, version de janvier 2019, domaine public, par Zenodo.
  Une « feuille » est la tuile de la photo (3,75 minutes de côté, 6 km sur 7 environ), la même chaque année.
  Une prise lue est gardée dans --work : un arrêt ne fait rien perdre, relancer la même commande suffit.
"""
import argparse
import concurrent.futures as cf
import io
import json
import multiprocessing
import time
import urllib.request
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MACHINES, READINGS = (ROOT / "results" / f for f in ("usa_machines.csv.gz", "usa_lectures.csv.gz"))
USWTDB, STAC = "https://zenodo.org/api/records/23094856/files/usgsuswtdb-2019-01.zip/content", "https://planetarycomputer.microsoft.com/api/"
ROTOR, STANDING, DATES = 60, 6, 7  # rotor au moins (m) ; machines debout sur la feuille ; dates de prise après l'installation
FLAT, TRIAL = ("IA", "IL", "MN", "ND", "SD", "WI"), {"511_1613", "562_1584", "597_1575", "651_1390"}  # États du lot 1 ; feuilles de mise au point, hors jugement
HALF, BLOCK = 200, 512  # demi-côté lu autour de chaque machine (m) ; côté d'un bloc du fichier (pixels)
WAKE = 1500.0  # une voisine plus proche peut gêner le vent (m)
KEEP = dict(status="statut", yaw_deg="lu", half_width_90_deg="marge", presence="presence", deviation_deg="ecart_outil", site_support="accord", machine_yaw_deg="rotor", shadow_yaw_deg="ombre", hub_east_m="est", hub_north_m="nord", reasons="raisons")
ENGINE, TOKEN = None, (0.0, "")


def ask(url, body=None, tries=5):
    for k in range(tries):
        try:
            q = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"User-Agent": "eolien-research/1.0", "Content-Type": "application/json"})
            with urllib.request.urlopen(q, timeout=90) as r:
                return r.read()
        except OSError as e:
            if k == tries - 1:
                raise OSError(f"{url} : {e}") from None
            time.sleep(1 + 2 * k)


def token():
    """Jeton public du Planetary Computer, refait toutes les vingt minutes."""
    global TOKEN
    if time.time() - TOKEN[0] > 1200:
        TOKEN = time.time(), json.loads(ask(STAC + "sas/v1/token/naip"))["token"]
    return TOKEN[1]


def machines(work):
    f = work / "uswtdb.csv"
    if not f.exists():
        z = zipfile.ZipFile(io.BytesIO(ask(USWTDB)))
        f.write_bytes(z.read(next(n for n in z.namelist() if n.lower().endswith(".csv") and "uswtdb" in n.lower())))
    t = pd.read_csv(f, encoding="latin-1").rename(columns=dict(case_id="id", xlong="lon", ylat="lat", t_rd="rotor", t_hh="moyeu", t_state="etat", p_name="parc_nom", p_year="annee"))
    t = t[(t.rotor >= ROTOR) & (t.lon > -130) & (t.lat < 50)]
    t["feuille"] = [f"{int(np.floor(y * 16))}_{int(np.floor(-x * 16))}" for x, y in zip(t.lon, t.lat, strict=True)]
    t["voisines"] = beside(t.lon.to_numpy(), t.lat.to_numpy())
    return t[["id", "lon", "lat", "etat", "parc_nom", "annee", "rotor", "moyeu", "feuille", "voisines"]].sort_values(["feuille", "lon", "lat"])


def beside(lon, lat):
    """Pour chaque machine, vers où sont ses voisines à moins de ``WAKE`` mètres (degrés, 0 = nord), d'après l'inventaire entier : une voisine en amont gêne le vent."""
    out, order = [], np.argsort(lat)
    for x, y in zip(lon, lat, strict=True):
        i = order[np.searchsorted(lat[order], y - WAKE / 110570):np.searchsorted(lat[order], y + WAKE / 110570)]
        e, n = (lon[i] - x) * 111320 * np.cos(np.radians(y)), (lat[i] - y) * 110570
        far = np.hypot(e, n)
        k = (far > 60) & (far < WAKE)
        out.append(" ".join(str(int(v)) for v in np.sort(np.round(np.degrees(np.arctan2(e[k], n[k]))) % 360)))
    return out


# --- une prise d'une feuille ----------------------------------------------------------------------------------------------------------------------------------------

def picture(path, url, spots, threads=8):
    """Les blocs du fichier distant qui touchent un carré autour de chaque machine, dans un fichier local dont le reste est vide. Une photo à 30 cm est lue à 60 cm."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", GDAL_CACHEMAX=64, CPL_VSIL_CURL_CACHE_SIZE="33554432", GDAL_INGESTED_BYTES_AT_OPEN="65536")
    name = f"/vsicurl/{url}?{token()}"
    with rasterio.Env(**env):
        with rasterio.open(name) as s:
            fine = {} if s.res[0] > 0.45 else dict(overview_level=0)
        with rasterio.open(name, **fine) as s:
            g, h, w = s.res[0], s.height, s.width
            c, r = ~s.transform * Transformer.from_crs(4326, s.crs, always_xy=True).transform(np.array([p["lon"] for p in spots]), np.array([p["lat"] for p in spots]))
            d = HALF / g
            want = sorted({(i, j) for a, b in zip(r, c, strict=True) for i in range(max(0, int((a - d) // BLOCK)), min((h - 1) // BLOCK, int((a + d) // BLOCK)) + 1)
                           for j in range(max(0, int((b - d) // BLOCK)), min((w - 1) // BLOCK, int((b + d) // BLOCK)) + 1)})
            profile = dict(driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs=s.crs, transform=s.transform, tiled=True, blockxsize=BLOCK, blockysize=BLOCK, sparse_ok=True, interleave="pixel")

        def part(some):
            out = []
            with rasterio.Env(**env), rasterio.open(name, **fine) as s:
                for i, j in some:
                    q = Window(j * BLOCK, i * BLOCK, min(BLOCK, w - j * BLOCK), min(BLOCK, h - i * BLOCK))
                    out.append((q, s.read((1, 2, 3), window=q)))
            return out
        with cf.ThreadPoolExecutor(threads) as ex, rasterio.open(path, "w", **profile) as f:
            for some in ex.map(part, [want[k::threads * 2] for k in range(threads * 2) if want[k::threads * 2]]):
                for q, a in some:
                    f.write(a, window=q)
    return len(want)


def hour(path, day, spots, most=16):
    """Heure de la prise d'après l'ombre des mâts, le calcul de 54_free_data.py. Renvoie (heure UTC, contraste, avance sur la seconde heure possible, écart en minutes si chaque mât est recalé seul)."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window
    from scipy.ndimage import map_coordinates

    from eolien.sun import sun
    pick = [spots[i] for i in np.unique(np.linspace(0, len(spots) - 1, most).astype(int))]
    noon = datetime.fromisoformat(day) + timedelta(hours=12 - pick[0]["lon"] / 15)
    times = [(noon + timedelta(minutes=k)).replace(tzinfo=UTC) for k in range(-300, 301, 6)]
    near = [(0.0, 0.0)] + [(i, j) for i in np.arange(-6, 6.1, 3) for j in np.arange(-6, 6.1, 3) if i or j]
    common, free, n = 0, 0, 0
    with rasterio.open(path) as s:
        T = Transformer.from_crs(4326, s.crs, always_xy=True)
        for p in pick:
            x0, y0 = T.transform(p["lon"], p["lat"])
            xn, yn = T.transform(p["lon"], p["lat"] + 1e-3)
            c0, r0 = ~s.transform * (x0, y0)
            m = int(150 / s.res[0])
            q = Window(int(c0) - m, int(r0) - m, 2 * m, 2 * m)
            im = s.read(window=q, boundless=True).astype(float).mean(0)
            if (im == 0).mean() > 0.05:
                continue
            north, P = np.arctan2(xn - x0, yn - y0), np.array([sun(t, p["lon"], p["lat"])[:2] for t in times])
            up, b = P[:, 1] >= 10, np.radians(P[:, 0] + 180)[:, None]
            u = np.linspace(0.25, 0.95, 30) * np.minimum(p["hub_height"] / np.tan(np.radians(np.maximum(P[:, 1], 8))), 130)[:, None]
            D = np.array(near)[:, :, None, None]

            def grey(k, b=b, u=u, D=D, g=north, c0=c0, r0=r0, im=im, q=q, res=s.res[0]):
                e, n = D[:, 0] + u * np.sin(b) + k * np.cos(b), D[:, 1] + u * np.cos(b) - k * np.sin(b)
                e, n = e * np.cos(g) + n * np.sin(g), -e * np.sin(g) + n * np.cos(g)
                return map_coordinates(im, [r0 - n / res - q.row_off - 0.5, c0 + e / res - q.col_off - 0.5], order=1, mode="nearest")
            S = np.clip(np.minimum(grey(4), grey(-4)) - grey(0), -15, 25).mean(2)
            common, free, n = common + np.where(up, S, -99.0), free + np.where(up, S.max(0), -99.0), n + 1
    if not n:
        return None
    v = free / n
    b = int(np.argmax(v))
    other = np.delete(v, range(max(0, b - 4), min(len(v), b + 5))).max()
    return times[b].isoformat(), round(float(v[b]), 2), round(float(v[b] - other), 2), 6 * abs(b - int(np.argmax(common.max(0))))


def start():
    global ENGINE
    from eolien.engine import Engine
    ENGINE = Engine(threads=1)


def read(job):
    """Une prise d'une feuille, lue par l'outil livré, réglages d'origine, sans l'heure ; rangée dans un petit fichier."""
    from eolien.pipeline import Settings, process_scene
    kept, url, spots = Path(job[0]), job[1], job[2]
    if not kept.exists():
        path = kept.with_suffix(".tif")
        try:
            picture(path, url, spots)
            rows, _ = process_scene(str(path), spots, ENGINE, Settings(use_metadata=False))
        finally:
            path.unlink(missing_ok=True)
        kept.with_suffix(".tmp").write_text(json.dumps([dict(id=r["id"]) | {n: r[o] for o, n in KEEP.items()} for r in rows], default=float), encoding="utf-8")
        kept.with_suffix(".tmp").replace(kept)
    return json.loads(kept.read_text(encoding="utf-8"))


# --- quelles feuilles, quelles dates ---------------------------------------------------------------------------------------------------------------------------------

def feuilles(a):
    """Les photos de chaque feuille, et celles qui comptent pour chaque machine."""
    a.work.mkdir(parents=True, exist_ok=True)
    t = machines(a.work)
    t = t[t.annee > 0]
    name = [f for f, g in t.groupby("feuille") if len(g) >= STANDING]

    def one(f):
        y, x = (int(q) for q in f.split("_"))
        body = dict(collections=["naip"], intersects=dict(type="Point", coordinates=[-(x + 0.5) / 16, (y + 0.5) / 16]), limit=100,
                    fields=dict(include=["id", "properties.datetime", "properties.gsd", "assets.image.href"], exclude=["links", "bbox", "geometry"]))
        return [dict(feuille=f, jour=q["properties"]["datetime"][:10], gsd=round(q["properties"]["gsd"], 2), url=q["assets"]["image"]["href"]) for q in json.loads(ask(STAC + "stac/v1/search", body))["features"]]
    with cf.ThreadPoolExecutor(24) as ex:
        p = pd.DataFrame([r for q in ex.map(one, name) for r in q]).sort_values(["feuille", "jour", "url"]).drop_duplicates(["feuille", "jour"])
    m = t[["id", "feuille", "annee"]].merge(p[["feuille", "jour"]], on="feuille")
    m = m[m.jour.str[:4].astype(int) > m.annee]
    m = m[m.groupby(["feuille", "jour"]).id.transform("size") >= STANDING]
    dates = m.groupby("id").jour.nunique()
    good = t[t.id.map(dates).fillna(0) >= DATES].groupby("feuille").size()
    good = good.index[good >= STANDING]
    p = p[p.set_index(["feuille", "jour"]).index.isin(m.set_index(["feuille", "jour"]).index) & p.feuille.isin(good)]
    p.to_csv(a.work / "prises.csv", index=False)
    t = t[t.feuille.isin(good)].assign(dates=t.id.map(dates).fillna(0).astype(int))
    t.round(dict(lon=6, lat=6)).to_csv(MACHINES, index=False)
    for k in (1, 2):
        g = t[t.feuille.isin(lot(t, k))]
        print("lot", k, ":", g.feuille.nunique(), "feuilles,", len(g), "machines, dont", int((g.dates >= DATES).sum()), "à", DATES, "dates ;", int(p.feuille.isin(g.feuille).sum()), "prises")


def lot(t, k):
    """Feuilles du lot 1 (États plats et souvent photographiés) ou du lot 2 (les autres), sans celles de la mise au point."""
    state = t.groupby("feuille").etat.first()
    return [f for f, s in state.items() if (s in FLAT) == (k == 1) and f not in TRIAL]


def lire(a):
    t, p = pd.read_csv(MACHINES), pd.read_csv(a.work / "prises.csv")
    p = p[p.feuille.isin(lot(t, a.lot))].sample(frac=1, random_state=a.lot)  # dans un ordre tiré au sort : un arrêt en route ne favorise aucun État
    (a.work / "lues").mkdir(exist_ok=True)
    who = {f: g for f, g in t.groupby("feuille")}
    jobs = {}
    for r in p.itertuples():
        g = who[r.feuille]
        g = g[g.annee < int(r.jour[:4])]
        jobs[r.feuille, r.jour] = str(a.work / "lues" / f"{r.feuille}_{r.jour}.json"), r.url, [dict(id=str(q.id), lon=q.lon, lat=q.lat, hub_height=q.moyeu) for q in g.itertuples()]
    print(len(jobs), "prises,", sum(len(j[2]) for j in jobs.values()), "machines-dates", flush=True)
    begin, failed, out = time.time(), [], []
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
        todo = {ex.submit(read, j): k for k, j in jobs.items()}
        for n, f in enumerate(cf.as_completed(todo), 1):
            if f.exception():
                failed.append(todo[f])
            else:
                out.append(pd.DataFrame(f.result()).assign(feuille=todo[f][0], jour=todo[f][1]))
            if n % 100 == 0:
                print(n, "prises sur", len(jobs), round(time.time() - begin), "s ;", len(failed), "en échec", flush=True)
        for k in failed:  # panne du serveur : une seconde lecture, à la fin
            f = ex.submit(read, jobs[k])
            if f.exception():
                print("prise perdue :", k, str(f.exception()).split("?")[0][:200], flush=True)
            else:
                out.append(pd.DataFrame(f.result()).assign(feuille=k[0], jour=k[1]))
    size = dict(lu=1, marge=1, presence=2, ecart_outil=1, accord=2, est=1, nord=1)
    d = pd.concat(out, ignore_index=True).astype(dict.fromkeys(size, float) | dict(id=int)).round(size).assign(lot=a.lot)
    d = d[["lot", "feuille", "jour", "id", "statut", "lu", "marge", "presence", "ecart_outil", "accord", "est", "nord"]]
    if READINGS.exists():
        old = pd.read_csv(READINGS)
        d = pd.concat([old[old.lot != a.lot], d])
    d.sort_values(["lot", "feuille", "jour", "id"]).to_csv(READINGS, index=False)
    print(len(d), "lectures,", round(float((d.statut == "ok").mean()), 3), "acceptées ;", round(time.time() - begin), "s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["feuilles", "lire"])
    ap.add_argument("--work", type=Path, default=Path("us"))
    ap.add_argument("--lot", type=int, choices=[1, 2], default=1)
    ap.add_argument("--processus", type=int, default=10)
    A = ap.parse_args()
    dict(feuilles=feuilles, lire=lire)[A.etape](A)
