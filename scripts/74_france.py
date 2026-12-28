"""Toute la France : chercher des éoliennes mal alignées, ou qui ne suivent plus le vent, sur les images gratuites de l'IGN (règle : docs/protocole_france.md).

    python scripts/74_france.py prises --work travail   # catalogue DINAMIS : heure, soleil et contour de chaque prise SPOT -> travail/prises.json
    python scripts/74_france.py lire --work travail     # télécharge et lit -> results/france_machines.csv et france_lectures.csv.gz
    python scripts/74_france.py vols                    # jour de vol des photos d'avion de chaque parc -> results/france_vols.csv
    python scripts/74_france.py relief                  # relief autour des parcs qui ont une candidate -> results/france_relief.csv
    python scripts/74_france.py bilan                   # sans image -> results/france_bilan.json
    python scripts/74_france.py relecture               # sans image, ce que la relecture a demandé d'ajouter -> results/france_relecture.json

  Satellite SPOT 6 et 7 (1,5 m, une mosaïque par an), Pléiades (0,5 m) et photos d'avion (lues à 0,25 m) : IGN, Licence Ouverte, par data.geopf.fr. Images non redistribuées ici.
  Une mosaïque ne dit pas l'heure de prise. Elle est retrouvée en comparant l'image aux aperçus publics des prises SPOT de l'année, sur https://catalogue-dinamis.data-terra.org/
"""
import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import importlib.util
import json
import logging
import math
import multiprocessing
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
MACHINES, READINGS, FLIGHTS, RELIEF, REPORT = (ROOT / "results" / f for f in ("france_machines.csv", "france_lectures.csv.gz", "france_vols.csv", "france_relief.csv", "france_bilan.json"))
WMS, WFS, CATALOGUE = "https://data.geopf.fr/wms-r/wms", "https://data.geopf.fr/wfs/ows", "https://catalogue-dinamis.data-terra.org/arlas-dinamis/arlas/explore/dinamis/"
AGENT = {"User-Agent": "eolien-research/1.0"}
EARTH = 6378137.0
SPAN, LEAST = 5.0, 5  # étendue la plus grande d'un parc (km), machines au moins
MANY = 6  # dates du satellite pour qu'une machine soit jugée
FIRST, YEARS = 2017, range(2013, 2026)  # un parc est lu si l'outil y voit déjà ``LEAST`` machines sur la mosaïque SPOT de cette année-là
SPOT = "ORTHOIMAGERY.ORTHO-SAT.SPOT.{}"
PHOTOS = [f"ORTHOIMAGERY.ORTHOPHOTOS{y}" for y in range(2008, 2025)] + ["ORTHOIMAGERY.ORTHOPHOTOS.BDORTHO", "ORTHOIMAGERY.ORTHOPHOTOS.RVB-EXPRESS.2026"] + [f"ORTHOIMAGERY.ORTHOPHOTOS.ORTHO-EXPRESS.{y}" for y in (2023, 2024, 2025)]
SAME, ALIKE = 0.88, 0.6  # ressemblance au-dessus de laquelle deux photos sont la même ; au-dessus de laquelle un aperçu est celui de la mosaïque
KEEP = dict(status="statut", yaw_deg="lu", half_width_90_deg="marge", presence="presence", deviation_deg="ecart_outil", site_support="accord", machine_yaw_deg="rotor", shadow_yaw_deg="ombre")
ENGINE, THREADS, RATE, NEXT, LOCK = None, 20, 28.0, 0.0, threading.Lock()  # RATE : partagé entre les processus par ``start``


def trial(name):
    """Parcs de mise au point, hors jugement."""
    return int(name.split("_")[0]) % 50 == 7


def mercator(lon, lat):
    return EARTH * np.radians(lon), EARTH * np.arcsinh(np.tan(np.radians(lat)))


# --- les prises SPOT ------------------------------------------------------------------------------------------------------------------------------------------------

def ask(path, query, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(CATALOGUE + path + "?" + urllib.parse.urlencode(query), headers=AGENT), timeout=60) as r:
                return json.load(r)
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(1 + 2 * k)


def shots(a, b):
    """Prises SPOT 6-7 orthorectifiées de la France entre deux dates."""
    when = "metadata.ObservationContext.phenomenonTime.begin"
    some = [("f", "harvestername:eq:stac-ids-spot-france"), ("f", f"{when}:range:[{int(a.timestamp() * 1000)}<{int(b.timestamp() * 1000)}[")]
    n = ask("_count", some)["totalnb"]
    if n > 900:
        return shots(a, a + (b - a) / 2) + shots(a + (b - a) / 2, b)
    out = []
    for h in ask("_search", [*some, ("size", 1000), ("sort", when)])["hits"] if n else ():
        d = h.get("data", h)
        o, name = d["metadata"]["ObservationContext"], d["metadata"]["core"]["identity"]["identifier"]
        look = [c["url"] for c in (d.get("_services") or {}).get("COG", [])]
        if "ORTHO" in name and look:
            e = o["eo"]["acquisition"]
            out.append(dict(prise=name, utc=o["phenomenonTime"]["begin"], soleil=e.get("illuminationAzimuthAngle"), hauteur=e.get("illuminationElevationAngle"), incidence=e.get("incidenceAngle"), visee=e.get("azimuthAngle"),
                            contour=d["_geometry_wkt"], apercu=next((u for u in look if "/pan/" in u), look[0])))
    return out


def prises(a):
    """Contour et aperçu de chaque prise. La même est souvent publiée par deux services : une seule est gardée. ``prise`` est l'heure du passage, écrite dans son nom."""
    a.work.mkdir(parents=True, exist_ok=True)
    slots = [(dt.datetime(y, m, 1, tzinfo=dt.UTC), dt.datetime(y + (m == 10), (m + 2) % 12 + 1, 1, tzinfo=dt.UTC)) for y in YEARS for m in (1, 4, 7, 10)]
    with cf.ThreadPoolExecutor(8) as ex:
        every = sorted(sum(ex.map(lambda q: shots(*q), slots), []), key=lambda r: ("_IGN_" not in r["prise"], r["prise"]))
    seen, out = {}, []
    for r in every:
        _, _, when, service, tile, *_ = r["prise"].split("_")
        if seen.setdefault((when, tile), service) == service:
            out.append(r | dict(prise=when))
    (a.work / "prises.json").write_text(json.dumps(out))
    print(len(every), "fiches,", len(out), "gardées", dict(collections.Counter(r["utc"][:4] for r in out)))


