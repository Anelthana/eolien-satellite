"""Beaucoup de dates d'une même éolienne : CBERS-4A, satellite gratuit à 2 m (docs/solutions.md, point 1).

L'outil livré lit les images. Une seule chose change : sa limite de finesse, portée de 1,6 à 2,5 m. Chaque machine est ensuite comparée à son parc sur toutes les
dates : c'est son écart persistant.

    python scripts/63_cbers.py compter --turbines turbines.parquet   # toute l'archive : combien de dates par machine -> results/cbers_dates.json
    python scripts/63_cbers.py lire --turbines turbines.parquet      # chaque parc -> results/cbers_lectures.csv (--parc c09 pour un seul)
    python scripts/63_cbers.py autres --turbines turbines.parquet    # essai 7, tous les autres parcs vus 20 jours -> results/cbers_autres_lectures.csv
    python scripts/63_cbers.py vent                                  # vent d'ERA5 à l'heure de chaque image -> results/cbers_vent.csv
    python scripts/63_cbers.py bilan                                 # sans image -> results/cbers_bilan.json

  Images : INPE, CC BY-SA 3.0, https://registry.opendata.aws/cbers/ (CBERS-4A WPM, bande panchromatique). Non redistribuées ici.
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import multiprocessing
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT, COUNTS, WIND, OTHERS = (ROOT / "results" / f for f in ("cbers_lectures.csv", "cbers_bilan.json", "cbers_dates.json", "cbers_vent.csv", "cbers_autres_lectures.csv"))
BUCKET, GSD, SAMPLE = "https://brazil-eosats.s3.us-west-2.amazonaws.com/", 2.0, 240
TRIAL, TRIAL_AT = "atacama", (-68.96, -22.89)  # parc de mise au point, hors jugement
JUDGED = [(-38.3836, -3.8742), (-50.7880, -30.2680), (-68.5854, -22.1037), (-69.0900, -22.4999), (-37.9017, -4.3480), (-38.0772, -4.1949), (-69.8864, -24.9480), (-69.8472, -25.0862), (-42.5941, -11.4283), (-57.5624, -34.3424), (-42.5250, -10.9859), (-51.7096, -26.5980)]  # centres des douze parcs du protocole
KEEP = dict(status="statut", yaw_deg="lu", half_width_90_deg="marge", machine_yaw_deg="rotor", shadow_yaw_deg="ombre", hub_height_m="moyeu", deviation_deg="ecart_outil", site_support="accord", reasons="raisons")
DRAWS = 200
ENGINE = None


# --- l'archive -------------------------------------------------------------------------------------------------------------------------------------------------

def get(url, tries=5):
    """Contenu d'une adresse, ou None si elle n'existe pas."""
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=40).read().decode()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            if k == tries - 1:
                raise
        except OSError:
            if k == tries - 1:
                raise
        time.sleep(1 + k)


def folders(prefix):
    """Sous-dossiers d'un dossier de l'archive."""
    out, token = [], None
    while True:
        q = {"prefix": prefix, "delimiter": "/", "list-type": 2} | ({"continuation-token": token} if token else {})
        t = get(f"{BUCKET}?{urllib.parse.urlencode(q)}")
        out += re.findall(r"<CommonPrefixes><Prefix>([^<]*)", t)
        token = re.search(r"<NextContinuationToken>([^<]*)", t)
        if not token:
            return out
        token = token[1].replace("&amp;", "&")


def metadata(path):
    """(heure de prise, contour réel) d'une scène. D'un passage à l'autre, le contour d'une même case se déplace de plusieurs kilomètres."""
    for b in (2, 1, 3, 0, 4):
        t = get(f"{BUCKET}{path}_BAND{b}.xml") or ""
        when, m = re.search(r"<center>([\dT:.\-]+)</center>", t), re.search(r"<imageData>(.*?)</imageData>", t, re.S)
        c = [re.search(rf"<{q}>.*?<latitude>([-\d.]+)</latitude>\s*<longitude>([-\d.]+)</longitude>", m[1] if m else t, re.S) for q in ("UL", "UR", "LR", "LL")]
        if when and all(c):
            return [path, when[1][:19], [(float(q[2]), float(q[1])) for q in c]]


class Archive:
    """Toutes les scènes, avec leur heure et leur contour. La liste est gardée dans ``work``."""

    def __init__(self, work):
        from shapely import polygons
        f = work / "archive.json"
        if not f.exists():
            with cf.ThreadPoolExecutor(64) as ex:
                every = sum(ex.map(folders, sum(ex.map(folders, folders("CBERS4A/WPM/")), [])), [])
                best = {}
                for x in sorted(every):  # deux niveaux de traitement le même jour : le plus élevé reste
                    name = x.rstrip("/").rsplit("/", 1)[1]
                    best["/".join(x.split("/")[2:4]), name.split("_")[3]] = x + name
                scenes = list(filter(None, ex.map(metadata, best.values())))
            work.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(dict(nombre=len(every), scenes=scenes)))
        d = json.loads(f.read_text())
        self.number, self.path, self.when, self.shape = d["nombre"], [q[0] for q in d["scenes"]], [q[1] for q in d["scenes"]], polygons([q[2] for q in d["scenes"]])

    def over(self, lon, lat):
        """{(heure, chemin)} des scènes dont le contour contient ce point."""
        from shapely import contains, points
        return {(self.when[i], self.path[i]) for i in np.flatnonzero(contains(self.shape, points(lon, lat)))}

    def days(self, lon, lat):
        """Nombre de jours différents au-dessus de chaque point."""
        from shapely import STRtree, points
        scene, point = STRtree(points(lon, lat)).query(self.shape, predicate="contains")
        day = np.unique([w[:10] for w in self.when], return_inverse=True)[1][scene]
        return np.bincount(np.unique(np.stack([point, day]), axis=1)[0], minlength=len(lon))


def chip(path, lon, lat, half):
    """Carré de la bande panchromatique autour d'un point, à 2 m : (pixels, transformation, projection)."""
    import rasterio
    from rasterio.warp import transform
    from rasterio.windows import Window
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3", VSI_CACHE="TRUE")
    try:
        with rasterio.open(f"/vsicurl/{BUCKET}{path}_BAND0.tif") as s:
            (x,), (y,) = transform("EPSG:4326", s.crs, [lon], [lat])
            c, r = ~s.transform * (x, y)
            n = int(half / s.res[0])
            w = Window(int(c) - n, int(r) - n, 2 * n, 2 * n)
            return s.read(1, window=w, boundless=True, fill_value=0), s.window_transform(w), s.crs.to_epsg()
    except rasterio.errors.RasterioError:
        return None


def clear_days(chips):
    """Dates où le sol se voit : l'image ressemble à celle d'une autre date."""
    import cv2

    def fine(c):
        c = np.log(np.maximum(c.astype(np.float32), 1))
        return cv2.GaussianBlur(c, (0, 0), 1) - cv2.GaussianBlur(c, (0, 0), 12)
    f = [fine(c) for c in chips]
    return sum(max((cv2.matchTemplate(b, a[15:-15, 15:-15], cv2.TM_CCOEFF_NORMED).max() for j, b in enumerate(f) if j != i), default=0) > 0.35 for i, a in enumerate(f))


def compter(a):
    """Dates par machine dans toute l'archive : les contours pour toutes, puis les nuages sur un tirage au sort."""
    A, t = Archive(a.work), pd.read_parquet(a.turbines)
    n = A.days(t.lon.to_numpy(), t.lat.to_numpy())
    seen, rng = np.flatnonzero(n), np.random.default_rng(0)
    draw = rng.choice(seen, SAMPLE, replace=False)
    want = [(i, d, p) for i in draw for d, p in sorted(A.over(t.lon.iloc[i], t.lat.iloc[i]))]
    with cf.ThreadPoolExecutor(64) as ex:
        got = list(ex.map(lambda q: chip(q[2], t.lon.iloc[q[0]], t.lat.iloc[q[0]], 150), want))
    chips = collections.defaultdict(dict)
    for (i, d, _), c in zip(want, got):
        if c is not None and (c[0] > 0).mean() > 0.99:
            chips[i][d[:10]] = c[0]
    clear = np.array([clear_days(list(chips[i].values())) for i in draw])
    out = dict(scenes=A.number, machines_survolees=len(seen), tirage=SAMPLE, machines_selon_les_dates_nettes={
        m: dict(machines=int(round((clear >= m).mean() * len(seen), -1)), marge=int(round(1.96 * ((clear >= m).mean() * (clear < m).mean() / SAMPLE) ** 0.5 * len(seen), -1))) for m in (1, 3, 5, 8, 10, 15)})
    COUNTS.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, ensure_ascii=False))