# --- les images -----------------------------------------------------------------------------------------------------------------------------------------------------

def turn():
    """Attend son tour : ``RATE`` demandes par seconde au plus pour tous les processus. Le serveur en accepte 40."""
    global NEXT
    with LOCK:
        NEXT = max(NEXT, time.monotonic()) + 1 / RATE
        wait = NEXT - time.monotonic()
    time.sleep(max(wait, 0))


def picture(layer, x, y, half, px, kind, tries=6):
    """Carré de demi-côté ``half`` mètres au sol autour de (x, y), en Mercator ; None s'il est vide."""
    import cv2
    h = half * math.cosh(y / EARTH)
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=layer, STYLES="", CRS="EPSG:3857", BBOX=f"{x - h},{y - h},{x + h},{y + h}", WIDTH=px, HEIGHT=px, FORMAT=f"image/{kind}")
    for k in range(tries):
        turn()
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{WMS}?{urllib.parse.urlencode(q)}", headers=AGENT), timeout=60) as r:
                if "image" not in r.headers.get("Content-Type", ""):
                    raise OSError(r.read(200))
                a = cv2.imdecode(np.frombuffer(r.read(), np.uint8), cv2.IMREAD_COLOR)
            c = a[px // 4:-px // 4, px // 4:-px // 4]
            return None if ((c.max(2) == 0) | (c.min(2) == 255)).mean() > 0.3 or c.std() < 2 else a
        except OSError as e:
            if k == tries - 1:
                raise OSError(f"{layer} : {e}") from None  # l'erreur d'origine garde une connexion ouverte, et ne revient pas d'un autre processus
            time.sleep(1 + 2 * k)


def preview(url, west, south, east, north):
    """Aperçu public d'une prise, à 6 m par pixel environ : (gris, bord ouest, bord nord, maille)."""
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open("/vsicurl/" + url) as f:
        w = from_bounds(west, south, east, north, f.transform).round_offsets().round_lengths()
        a = f.read([1, 2, 3], out_shape=(3, max(1, round(w.height / 2)), max(1, round(w.width / 2))), window=w, boundless=True, fill_value=0)
        t = f.window_transform(w)
        return a.mean(0).astype(np.float32), t.c, t.f, t.a * w.width / a.shape[2]


def alike(chip, x, y, half, seen):
    """Ressemblance entre un carré de la mosaïque et un aperçu, au meilleur décalage à 4 pixels près."""
    import cv2
    a, west, north, g = seen
    h, m = half * math.cosh(y / EARTH), 4
    n = int(2 * h / g)
    small = cv2.resize(cv2.cvtColor(chip, cv2.COLOR_BGR2GRAY).astype(np.float32), (n, n), interpolation=cv2.INTER_AREA)
    c, r = round((x - h - west) / g) - m, round((north - y - h) / g) - m
    b = a[max(r, 0):r + n + 2 * m, max(c, 0):c + n + 2 * m]
    return float(cv2.matchTemplate(b, small, cv2.TM_CCOEFF_NORMED).max()) if min(r, c) >= 0 and min(b.shape) >= n and b.std() > 1 else -1.0


def scene(path, chips, x, y, half, gsd):
    """Les carrés lus autour de chaque machine, dans un seul fichier dont le reste est vide."""
    import rasterio
    from rasterio.transform import from_origin
    from rasterio.windows import Window
    k = math.cosh(y.mean() / EARTH)
    g, n = gsd * k, next(c for c in chips if c is not None).shape[0]
    west, north = x.min() - half * k, y.max() + half * k
    with rasterio.open(path, "w", driver="GTiff", width=round((x.max() - x.min()) / g) + n + 2, height=round((y.max() - y.min()) / g) + n + 2, count=3, dtype="uint8", crs="EPSG:3857",
                       transform=from_origin(west, north, g, g), tiled=True, compress="deflate", zlevel=1, sparse_ok=True) as f:
        for c, u, v in zip(chips, x, y):
            if c is not None:
                f.write(np.maximum(c[..., ::-1].transpose(2, 0, 1), 1), window=Window(round((u - west) / g - n / 2), round((north - v) / g - n / 2), n, n))


# --- la lecture -----------------------------------------------------------------------------------------------------------------------------------------------------

def start(processes):
    global ENGINE, RATE
    os.environ |= dict(CPL_VSIL_CURL_USE_HEAD="NO", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_USERAGENT=AGENT["User-Agent"], GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="60")
    logging.disable(logging.WARNING)
    from eolien.engine import Engine
    ENGINE, RATE = Engine(threads=1), RATE / processes


def grid(layer):
    """Demi-côté du carré (m), finesse (m par pixel) et format demandés."""
    return (240, 1.0, "png") if ".SPOT." in layer else (160, 0.5, "png") if ".PLEIADES." in layer else (160, 0.25, "jpeg")


def tried(f, *a):
    """Un aperçu peut manquer ou être illisible : la prise est alors ignorée."""
    try:
        return f(*a)
    except Exception:
        return None


def which(chips, x, y, half, shots, seen):
    """Prise d'origine de chaque machine : celle dont l'aperçu ressemble le plus à la mosaïque. Vide si aucune ne ressemble."""
    best = [(ALIKE, "")] * len(chips)
    for q, s in zip(shots, seen):
        if s is not None:
            best = [b if c is None else max(b, (alike(c, u, v, half, s), q["prise"]), key=lambda t: t[0]) for b, c, u, v in zip(best, chips, x, y)]
    return [b[1] for b in best]


def read(path, layer, spots, x, y, chips, source, shots):
    """Une couche d'images sur un parc, lue par l'outil livré, réglages d'origine. Les machines d'une même prise sont lues ensemble."""
    from eolien.pipeline import Settings, process_scene
    half, gsd, _ = grid(layer)
    out = []
    for name in sorted({s for s, c in zip(source, chips) if c is not None}):
        k = [i for i, (s, c) in enumerate(zip(source, chips)) if c is not None and s == name]
        utc = next((q["utc"][:19] + "Z" for q in shots if q["prise"] == name), "")
        scene(path, [chips[i] for i in k], x[k], y[k], half, gsd)
        rows, _ = process_scene(path, [spots[i] for i in k], ENGINE, Settings(use_metadata=False, acquired=utc or None))
        out += [dict(photo=layer, utc=utc, m=int(r["id"])) | {new: r[old] for old, new in KEEP.items()} for r in rows]
        Path(path).unlink()
    return out


def distinct(spots, x, y, ex):
    """Photos d'avion différentes sur ce parc : la même est parfois republiée une autre année."""
    import cv2
    k, kept = len(spots) // 2, []
    for layer, f in [(q, ex.submit(picture, q, x[k], y[k], 80, 320, "jpeg")) for q in PHOTOS]:
        a = f.result()
        if a is not None:
            a = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
            if max((float(cv2.matchTemplate(b, a[6:-6, 6:-6], cv2.TM_CCOEFF_NORMED).max()) for _, b in kept), default=0) < SAME:
                kept.append((layer, a))
    return [q for q, _ in kept]


def farm(job):
    """Un parc : la mosaïque SPOT de ``FIRST``, puis, si assez de machines y sont debout, toutes les autres images. Pendant qu'une est lue, les deux suivantes se téléchargent. Tout est écrit au fur et à mesure."""
    name, spots, pleiades, near, folder = job
    book = Path(folder) / f"{name}.jsonl"
    done = {k: v for k, v in map(json.loads, book.read_text().splitlines())} if book.exists() else {}
    x, y = mercator(np.array([p["lon"] for p in spots]), np.array([p["lat"] for p in spots]))
    box = x.min() - 600, y.min() - 600, x.max() + 600, y.max() + 600
    failed = []

    def keep(key, value):
        done[key] = value
        with book.open("a") as f:
            f.write(json.dumps([key, value]) + "\n")
        return value

    def ask_for(layer):
        half, gsd, kind = grid(layer)
        shots = [q for q in near if ".SPOT." in layer and q["utc"][:4] == layer[-4:]]
        return shots, [ex.submit(picture, layer, *q, half, round(2 * half / gsd), kind) for q in zip(x, y)], [ex.submit(tried, preview, q["apercu"], *box) for q in shots]

    def series(todo):
        ahead = {}
        for k, layer in enumerate(todo):
            for q in todo[k:k + 3]:
                if q not in ahead:
                    ahead[q] = ask_for(q)
            shots, chips, seen = ahead.pop(layer)
            try:
                chips = [f.result() for f in chips]
                source = which(chips, x, y, grid(layer)[0], shots, [f.result() for f in seen])
                keep(layer, read(str(Path(folder) / f"{name}.tif"), layer, spots, x, y, chips, source, shots))
            except Exception as e:  # panne du serveur : la série est redemandée au passage suivant
                failed.append(f"{layer} {type(e).__name__} {e}"[:300])

    first = SPOT.format(FIRST)
    with cf.ThreadPoolExecutor(THREADS) as ex:
        series([first] if first not in done else [])
        if sum(r["statut"] in ("ok", "review") for r in done.get(first, [])) >= LEAST:
            photos = done["couches"] if "couches" in done else keep("couches", distinct(spots, x, y, ex))
            series([q for q in [SPOT.format(y) for y in YEARS] + photos + pleiades if q not in done])
    return name, len(done), failed


def farms(only=None):
    """Machines de France en parcs de ``SPAN`` km au plus : {nom: machines}. Et, par parc, les années où une image Pléiades en couvre une partie."""
    from scipy.cluster.hierarchy import fcluster, linkage
    t, c = pd.read_csv(ROOT / "data" / "ign_turbines.csv"), pd.read_csv(ROOT / "data" / "ign_parcs.csv").set_index("parc")
    out = {}
    for p, g in t[t.parc.isin(c.index[c["SPOT.2019"] > 0.5])].groupby("parc"):
        if len(g) >= LEAST:
            xy = np.c_[g.lon * np.cos(np.radians(g.lat.mean())), g.lat] * 111.32
            for k, q in g.groupby(fcluster(linkage(xy, "complete"), SPAN, "distance")):
                if len(q) >= LEAST:
                    out[f"{p}_{k}"] = q.sort_values(["lon", "lat"])
    seen = c[[k for k in c if k.startswith("PLEIADES")]]
    return {n: g for n, g in out.items() if only is None or only(n)}, {n: [f"ORTHOIMAGERY.ORTHO-SAT.{k}" for k, v in seen.loc[int(n.split("_")[0])].items() if v > 0.05] for n in out}


def lire(a):
    """Lit tous les parcs. Relancée, la commande ne refait que ce qui manque."""
    import shapely
    from shapely import STRtree
    some = json.loads((a.work / "prises.json").read_text())
    shape = STRtree(shapely.from_wkt([q["contour"] for q in some], on_invalid="fix"))
    every, pleiades = farms(trial if a.essai else lambda n: not trial(n))
    folder = a.work / ("essai" if a.essai else "parcs")
    folder.mkdir(exist_ok=True)
    jobs, t0, lost = [], time.time(), 0
    for n, g in every.items():
        zone = shapely.MultiPoint(g[["lon", "lat"]].to_numpy())
        near = [{k: some[i][k] for k in ("prise", "utc", "apercu")} for i in shape.query(zone, predicate="intersects")]
        jobs.append((n, [dict(id=str(i), lon=q.lon, lat=q.lat) for i, q in enumerate(g.itertuples())], pleiades[n], near, str(folder)))
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start, initargs=(a.processus,)) as ex:
        for k, f in enumerate(cf.as_completed([ex.submit(farm, j) for j in jobs]), 1):
            name, n, failed = f.result()
            lost += len(failed)
            for q in failed:
                print("série à refaire :", name, q, flush=True)
            if k % 20 == 0 or k == len(jobs):
                print(k, "parcs sur", len(jobs), round(time.time() - t0), "s", lost, "séries à refaire", flush=True)
    gather(folder, every, a)


def gather(folder, every, a):
    """Réunit les parcs lus en deux tableaux."""
    kept, out = [], []
    for n, g in every.items():
        done = dict(map(json.loads, (folder / f"{n}.jsonl").read_text().splitlines())) if (folder / f"{n}.jsonl").exists() else {}
        seen = sum(r["statut"] in ("ok", "review") for r in done.get(SPOT.format(FIRST), []))
        kept.append(g[["id", "lon", "lat"]].round(6).assign(parc=n, m=range(len(g)), debout=seen))
        out += [r | dict(parc=n) for k, v in done.items() if k != "couches" for r in v] if seen >= LEAST else []
    size = dict(lu=1, marge=1, presence=2, ecart_outil=1, accord=2, rotor=1, ombre=1)
    d = pd.DataFrame(out).astype(dict.fromkeys(size, float)).round(size)
    d["photo"] = d.photo.str.replace("ORTHOIMAGERY.", "").str.replace("ORTHO-SAT.", "")
    machines, readings = (a.work / f"{q}_essai{s}" if a.essai else r for q, s, r in (("machines", ".csv", MACHINES), ("lectures", ".csv.gz", READINGS)))
    pd.concat(kept)[["parc", "m", "id", "lon", "lat", "debout"]].to_csv(machines, index=False)
    d[["parc", "photo", "utc", "m", *KEEP.values()]].sort_values(["parc", "photo", "m"]).to_csv(readings, index=False)
    print(len(kept), "parcs,", d.parc.nunique(), "retenus,", len(d), "vues")