# --- un parc ---------------------------------------------------------------------------------------------------------------------------------------------------

def outline(a):
    """Contours d'une image, indifférents à l'éclairement : ce qui sert à superposer deux dates."""
    import cv2
    a = cv2.GaussianBlur(np.log(np.maximum(a.astype(np.float32), 1)), (0, 0), 0.8)
    m = np.hypot(np.gradient(a, axis=1), np.gradient(a, axis=0))
    m = np.minimum(m, np.percentile(m, 97))
    return (m - m.mean()) / m.std()


def offset(a, ref, reach=20):
    """Décalage (colonnes, lignes) de ``a`` par rapport à ``ref``, à une fraction de pixel, et ressemblance."""
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    c = np.fft.fftshift(np.fft.irfft2(np.fft.rfft2(a * win) * np.conj(np.fft.rfft2(ref * win)), s=a.shape))[h // 2 - reach:h // 2 + reach + 1, w // 2 - reach:w // 2 + reach + 1]
    j, i = np.unravel_index(c.argmax(), c.shape)
    if not (0 < j < 2 * reach and 0 < i < 2 * reach):
        return 0.0, 0.0, 0.0
    A = np.array([[x, y, x * x, y * y, x * y, 1] for y in (-1, 0, 1) for x in (-1, 0, 1)], float)
    p = np.linalg.lstsq(A, c[j - 1:j + 2, i - 1:i + 2].ravel(), rcond=None)[0]  # sommet de la parabole
    x, y = np.linalg.solve([[2 * p[2], p[4]], [p[4], 2 * p[3]]], -p[:2])
    return i - reach + x, j - reach + y, c.max() / np.sqrt(((a * win) ** 2).sum() * ((ref * win) ** 2).sum())


def moved(a, dx, dy):
    import cv2
    return cv2.warpAffine(a.astype(np.float32), np.float32([[1, 0, dx], [0, 1, dy]]), a.shape[::-1], flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)


def stack(A, t, lon, lat):
    """Toutes les dates d'un parc, superposées : (images, coin nord-ouest, projection, heures, ressemblance, positions)."""
    k = np.cos(np.radians(lat))
    g = t[((t.lon - lon) * k * 111.2).abs().le(2) & ((t.lat - lat) * 111.2).abs().le(2)]
    lo, la = g.lon.mean(), g.lat.mean()
    half = max(np.ptp(g.lon) / 2 * np.cos(np.radians(la)), np.ptp(g.lat) / 2) * 111200 + 450
    scenes = sorted(set().union(*(A.over(r.lon, r.lat) for r in g.itertuples())))
    with cf.ThreadPoolExecutor(32) as ex:
        when, got = [q[0] for q in scenes], list(ex.map(lambda q: chip(q[1], lo, la, half), scenes))
    ok = [i for i, c in enumerate(got) if c is not None and (c[0] > 0).mean() > 0.6]
    epsg = collections.Counter(got[i][2] for i in ok).most_common(1)[0][0]
    best = {}
    for i in sorted((i for i in ok if got[i][2] == epsg), key=lambda i: -(got[i][0] > 0).mean()):
        best.setdefault(when[i][:10], i)  # une scène par jour, la plus complète
    ok = [best[d] for d in sorted(best)]
    x0, y1, n = min(got[i][1].c for i in ok), max(got[i][1].f for i in ok), got[ok[0]][0].shape[0]
    im = np.zeros((len(ok), n + 40, n + 40), np.float32)
    for z, i in zip(im, ok):
        dx, dy = round((got[i][1].c - x0) / GSD), round((y1 - got[i][1].f) / GSD)
        z[dy:dy + n, dx:dx + n] = got[i][0][:n + 40 - dy, :n + 40 - dx]
    whole = (im > 0).mean((1, 2)) > 0.9
    im, hours = im[whole], [when[i] for i, w in zip(ok, whole) if w]
    s = min(1400, im.shape[1])
    o = (im.shape[1] - s) // 2
    f = np.stack([outline(z[o:o + s, o:o + s]) for z in im])
    few = range(0, len(f), max(1, len(f) // 6))
    ref = f[max(range(len(f)), key=lambda i: np.median([offset(f[j], f[i])[2] for j in few if j != i]))]
    for _ in range(3):
        q = np.array([offset(z, ref) for z in f])
        ref = np.median([moved(z, *s[:2]) for z, s in zip(f, q) if s[2] > 0.4], 0)
    ok = q[:, 2] > 0.4  # en dessous : nuages
    q = q[ok]
    q[:, :2] -= np.median(q[:, :2], 0)
    return np.stack([moved(z, *s[:2]) for z, s in zip(im[ok], q)]), (x0, y1), epsg, [h for h, k in zip(hours, ok) if k], q[:, 2], g


def start():
    global ENGINE
    from eolien.engine import Engine
    ENGINE = Engine()


def read(a):
    """Une date lue par l'outil livré ; seule sa limite de finesse change."""
    from eolien.pipeline import Settings, process_scene
    path, when, spots, height = a
    rows, _ = process_scene(path, spots, ENGINE, Settings(bands=(1,), acquired=when + "Z", max_gsd=2.5, use_metadata=False, **({"hub_height": height} if height else {})))
    return [dict(t=when, m=int(r["id"]), est=r["hub_east_m"], nord=r["hub_north_m"], presence=r["presence"]) | {new: r[old] for old, new in KEEP.items()} for r in rows]


def save(path, image, corner, epsg):
    import rasterio
    from rasterio.transform import Affine
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", width=image.shape[1], height=image.shape[0], count=1, dtype="uint16", crs=f"EPSG:{epsg}", transform=Affine(GSD, 0, corner[0], 0, -GSD, corner[1])) as f:
        f.write(np.clip(image, 0, 65535).astype(np.uint16), 1)
    return str(path)


def common_shift(im, corner, epsg, hours, alike, spots, work, ex):
    """Décalage entre l'image et la carte, jusqu'à 60 m : celui qui fait accepter le plus de machines, sur les deux dates les plus nettes."""
    steps, k, jobs = (-60, -30, 0, 30, 60), np.cos(np.radians(spots[0]["lat"])) * 111320, []
    for d in np.argsort(-alike, kind="stable")[:2]:
        f = save(work / f"essai{d}.tif", im[d], corner, epsg)
        some = spots[::max(1, len(spots) // 8)][:8]
        jobs += [((x, y), (f, hours[d], [p | dict(lon=p["lon"] + x / k, lat=p["lat"] + y / 110570) for p in some], None)) for x in steps for y in steps]
    score, hubs = collections.Counter(), collections.defaultdict(list)
    for (at, _), rows in zip(jobs, ex.map(read, [j for _, j in jobs], chunksize=2)):
        for r in rows:
            score[at] += (r["statut"] == "ok") + 1e-3 * (r["presence"] or 0)
            if r["statut"] == "ok":
                hubs[at].append((r["est"], r["nord"]))
    at = max(score, key=score.get)
    return np.array(at) + (np.median(hubs[at], 0) if hubs[at] else 0)


def read_farm(name, lon, lat, A, t, a):
    """Deux tours : le premier donne la position commune et la hauteur des machines, le second les lectures."""
    im, corner, epsg, hours, alike, g = stack(A, t, lon, lat)
    spots, height = [dict(id=str(i), lon=r.lon, lat=r.lat) for i, r in enumerate(g.itertuples())], 95.0
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
        move = common_shift(im, corner, epsg, hours, alike, spots, a.work / name, ex)
        for last in (False, True):
            files = [save(a.work / name / f"{d:03d}.tif", z, np.array(corner) - move, epsg) for d, z in enumerate(im)]
            d = pd.DataFrame(sum(ex.map(read, [(f, h, spots, height) for f, h in zip(files, hours)]), []))
            ok = d[d.statut == "ok"]
            if last or not len(ok):
                break
            move, height = move + ok[["est", "nord"]].median().to_numpy(), float(ok.moyeu.median())
    d.insert(0, "parc", name)
    d["id"], d["lon"], d["lat"] = g.id.astype(str).to_numpy()[d.m], g.lon.round(6).to_numpy()[d.m], g.lat.round(6).to_numpy()[d.m]
    d["sol_visible"] = ~d.raisons.fillna("").str.contains("sol invisible")
    print(name, len(g), "machines", len(hours), "dates, décalage", np.round(move, 1), "m, moyeu", round(height), "m", d.statut.value_counts().to_dict(), flush=True)
    return d.round(dict(lu=1, marge=1, rotor=1, ombre=1, moyeu=0, ecart_outil=1, accord=2))[["parc", "m", "id", "lon", "lat", "t", "statut", "sol_visible", "lu", "marge", "rotor", "ombre", "moyeu", "ecart_outil", "accord"]]


def write(new, path):
    """Remplace les lectures d'un parc dans un fichier de résultats."""
    old = pd.read_csv(path) if path.exists() else new[:0]
    pd.concat([old[old.parc != new.parc.iloc[0]], new]).sort_values(["parc", "t", "m"]).to_csv(path, index=False)


def lire(a):
    A, t = Archive(a.work), pd.read_parquet(a.turbines)
    for name, at in {TRIAL: TRIAL_AT, **{f"c{k:02d}": p for k, p in enumerate(JUDGED)}}.items():
        if a.parc in (None, name):
            write(read_farm(name, *at, A, t, a), READINGS)


def autres(a):
    """Toutes les cases de 4 km qui ont au moins 8 machines jamais lues et vues au moins 20 jours."""
    A, t = Archive(a.work), pd.read_parquet(a.turbines)
    t = t[(A.days(t.lon.to_numpy(), t.lat.to_numpy()) >= 20) & ~t.id.astype(str).isin(pd.read_csv(READINGS).id)]
    cells = t.groupby([np.floor(t.lon * np.cos(np.radians(t.lat)) * 111.2 / 4), np.floor(t.lat * 111.2 / 4)])
    farms = {f"d{k:02d}": g for k, g in enumerate(g for _, g in cells if len(g) >= 8)}
    print(len(farms), "parcs,", sum(map(len, farms.values())), "machines", flush=True)
    done = set(pd.read_csv(OTHERS).parc) if OTHERS.exists() else set()
    for name, g in farms.items():
        if a.parc == name or a.parc is None and name not in done:
            write(read_farm(name, (g.lon.min() + g.lon.max()) / 2, (g.lat.min() + g.lat.max()) / 2, A, g, a), OTHERS)


def winds(times, lat, lon):
    """Vent d'ERA5 à 100 m, entre les quatre points et les deux heures qui entourent chaque instant : [vitesse, direction]."""
    from eolien.era5 import open_store
    g = open_store()
    y, x = (90 - lat) / 0.25, (lon % 360) / 0.25
    i, j, fy, fx = int(y), int(x), y % 1, x % 1
    w, at = np.array([[(1 - fy) * (1 - fx), (1 - fy) * fx], [fy * (1 - fx), fy * fx]]), [np.datetime64(t) for t in times]
    one_hour = np.timedelta64(1, "h")
    hours = sorted({h for t in at for h in (np.datetime64(t, "h"), np.datetime64(t, "h") + one_hour)})

    def one(h):
        t = int((h - np.datetime64("1900-01-01T00", "h")).astype(int))
        return np.array([(np.stack([g[f"100m_{c}_component_of_wind"][t, i:i + 2, k % 1440] for k in (j, j + 1)], 1) * w).sum() for c in "uv"])
    with cf.ThreadPoolExecutor(32) as ex:
        uv = dict(zip(hours, ex.map(one, hours)))
    out = []
    for t in at:
        h = t.astype("datetime64[h]")
        f = (t - h) / one_hour
        u, v = (1 - f) * uv[h] + f * uv[h + one_hour]
        out.append((float(np.hypot(u, v)), float(np.degrees(np.arctan2(-u, -v)) % 360)))
    return np.array(out)


def vent(a):
    """L'outil n'a pas vu ce vent : il sert de contrôle."""
    out = []
    for name, d in pd.read_csv(READINGS).groupby("parc"):
        t = sorted(d.t.unique())
        w = winds(t, d.lat.mean(), d.lon.mean())
        out.append(pd.DataFrame(dict(parc=name, t=t, vent=w[:, 0].round(1), vent_de=w[:, 1].round(0))))
    pd.concat(out).to_csv(WIND, index=False)


# --- le bilan --------------------------------------------------------------------------------------------------------------------------------------------------

def readable(d):
    """Lectures acceptées des dates lisibles : au moins 4 machines acceptées ce jour-là."""
    ok = d[d.statut == "ok"]
    return ok[ok.groupby("t").m.transform("size") >= 4]


def tight(d, limit=9):
    """Dates où le parc est bien groupé : écart médian (converti en écart-type) de ``limit`` degrés au plus. Règle trouvée après coup."""
    _, own, gap = persistent(d)
    return d[1.4826 * (gap - d.m.map(own)).abs().groupby(d.t).transform("median") <= limit]


def per_machine(d):
    """Écarts au parc, une liste par machine."""
    _, own, gap = persistent(d)
    return [g.to_numpy() - own.median() for _, g in gap.groupby(d.m)]


def persistent(d, rounds=5):
    """Direction du parc à chaque date (médiane circulaire) et écart persistant de chaque machine, tour à tour : {date: direction}, {machine: écart}, écart de chaque lecture au parc."""
    m, t, every = np.unique(d.m), np.unique(d.t), np.arange(0, 360, 1.0)
    i, k = np.searchsorted(m, d.m), np.searchsorted(t, d.t)
    lu = np.full((len(m), len(t)), np.nan)
    lu[i, k], own = d.lu, np.zeros(len(m))
    for _ in range(rounds):
        farm = every[np.nansum(np.abs(diff((lu - own[:, None])[..., None], every)), 0).argmin(-1)]
        gap = diff(lu, farm)
        own = np.nanmedian(gap, 1)
        own -= np.median(own)
    return pd.Series(farm, t), pd.Series(own, m), pd.Series(gap[i, k], d.index)


def hidden_defects(gaps, dates, rng, draws=200):
    """Un défaut ajouté aux lectures d'une machine, jugée sur ``dates`` dates tirées au sort. Seuil : 95 % des machines, sans défaut ajouté, restent en dessous."""
    own = np.concatenate([np.median(g[rng.random((draws, len(g))).argsort(1)[:, :dates]], 1) for g in gaps])
    limit = float(np.quantile(np.abs(own), 0.95))
    return dict(machines=len(gaps), seuil=round(limit, 1), vus={str(s): round(float(np.mean([np.abs(own + s) > limit, np.abs(own - s) > limit])), 2) for s in (5, 10, 15)})


def suspects(d):
    """Machines tournées durablement : au moins 10 dates, 10° d'écart au parc et à chacune des deux plus proches voisines, du même côté 85 % du temps, au rotor comme à l'ombre, par vent d'est comme par vent d'ouest."""
    farm, own, gap = persistent(d)
    at, out = d.drop_duplicates("m").set_index("m")[["lon", "lat"]], []
    x, y, size = at.lon * np.cos(np.radians(at.lat.mean())), at.lat, d.m.value_counts()
    for m in own.index[own.abs() >= 10]:
        if size[m] < 10:
            continue
        g = gap[d.m == m]
        q, side, near = d.loc[g.index], np.sign(own[m]), np.hypot(x - x[m], y - y[m]).drop(m).nsmallest(2).index
        wind, seen = q.t.map(farm), {}
        for name, k in (("vent_d_est", wind < 180), ("vent_d_ouest", wind >= 180)):
            seen[name] = dict(dates=int(k.sum()), ecart=round(float(g[k].median()), 1) if k.any() else None)
        for name in ("rotor", "ombre"):
            seen[name] = round(float(np.nanmedian(diff(q[name], wind))), 1)
        alone, same = side * (side * (own[m] - own[near])).min(), (np.sign(g) == side).sum()
        if side * alone >= 10 and same >= 0.85 * len(g) and min(side * seen["rotor"], side * seen["ombre"]) >= 7 and all(
                v["dates"] >= 3 and side * v["ecart"] >= 7 for v in (seen["vent_d_est"], seen["vent_d_ouest"])):
            out.append(dict(machine=int(m), lon=float(at.lon[m]), lat=float(at.lat[m]), dates=len(g), ecart=round(float(own[m]), 1), contre_ses_voisines=round(float(alone), 1), meme_cote=int(same), **seen,
                            plus_grand_ecart_des_autres=round(float(own.drop(m).abs().max()), 1)))
    return out


def by_chance(farms, rng):
    """Nombre moyen de suspects quand les lectures de chaque date sont redistribuées au hasard entre les machines du parc."""
    n = 0
    for _ in range(DRAWS):
        for d in farms:
            i = d.groupby("t").indices.values()
            q, new = d.copy(), np.empty(len(d), int)
            for k in i:
                new[k] = rng.permutation(k)
            q[["lu", "rotor", "ombre"]] = d[["lu", "rotor", "ombre"]].to_numpy()[new]
            n += len(suspects(q))
    return round(n / DRAWS, 2)


def repeated(halves, rng, draws=2000):
    """Part de l'écart qui se répète d'une moitié des dates à l'autre (écart-type, en degrés), et intervalle à 95 % : parcs, puis machines, tirés au sort."""
    def part(h):
        c = sum(((a - a.mean()) * (b - b.mean())).sum() for a, b in h) / sum(len(a) - 1 for a, _ in h)
        return float(np.sign(c) * abs(c) ** 0.5)
    tries = []
    for _ in range(draws):
        some = [halves[i] for i in rng.integers(len(halves), size=len(halves))]
        tries.append(part([(a[i], b[i]) for a, b in some for i in [rng.integers(len(a), size=len(a))]]))
    return dict(machines=sum(len(a) for a, _ in halves), part=round(part(halves), 1), intervalle_95=[round(float(q), 1) for q in np.quantile(tries, (0.025, 0.975))])


def against_wind(farms, w):
    """Direction des parcs contre le vent d'ERA5, et accord des machines entre elles, selon la force de ce vent."""
    rows = []
    for name, d in farms.items():
        farm, own, gap = persistent(d)
        q = w[w.parc == name].set_index("t").loc[farm.index]
        rows.append(pd.DataFrame(dict(vent=q.vent, contre=np.abs(diff(farm, q.vent_de)), dedans=(gap.abs() < 20).groupby(d.t).mean(), groupe=1.4826 * (gap - d.m.map(own)).abs().groupby(d.t).median())))
    r = pd.concat(rows).dropna()
    return {name: dict(dates=len(g), parc_contre_vent=round(float(g.contre.median()), 0), a_l_envers=int((g.contre > 90).sum()), a_moins_de_20=round(float(g.dedans.mean()), 2), dispersion=round(float(g.groupe.median()), 1))
            for name, g in ((f"{a} à {b} m/s" if b else f"{a} m/s ou plus", r[(r.vent >= a) & (r.vent < (b or 99))]) for a, b in ((0, 3), (3, 5), (5, None)))}


def delivered(farms, w):
    """Ce que signale la commande livrée, « eolien offsets », sur ces lectures, et la part des défauts ajoutés à une machine qu'elle retrouve. ``w`` : vent, ou None."""
    from eolien.offsets import MIN_DATES, judge, usable
    judged, alerts, found = 0, [], collections.defaultdict(list)

    def verdicts(d, who=None, defect=0):
        seen = collections.defaultdict(list)
        for m, status, gap, support, speed in zip(d.m, d.statut, d.ecart_outil, d.accord, d.vent):
            e = usable(dict(status=status, deviation_deg=str(gap + defect * (m == who)), site_support=support, wind_speed_ms=speed))
            if e is not None:
                seen[m].append(e)
        return {r["id"]: r for r in judge(seen, collections.Counter(d.m))[0] if r["dates"] >= MIN_DATES}
    for name, d in farms.items():
        d = d.assign(vent="") if w is None else d.merge(w[["parc", "t", "vent"]], on=["parc", "t"])
        plain = verdicts(d)
        judged += len(plain)
        alerts += [dict(parc=name, machine=int(m), dates=r["dates"], ecart=round(r["offset_deg"], 1)) for m, r in plain.items() if r["verdict"] == "écart persistant"]
        for m, r in plain.items():
            size = next(k for k in (20, 10, MIN_DATES) if r["dates"] >= k)
            found[size].append([np.mean([verdicts(d, m, e).get(m, r)["verdict"] == "écart persistant" for e in (s, -s)]) for s in (5, 10, 15)])
    return dict(machines_jugees=judged, alertes=alerts, defauts_ajoutes={f"{k} dates ou plus" if k == 20 else f"{k} à {2 * k - 1 if k == 10 else 9} dates": dict(machines=len(v), vus=dict(zip(("5", "10", "15"), np.mean(v, 0).round(2).tolist()))) for k, v in sorted(found.items())})


def farm_report(d, least=10):
    """``least`` : dates lisibles sans lesquelles un parc n'est pas jugé. L'écart persistant, lui, demande toujours 10 dates par machine."""
    out = dict(machines=d.m.nunique(), dates=d.t.nunique(), vues=len(d), sol_visible=int(d.sol_visible.sum()), acceptees=int((d.statut == "ok").sum()))
    ok = readable(d)
    out["dates_lisibles"] = ok.t.nunique()
    if ok.t.nunique() < least:
        return out, None
    _, own, gap = persistent(ok)
    out |= dict(a_moins_de_20=round(float((gap.abs() < 20).mean()), 2), a_l_envers=round(float((gap.abs() > 90).mean()), 3),
                d_une_date_a_l_autre=round(1.4826 * float((gap - ok.m.map(own)).abs().median()), 1), rotor_contre_ombre=round(1.4826 * float(np.nanmedian(np.abs(diff(ok.rotor, ok.ombre)))), 1))
    n, t = ok.groupby("m").size(), sorted(ok.t.unique())
    a, b = (persistent(ok[ok.t.isin(t[k::2])])[1] for k in (0, 1))
    m = [i for i in n.index[n >= 10] if i in a.index and i in b.index]
    out["machines_a_10_dates"] = len(m)
    if len(m) >= 4:
        out |= dict(dates_par_machine=int(n[m].median()), repetition=round(float((a[m] - b[m]).std() / 2), 1), correlation=round(float(np.corrcoef(a[m], b[m])[0, 1]), 2),
                    ecarts={str(i): dict(dates=int(n[i]), ecart=round(float(own[i]), 1), moitie=[round(float(a[i]), 1), round(float(b[i]), 1)]) for i in m})
    return out, per_machine(ok)


def bilan(d=None):
    d = pd.read_csv(READINGS) if d is None else d
    out, gaps = dict(parcs={}), {}
    for name, g in d.groupby("parc"):
        out["parcs"][name], gaps[name] = farm_report(g)
    judged = {k: v for k, v in out["parcs"].items() if k != TRIAL}
    seen = {k: v for k, v in judged.items() if v["dates_lisibles"] >= 10}
    again, size = [v["repetition"] for v in seen.values() if "repetition" in v], [sum(map(len, gaps[k])) for k in seen]
    out["criteres"] = dict(parcs_juges=len(judged), parcs_a_10_dates_lisibles=len(seen), lectures=sum(size), a_moins_de_20=round(float(np.average([v["a_moins_de_20"] for v in seen.values()], weights=size)), 2),
                           parcs_pour_la_repetition=len(again), repetition_mediane=round(float(np.median(again)), 1))
    out["part_qui_se_repete"] = repeated([np.array([e["moitie"] for e in v["ecarts"].values()]).T for v in seen.values() if "ecarts" in v], np.random.default_rng(0))
    many = {k: readable(g) for k, g in d.groupby("parc") if out["parcs"][k]["dates_lisibles"] >= 10}
    out["suspects"] = dict(machines_a_10_dates=sum(v.get("machines_a_10_dates", 0) for v in out["parcs"].values()), trouves=[dict(parc=k) | s for k, g in many.items() for s in suspects(g)],
                           par_hasard=by_chance(list(many.values()), np.random.default_rng(0)))
    w, every = pd.read_csv(WIND), dict(list(d.groupby("parc")))
    out["contre_le_vent"] = against_wind({k: many[k] for k in seen}, w)
    out["commande_livree"], out["commande_livree_avec_le_vent"] = delivered(every, None), delivered(every, w)
    for name, every, sizes in (("defauts_ajoutes", [g for k in seen for g in gaps[k]], (5, 10, 20, 40)), ("defauts_ajoutes_dates_groupees", [g for k in seen for g in per_machine(tight(many[k]))], (5, 10, 20))):
        out[name] = {str(n): hidden_defects([g for g in every if len(g) >= n], n, np.random.default_rng(0)) for n in sizes}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["compter", "lire", "autres", "vent", "bilan"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--work", type=Path, default=Path("cbers"))
    ap.add_argument("--parc", help="un seul parc")
    ap.add_argument("--processus", type=int, default=2)
    a = ap.parse_args()
    if a.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(pd.DataFrame({k: {x: y for x, y in v.items() if x != "ecarts"} for k, v in B["parcs"].items()}).T.to_string(), B["criteres"], B["part_qui_se_repete"], B["defauts_ajoutes"], B["defauts_ajoutes_dates_groupees"], B["suspects"], B["contre_le_vent"], B["commande_livree"], B["commande_livree_avec_le_vent"], sep="\n")
    else:
        dict(compter=compter, lire=lire, autres=autres, vent=vent)[a.etape](a)