# --- les jours de vol ------------------------------------------------------------------------------------------------------------------------------------------------

def flown(job):
    """Jours de vol des photos d'avion d'un parc, d'après une série du graphe de mosaïquage de l'IGN : [(année de la photo, jour)]."""
    points, series = job
    geom = "st_snaptogrid" if series == "GRAPHE.2021-2023" else "geom"  # nom du contour, propre à cette série
    q = dict(SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature", TYPENAMES=f"ORTHOIMAGERY.ORTHOPHOTOS.{series}:graphe_bdortho", OUTPUTFORMAT="application/json", PROPERTYNAME="pva,date_vol", COUNT="200",
             CQL_FILTER=f"INTERSECTS({geom}, SRID=4326;MULTIPOINT({points}))")
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{WFS}?{urllib.parse.urlencode(q)}", headers=AGENT), timeout=60) as r:
                return sorted({(int(f["properties"]["pva"]), f["properties"]["date_vol"][:10]) for f in json.load(r)["features"] if f["properties"]["date_vol"]})
        except OSError:
            if k == 4:
                raise
            time.sleep(1 + 2 * k)


def vols(a):
    """Un parc à cheval sur deux vols a deux jours ; ``actuelle`` : la photo la plus récente (couche BDORTHO)."""
    t = pd.read_csv(MACHINES)
    points = {n: ", ".join(f"({x} {y})" for x, y in zip(g.lon, g.lat)) for n, g in t[t.debout >= LEAST].groupby("parc")}
    jobs = [(n, q) for n in points for q in ("GRAPHE.2006-2010", "GRAPHE.2011-2015", "GRAPHE.2016-2020", "GRAPHE.2021-2023", "GRAPHE-MOSAIQUAGE")]
    with cf.ThreadPoolExecutor(6) as ex:
        got = ex.map(flown, [(points[n], q) for n, q in jobs])
        rows = [dict(parc=n, annee=y, jour=day, actuelle=int(q == "GRAPHE-MOSAIQUAGE")) for (n, q), days in zip(jobs, got) for y, day in days]
    d = pd.DataFrame(rows).sort_values("actuelle").drop_duplicates(["parc", "annee", "jour"], keep="last").sort_values(["parc", "jour"])
    d.to_csv(FLIGHTS, index=False)
    print(d.parc.nunique(), "parcs,", len(d), "vols")


# --- le bilan ------------------------------------------------------------------------------------------------------------------------------------------------------

def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def around(v):
    """Médiane de directions proches les unes des autres, même à cheval sur le nord."""
    v = np.asarray(v, float)
    return (v[0] + float(np.median(diff(v, v[0])))) % 360


def dated(d, days):
    """Une clé ``t`` par prise, dans l'ordre du temps. Satellite : l'heure du passage ; avion : le jour de vol s'il est connu, sinon le milieu de l'année."""
    year, day = d.photo.str.extract(r"(\d{4})")[0], days.groupby(["parc", "annee"]).jour.first()
    last = days[days.actuelle == 1].groupby("parc").jour.max()
    middle = year.fillna("2026") + "-07-01"
    of = pd.Series([day.get((p, int(y))) if isinstance(y, str) else last.get(p) for p, y in zip(d.parc, year)], d.index).fillna(middle)
    sort = np.where(d.photo.str.startswith("SPOT"), "satellite", np.where(d.photo.str.startswith("PLEIADES"), "pleiades", "avion"))
    return d.assign(sorte=sort, t=np.where(sort == "satellite", d.utc.fillna(middle + "T12:00"), of.where(sort == "avion", middle)) + " " + d.photo)


def twice(d):
    """Prises republiées une autre année dans la même sorte d'images : la moitié des machines au moins, et trois au moins, y sont lues à moins de 1,5°. La seconde ne compte pas."""
    out = set()
    for (p, _), g in d[d.statut == "ok"].groupby(["parc", "sorte"]):
        lu = g.pivot_table(index="m", columns="t", values="lu", aggfunc="first")
        v, names = lu.to_numpy(), list(lu)
        for i in range(len(names)):
            for k in range(i + 1, len(names)):
                q = np.isfinite(v[:, i]) & np.isfinite(v[:, k])
                if q.sum() >= 3 and (p, names[i]) not in out and (np.abs(diff(v[q, i], v[q, k])) < 1.5).mean() >= 0.5:
                    out.add((p, names[k]))
    return out


class Farm:
    """Les écarts utiles d'un parc (machines x prises), virage du vent retiré dans chaque sorte d'images."""

    def __init__(self, w, name, d, places, turbines):
        self.w, self.name, self.at = w, name, places
        self.ids, self.t = places.m.to_numpy(), np.unique(d.t)
        first = d.groupby("t").sorte.first().loc[self.t]
        self.sort, self.farm = first.to_numpy(), d.groupby("t").farm.apply(around).loc[self.t].to_numpy()
        self.xy = np.c_[places.lon * np.cos(np.radians(places.lat.mean())), places.lat] * 111
        self.raw = np.full((len(self.ids), len(self.t)), np.nan)
        self.raw[np.searchsorted(self.ids, d.m), np.searchsorted(self.t, d.t)] = d.ecart_outil
        self.gaps = self.straight(self.raw)
        self.wake = np.array([self.behind(x, y, turbines) for x, y in zip(places.lon, places.lat)])
        self.order = np.argsort(np.hypot(*(self.xy[:, None] - self.xy[None]).transpose(2, 0, 1)), 1)

    def behind(self, lon, lat, turbines):
        """À chaque prise, une autre machine est-elle en amont, à moins de ``WAKE_M`` et ``WAKE_DEG`` ?"""
        x, y = (turbines[:, 0] - lon) * 111320 * np.cos(np.radians(lat)), (turbines[:, 1] - lat) * 110570
        far = np.hypot(x, y)
        k = (far > 60) & (far < self.w.WAKE_M)
        return (np.abs(diff(self.farm[:, None], np.degrees(np.arctan2(x[k], y[k]))[None])) <= self.w.WAKE_DEG).any(1)

    def straight(self, gaps):
        from eolien.offsets import MIN_DATES
        out = gaps.copy()
        for k in np.unique(self.sort):
            v = gaps[:, self.sort == k]
            some = np.flatnonzero(np.isfinite(v).sum(1) >= MIN_DATES)
            if len(some):
                out[np.ix_(some, self.sort == k)] -= self.w.turn(self.xy[some], np.nanmean(v[some], 1))[:, None]
        return out

    def alerts(self, gaps):
        """« eolien offsets » sur les seules images du satellite : {machine: ligne du verdict}, à ``MANY`` dates ou plus."""
        from eolien.offsets import judge
        v = gaps[:, self.sort == "satellite"]
        rows = judge({i: list(g[np.isfinite(g)]) for i, g in enumerate(v)}, dict.fromkeys(range(len(v)), v.shape[1]))[0]
        return {r["id"]: r for r in rows if r["dates"] >= MANY and r["verdict"] == "écart persistant"}

    def sieve(self, i, r, gaps):
        """Critère 4 sur une machine signalée, sauf le relief et l'œil : une ligne par condition."""
        side, g = np.sign(r["offset_deg"]), gaps[i]
        seen = np.isfinite(g)
        own = [float(np.mean(v[np.isfinite(v)])) if np.isfinite(v).sum() >= 3 else None for v in gaps[self.order[i]]]
        beside = [v for v in own[1:] if v is not None][:2]

        def part(k):
            q = seen & k
            return dict(dates=int(q.sum()), ecart=round(float(np.median(g[q])), 1) if q.any() else None)
        plane = g[seen & (self.sort == "avion")]
        out = dict(satellite=dict(dates=r["dates"], ecart=round(r["offset_deg"], 1)), avion=dict(dates=len(plane), ecart=round(float(plane.mean()), 1) if len(plane) else None),
                   ensemble=dict(dates=int(seen.sum()), ecart=round(float(np.mean(g[seen])), 1), meme_cote=round(float((np.sign(g[seen]) == side).mean()), 2)),
                   plus_que_ses_voisines=round(float(min(side * (own[0] - v) for v in beside)), 1) if own[0] is not None and len(beside) == 2 else None,
                   sans_sillage=part(~self.wake[i]), vent_d_est=part(self.farm < 180), vent_d_ouest=part(self.farm >= 180))

        def firm(q, least, size):
            return bool(q["dates"] >= least and q["ecart"] is not None and side * q["ecart"] >= size)
        out["conditions"] = dict(satellite=firm(out["satellite"], MANY, 10), avion=firm(out["avion"], 3, 7), ensemble=bool(seen.sum() >= 10 and out["ensemble"]["meme_cote"] >= 0.85),
                                 voisines=bool((out["plus_que_ses_voisines"] or 0) >= 10), sans_sillage=firm(out["sans_sillage"], 3, 10), est_et_ouest=firm(out["vent_d_est"], 3, 7) and firm(out["vent_d_ouest"], 3, 7))
        return out

    def place(self, i):
        q = self.at.iloc[i]
        return dict(parc=self.name, machine=int(self.ids[i]), id=q.id, lon=round(float(q.lon), 6), lat=round(float(q.lat), 6))


def both_kinds(farms, draws=4000):
    """Critère 2 : l'écart durable vu par le satellite et celui vu d'avion, sur la même machine puis entre plus proches voisines. Parcs tirés au sort pour les intervalles."""
    own, near = [], []
    for f in farms:
        some = {k: np.isfinite(f.gaps[:, f.sort == k]).sum(1) for k in ("satellite", "avion")}
        k = np.flatnonzero((some["satellite"] >= MANY) & (some["avion"] >= 3))
        if len(k):
            s, p = (np.nanmean(f.gaps[k][:, f.sort == q], 1) for q in ("satellite", "avion"))
            own.append(np.c_[s, p])
            if len(k) >= 3:
                side = [min((j for j in range(len(k)) if j != i), key=lambda j: np.hypot(*(f.xy[k[i]] - f.xy[k[j]]))) for i in range(len(k))]  # noqa: B023
                near.append((len(own) - 1, np.r_[np.c_[s, p[side]], np.c_[s[side], p]]))
    beside = dict(near)

    def both(k):
        a, b = (float(np.cov(np.concatenate(q).T)[0, 1]) for q in ([own[i] for i in k], [beside[i] for i in k if i in beside]))
        return a, b
    rng, every = np.random.default_rng(0), np.concatenate(own)
    (a, b), tries = both(range(len(own))), np.array([both(rng.integers(len(own), size=len(own))) for _ in range(draws)])
    return dict(machines=len(every), parcs=len(own), covariance=round(a, 1), intervalle_95=[round(float(v), 1) for v in np.quantile(tries[:, 0], (0.025, 0.975))], correlation=round(float(np.corrcoef(every.T)[0, 1]), 2),
                ecart_type_durable=round(float(np.sqrt(max(a, 0))), 1), part_commune_avec_la_voisine=round(b / a, 2), part_commune_95=[round(float(v), 2) for v in np.quantile(tries[:, 1] / tries[:, 0], (0.025, 0.975))])


def by_chance(farms, draws=200, met=6):
    """Critère 4, sauf le relief et l'œil, quand chaque machine reçoit les photos d'avion d'une autre du même parc : nombre moyen de machines qui remplissent ``met`` conditions sur six."""
    rng, n = np.random.default_rng(0), 0
    for f in farms:
        found = {i: r for i, r in f.alerts(f.gaps).items() if abs(r["offset_deg"]) >= 10}
        if found:
            plane = np.flatnonzero(f.sort == "avion")
            for _ in range(draws):
                q = rng.permutation(len(f.ids))
                other = np.empty(len(q), int)
                other[q] = np.roll(q, 1)  # chacune reçoit celles d'une autre, jamais les siennes
                gaps = f.gaps.copy()
                gaps[:, plane] = f.gaps[np.ix_(other, plane)]
                n += sum(sum(f.sieve(i, r, gaps)["conditions"].values()) == met for i, r in found.items())
    return round(n / draws, 2)


def missed(farms):
    """Défaut ajouté à une machine, une à la fois, sur les deux sortes d'images : part retrouvée par le critère 4, sauf le relief et l'œil."""
    from eolien.offsets import MAX_DEVIATION
    out = {str(q): [] for q in (5, 10, 15)}
    for f in farms:
        n = {k: np.isfinite(f.raw[:, f.sort == k]).sum(1) for k in ("satellite", "avion")}
        for i in np.flatnonzero((n["satellite"] >= MANY) & (n["avion"] >= 3) & (np.isfinite(f.raw).sum(1) >= 10)):
            for size in (5, 10, 15):
                for side in (1, -1):
                    raw = f.raw.copy()
                    raw[i] += side * size
                    raw[i, np.abs(raw[i]) > MAX_DEVIATION] = np.nan
                    gaps = f.straight(raw)
                    r = f.alerts(gaps).get(i)
                    out[str(size)].append(bool(r and np.sign(r["offset_deg"]) == side and all(f.sieve(i, r, gaps)["conditions"].values())))
    return dict(machines=len(out["5"]) // 2, retrouves={k: round(float(np.mean(v)), 2) for k, v in out.items()} if out["5"] else None)


def stuck(name, places, d):
    """Critère 5, sauf l'œil : machines qui gardent la même direction au sol pendant que leur parc tourne."""
    from eolien.offsets import MIN_SUPPORT
    out = []
    for m, g in d.sort_values("t").groupby("m"):
        lu, farm = g.lu.to_numpy(), ((g.lu - g.ecart_outil) % 360).to_numpy()
        away, best = (g.ecart_outil.abs() > 30).to_numpy() & (g.accord >= MIN_SUPPORT).to_numpy(), None
        for a in np.flatnonzero(away):
            for b in np.flatnonzero(away)[::-1]:
                if b < a + 2:
                    break
                v = diff(lu[a:b + 1], lu[a])
                k = np.flatnonzero(away[a:b + 1]) + a
                if np.ptp(v) <= 20 and len(k) >= 3:
                    turn = max(abs(diff(farm[i], farm[j])) for i in k for j in k)
                    if turn > 40 and (best is None or len(k) > best["dates_a_plus_de_30"]):
                        q = places[places.m == m].iloc[0]
                        best = dict(parc=name, machine=int(m), id=q.id, lon=round(float(q.lon), 6), lat=round(float(q.lat), 6), dates_a_plus_de_30=len(k), lectures=int(b - a + 1), de=g.t.iloc[a][:10], a=g.t.iloc[b][:10], direction=round((lu[a] + float(np.median(v))) % 360),
                                    le_parc_a_tourne_de=round(float(turn)), detail=[f"{t[:10]} {t.split(' ', 1)[1]} : {u:.0f} ; parc {p:.0f}" for t, u, p in zip(g.t.iloc[a:b + 1], lu[a:b + 1], farm[a:b + 1])])
                    break
        if best:
            out.append(best)
    return out


def vanished(parc, g):
    """Machines lues trois fois au moins, puis absentes de deux images de suite, à six mois d'écart au moins, où quatre voisines sur cinq sont vues."""
    days, machines = np.unique(g.t), np.unique(g.m)
    st = g.pivot_table(index="m", columns="t", values="statut", aggfunc="first").reindex(index=machines, columns=days).to_numpy(object)
    seen, read, out = np.isin(st, ["ok", "review"]), st == "ok", []
    known = np.cumsum(read, 1) - read  # lectures d'avant chaque image
    judged = np.isin(st, ["ok", "review", "no_turbine"]) & (known >= 1)

    def good(i, k):
        o = np.flatnonzero(judged[:, k] & (np.arange(len(machines)) != i))
        return len(o) >= 4 and seen[o, k].mean() >= 0.8
    for i, m in enumerate(machines):
        k = 0
        while k < len(days):
            if st[i, k] != "no_turbine" or known[i, k] < 3:
                k += 1
                continue
            end = next((j for j in range(k, len(days)) if read[i, j]), len(days))
            away = [j for j in range(k, end) if st[i, j] == "no_turbine" and good(i, j)]
            if len(away) >= 2 and (pd.Timestamp(days[away[-1]][:10]) - pd.Timestamp(days[away[0]][:10])).days >= 182:
                before = np.flatnonzero(read[i, :away[0]])
                out.append(dict(parc=parc, machine=int(m), derniere_lecture=days[before[-1]][:10], absente_de=days[away[0]][:10], absente_a=days[away[-1]][:10], images=[days[j].split(" ", 1)[1] for j in away],
                                lectures_avant=len(before), relectures=int(read[i, away[-1]:].sum()), relue_le=days[end][:10] if end < len(days) else None))
            k = end
    return out


def lost(d, places):
    """Toutes les machines qui manquent sur les images, avec leur place."""
    at = places.set_index(["parc", "m"])
    rows = [r | dict(id=at.loc[(r["parc"], r["machine"]), "id"], lon=round(float(at.loc[(r["parc"], r["machine"]), "lon"]), 6), lat=round(float(at.loc[(r["parc"], r["machine"]), "lat"]), 6))
            for parc, g in d.groupby("parc") for r in vanished(parc, g)]
    judged = d[d.statut == "ok"].groupby(["parc", "m"]).size()
    return dict(machines_lues_3_fois=int((judged >= 3).sum()), machines=len({(r["parc"], r["machine"]) for r in rows}), periodes_suivies_d_un_retour=sum(r["relectures"] > 0 for r in rows), periodes=rows)


def disparues(a):
    d, _, places, _ = load()
    out = lost(d, places)
    (ROOT / "results" / "france_disparues.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: v for k, v in out.items() if k != "periodes"})


def load():
    """Lectures datées, sans prise en double ; et leur part utile, avec la direction du parc."""
    yearly = sibling("67_yearly_photos")
    d, places = dated(pd.read_csv(READINGS), pd.read_csv(FLIGHTS)), pd.read_csv(MACHINES)
    again = twice(d)
    d = d[[q not in again for q in zip(d.parc, d.t)]]
    ok = yearly.usable(d)
    return d, ok.assign(farm=(ok.lu - ok.ecart_outil) % 360), places[places.debout >= LEAST], len(again)


def relief(a):
    """Relief autour des parcs où une machine passe le reste du critère 4 : déviation du vent calculée comme à l'essai 6."""
    w = sibling("65_without_operator")
    rows = []
    for f in {q["parc"]: q["farm"] for q in candidates(w, *load()[1:3])[1]}.values():
        lon, lat = f.at.lon.mean(), f.at.lat.mean()
        fields = w.flow(w.ground(lon, lat))
        for q in f.at.itertuples():
            j, i = round((q.lat - lat) * 110570 / w.STEP + w.SIDE / 2), round((q.lon - lon) * 111320 * np.cos(np.radians(lat)) / w.STEP + w.SIDE / 2)
            rows.append(dict(parc=f.name, m=q.m, **{k: round(float(v[j, i]), 4) for k, v in zip(("a", "b", "acceleration"), fields)}))
        print(f.name, len(f.at), "machines", flush=True)
    pd.DataFrame(rows, columns=["parc", "m", "a", "b", "acceleration"]).to_csv(RELIEF, index=False)


def candidates(w, ok, places):
    """(parcs, machines signalées par le satellite à 10° ou plus qui passent tout le critère 4 sauf le relief et l'œil)."""
    turbines = pd.read_csv(ROOT / "data" / "ign_turbines.csv")[["lon", "lat"]].to_numpy()
    at = dict(list(places.groupby("parc")))
    farms = [Farm(w, n, g, at[n], turbines) for n, g in ok.groupby("parc")]
    found = []
    for f in farms:
        for i, r in f.alerts(f.gaps).items():
            q = f.sieve(i, r, f.gaps)
            if all(q["conditions"].values()):
                found.append(dict(parc=f.name, farm=f, i=i) | q)
    return farms, found


def hill(w, f, i):
    """Part de l'écart durable que le relief explique (calcul de l'essai 6)."""
    r = pd.read_csv(RELIEF).query("parc == @f.name").set_index("m").loc[f.ids]
    k = np.isfinite(f.gaps)
    shift = np.array([w.bend(r, t).to_numpy() for t in f.farm]).T
    shift = np.where(k, shift - np.median(shift, 0), np.nan)
    own = np.nanmean(shift, 1)
    return round(float(own[i]), 1), round(float(own[i] / np.nanmean(f.gaps[i])), 2)


def bilan(added=True):
    """``added`` : avec le tirage au sort et les défauts ajoutés, le plus long du calcul."""
    w, yearly = sibling("65_without_operator"), sibling("67_yearly_photos")
    d, ok, places, again = load()
    farms, found = candidates(w, ok, places)
    sure = d[(d.statut == "ok") & (d.accord >= 0.8)]
    near = sure.ecart_outil.abs()
    dates = {k: np.concatenate([np.isfinite(f.gaps[:, f.sort == k]).sum(1) for f in farms]) for k in ("satellite", "avion", "pleiades")}
    out = dict(parcs=places.parc.nunique(), machines=len(places), vues=len(d), prises_republiees=again, statuts={k: v.value_counts().to_dict() for k, v in d.groupby("sorte").statut}, dates_utiles_par_machine={k: round(float(v.mean()), 1) for k, v in dates.items()},
               machines_a_10_dates=int((sum(dates.values()) >= 10).sum()))
    out["critere_1"] = {k: dict(lectures=len(v), a_moins_de_20=round(float((v < 20).mean()), 3), a_l_envers=round(float((v > 90).mean()), 3)) for k, v in near.groupby(sure.sorte)}
    out["critere_2"] = both_kinds(farms)
    flagged = [(f, i, r) for f in farms for i, r in f.alerts(f.gaps).items()]
    seen = [(r["offset_deg"], np.nanmean(v)) for f, i, r in flagged if np.isfinite(v := f.gaps[i, f.sort == "avion"]).sum() >= 3]
    side = np.array([np.sign(s) * p / abs(s) for s, p in seen])
    out["critere_3"] = dict(signalees_par_le_satellite=len(flagged), vues_d_avion=len(seen), meme_cote=round(float((side > 0).mean()), 2) if len(side) else None, part_de_l_ecart_retrouvee=round(float(np.median(side)), 2) if len(side) else None)
    big = [(f, i, r) for f, i, r in flagged if abs(r["offset_deg"]) >= 10]
    steps = pd.DataFrame([f.sieve(i, r, f.gaps)["conditions"] for f, i, r in big])
    out["critere_4"] = dict(signalees_a_10_degres=len(big), conditions_remplies={k: int(v.sum()) for k, v in steps.items()}, retenues=[])
    for q in found:
        f, i = q.pop("farm"), q.pop("i")
        size, share = hill(w, f, i) if RELIEF.exists() else (None, None)
        out["critere_4"]["retenues"].append(f.place(i) | q | dict(relief=size, part_du_relief=share, relief_tenu=bool(share is not None and abs(share) < 0.25)))
    out["critere_5"] = sum((stuck(n, places[places.parc == n], g) for n, g in d[(d.statut == "ok") & d.ecart_outil.notna()].groupby("parc")), [])
    flat = [pd.DataFrame(dict(m=f.ids[r], t=f.t[c], ecart_outil=f.gaps[r, c], farm=f.farm[c], id=f.at.id.to_numpy()[r], lon=f.at.lon.to_numpy()[r], lat=f.at.lat.to_numpy()[r], numero=f.ids[r], case=f.name)) for f in farms for r, c in [np.nonzero(np.isfinite(f.gaps))] if len(f.ids) >= 4 and len(r)]
    tables = [yearly.table(g) for g in flat]
    test = yearly.Changes(tables)
    turbines = pd.read_csv(ROOT / "data" / "ign_turbines.csv")
    out["critere_6"] = yearly.changed(w, {g.case.iloc[0]: g for g in flat}, Beside(turbines, places), test)
    if added:
        out["critere_4"] |= dict(par_hasard=by_chance(farms), defauts_ajoutes=missed(farms))
        out["critere_6"]["sauts_ajoutes"] = yearly.known(tables, test)
    return out


def taught(places):
    """Machines des zones d'apprentissage des réseaux : même découpage du pays que scripts/27_fetch_ign.py, où un parc entier est d'un seul côté."""
    known, zone = pd.read_csv(ROOT / "data" / "ign_turbines.csv"), sibling("27_fetch_ign").split
    side = known.parc.map({n: zone(g.lon.median(), g.lat.median()) for n, g in known.groupby("parc")}).to_numpy()
    x, y = known.lon.to_numpy() * 111320 * np.cos(np.radians(46.5)), known.lat.to_numpy() * 110540
    near = [int(np.argmin((x - a) ** 2 + (y - b) ** 2)) for a, b in zip(places.lon * 111320 * np.cos(np.radians(46.5)), places.lat * 110540)]
    return pd.Series(side[near] == "train", pd.MultiIndex.from_frame(places[["parc", "m"]]))


def relecture(a=None):
    """Trois questions du relecteur, après les résultats : le chiffre du critère 1 avec la méthode des autres essais, puis hors des zones d'apprentissage ; et ce que vaut « à une condition près »."""
    w, c = sibling("65_without_operator"), sibling("63_cbers")
    d, ok, places, _ = load()
    share = lambda v: dict(lectures=len(v), a_moins_de_20=round(float((v < 20).mean()), 3), a_l_envers=round(float((v > 90).mean()), 3))  # noqa: E731
    every = {}
    for kind, least in (("satellite", 6), ("avion", 3)):
        farms = [c.readable(g) for _, g in d[d.sorte == kind].groupby("parc")]
        every[kind] = share(pd.concat([c.persistent(g)[2].abs() for g in farms if g.t.nunique() >= least]))
    known = taught(places)
    seen = d.drop_duplicates(["parc", "m"])[["parc", "m"]]
    sure = d[(d.statut == "ok") & (d.accord >= 0.8) & (d.sorte == "satellite")]
    away = ~known.loc[list(zip(sure.parc, sure.m))].to_numpy()
    farms, _ = candidates(w, ok, places)
    big = [(f, i, r) for f in farms for i, r in f.alerts(f.gaps).items() if abs(r["offset_deg"]) >= 10]
    met = [sum(f.sieve(i, r, f.gaps)["conditions"].values()) for f, i, r in big]
    return dict(toutes_les_dates=every, zones_d_apprentissage=dict(machines=len(seen), dedans=int(known.loc[list(zip(seen.parc, seen.m))].sum()), satellite_dehors=share(sure.ecart_outil.abs()[away])),
                a_une_condition_pres=dict(machines=sum(n == 5 for n in met), par_hasard=by_chance(farms, met=5)))


class Beside:
    """Directions des machines voisines, calculées à la demande : se lit comme le tableau ``near`` du script 67."""

    def __init__(self, turbines, places):
        self.at, self.xy = places.drop_duplicates("id").set_index("id")[["lon", "lat"]], turbines[["lon", "lat"]].to_numpy()

    @property
    def id(self):
        return self

    def __eq__(self, name):
        lon, lat = self.at.loc[name]
        x, y = (self.xy[:, 0] - lon) * 111320 * np.cos(np.radians(lat)), (self.xy[:, 1] - lat) * 110570
        far = np.hypot(x, y)
        k = (far > 60) & (far < 1500)
        return pd.DataFrame(dict(vers=np.degrees(np.arctan2(x[k], y[k])) % 360))

    __hash__ = None

    def __getitem__(self, some):
        return some


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["prises", "lire", "vols", "relief", "bilan", "relecture", "disparues"])
    ap.add_argument("--work", type=Path, default=Path("france"))
    ap.add_argument("--processus", type=int, default=6)
    ap.add_argument("--essai", action="store_true", help="seulement les parcs de mise au point")
    A = ap.parse_args()
    if A.etape == "bilan":
        REPORT.write_text(json.dumps(bilan(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(REPORT)
    elif A.etape == "relecture":
        REPORT.with_name("france_relecture.json").write_text(json.dumps(relecture(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        dict(prises=prises, lire=lire, vols=vols, relief=relief, disparues=disparues)[A.etape](A)
