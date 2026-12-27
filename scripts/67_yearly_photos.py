"""Photos d'avion refaites chaque année, à 25 cm : chercher des machines mal alignées aux Pays-Bas et en Flandre (docs/protocole_solutions.md, essai 8).

L'outil livré lit chaque photo telle quelle, sans l'heure de prise, que ces mosaïques ne donnent pas : la machine seule est lue, pas son ombre.

    python scripts/67_yearly_photos.py lire --turbines turbines.parquet   # choisit les parcs, télécharge et lit -> results/annuel_parcs.csv et annuel_lectures.csv

  Pays-Bas : Beeldmateriaal Nederland, par PDOK, CC BY 4.0. Flandre : Digitaal Vlaanderen, licence de données ouvertes gratuite, source à citer. Photos non redistribuées ici.
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import io
import json
import multiprocessing
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FARMS, READINGS = (ROOT / "results" / f for f in ("annuel_parcs.csv", "annuel_lectures.csv"))
GSD, HALF, CELL, LEAST = 0.25, 160, 4000, 8  # finesse demandée, demi-côté lu autour de chaque machine, côté d'une case (m) ; machines par parc
TRIAL = {(10, 88), (43, 123), (43, 124), (10, 87)}  # cases de mise au point, hors jugement (colonne et ligne de la grille néerlandaise)
FIRST = dict(nl="2017_ortho25", vl="OMWRGB16VL")  # un parc est lu si l'outil y voit déjà ``LEAST`` machines cette année-là
SOURCES = {
    "nl": ("https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0", 28992,
           [f"{y}_ortho25" for y in (2016, 2017, 2018, 2019, 2020, 2022, 2023, 2024, 2025)] + [f"{y}_orthoHR" for y in range(2021, 2027)]),
    "vl": ("https://geo.api.vlaanderen.be/OMW/wms", 31370, [f"OMWRGB{y}VL" for y in range(12, 27)]),
}
KEEP = dict(status="statut", yaw_deg="lu", half_width_90_deg="marge", presence="presence", deviation_deg="ecart_outil", site_support="accord", hub_east_m="est", hub_north_m="nord", reasons="raisons")
SIDE, PRIOR, CLIP = 4, 16, 4  # test de changement : dates au moins de chaque côté, poids de la dispersion du parc, écart le plus grand compté
ENGINE = None


def picture(url, layer, epsg, x0, y1, side, tries=5):
    """Carré de photo dont (x0, y1) est le coin nord-ouest, ou None s'il est vide."""
    from PIL import Image
    n = round(side / GSD)
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=layer, STYLES="", CRS=f"EPSG:{epsg}", BBOX=f"{x0},{y1 - side},{x0 + side},{y1}", WIDTH=n, HEIGHT=n, FORMAT="image/jpeg")
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}?{urllib.parse.urlencode(q)}", headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
                if "image" not in r.headers.get("Content-Type", ""):
                    raise OSError(r.read(200))
                a = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"))
            return a if a.std() > 3 else None
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(2 + 3 * k)


def scene(job):
    """Une année d'un parc : les carrés autour de chaque machine, dans un seul fichier dont le reste est vide."""
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.windows import Window
    path, source, layer, spots = job
    url, epsg, _ = SOURCES[source]
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform([p["lon"] for p in spots], [p["lat"] for p in spots])
    west, north = np.floor(np.array(x) - HALF), np.ceil(np.array(y) + HALF)
    x0, y1, n = west.min(), north.max(), round(2 * HALF / GSD)
    full, path = 0, Path(path)
    if all(picture(url, layer, epsg, west[i], north[i], 2 * HALF) is None for i in {0, len(west) // 2, len(west) - 1}):  # hors du pays : inutile de tout demander
        return 0
    with rasterio.open(path, "w", driver="GTiff", width=int((west.max() - x0) / GSD) + n, height=int((y1 - north.min()) / GSD) + n, count=3, dtype="uint8", crs=f"EPSG:{epsg}",
                       transform=from_origin(x0, y1, GSD, GSD), tiled=True, compress="deflate", sparse_ok=True, bigtiff="YES") as f:
        for u, v in zip(west, north):
            a = picture(url, layer, epsg, u, v, 2 * HALF)
            if a is not None:
                f.write(a.transpose(2, 0, 1), window=Window(int((u - x0) / GSD), int((y1 - v) / GSD), n, n))
                full += 1
    return full


def start():
    global ENGINE
    from eolien.engine import Engine
    ENGINE = Engine()


def read(job):
    """Une année d'un parc, lue par l'outil livré, réglages d'origine."""
    from eolien.pipeline import Settings, process_scene
    path, _, layer, spots = job
    if not scene(job):
        Path(path).unlink(missing_ok=True)
        return []
    rows, rep = process_scene(path, spots, ENGINE, Settings(use_metadata=False))
    Path(path).unlink()
    return [dict(photo=layer, m=int(r["id"]), penche_est=rep.mast_lean_m[0], penche_nord=rep.mast_lean_m[1]) | {new: r[old] for old, new in KEEP.items()} for r in rows]


def cells(turbines):
    """Cases de 4 km avec au moins ``LEAST`` machines autour des Pays-Bas et de la Flandre : {(colonne, ligne): machines}."""
    from pyproj import Transformer
    t = pd.read_parquet(turbines)
    t = t[t.lon.between(2.4, 7.4) & t.lat.between(50.6, 53.7)]
    x, y = Transformer.from_crs(4326, 28992, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())
    return {k: g.sort_values(["lon", "lat"]) for k, g in t.groupby([(x // CELL).astype(int), (y // CELL).astype(int)]) if len(g) >= LEAST and k not in TRIAL}


def lire(a):
    """Première photo de chaque case, dans les deux pays ; puis toutes les autres là où assez de machines sont déjà debout."""
    farms = {f"{c:03d}_{r:03d}": g for (c, r), g in cells(a.turbines).items()}
    spots = {n: [dict(id=str(i), lon=q.lon, lat=q.lat) for i, q in enumerate(g.itertuples())] for n, g in farms.items()}
    a.work.mkdir(parents=True, exist_ok=True)
    kept, out = [], []

    def job(name, source, layer):
        return str(a.work / f"{name}_{layer}.tif"), source, layer, spots[name]
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
        first = {(n, s): ex.submit(read, job(n, s, FIRST[s])) for n in farms for s in SOURCES}
        later = {}
        for (n, s), f in first.items():
            d = pd.DataFrame(f.result())
            seen = int(d.statut.isin(["ok", "review"]).sum()) if len(d) else 0
            if len(d):
                kept.append(dict(parc=n, source=s, machines=len(d), deja_debout=seen, lu=seen >= LEAST))
            if seen >= LEAST:
                out.append(d.assign(parc=n, source=s))
                later |= {(n, s, k): ex.submit(read, job(n, s, k)) for k in SOURCES[s][2] if k != FIRST[s]}
        print(len(farms), "cases,", len(kept), "photographiées,", sum(k["lu"] for k in kept), "retenues,", len(later), "séries à lire", flush=True)
        for k, ((n, s, _), f) in enumerate(later.items()):
            out.append(pd.DataFrame(f.result()).assign(parc=n, source=s))
            if k % 50 == 0:
                print(k, time.strftime("%H:%M:%S"), flush=True)
    d = pd.concat(out, ignore_index=True)
    at = pd.concat([g.reset_index(drop=True).rename_axis("m").reset_index().assign(parc=n) for n, g in farms.items()]).set_index(["parc", "m"])
    d = d.join(at[["id", "lon", "lat"]].round(6), on=["parc", "m"]).round(dict(lu=1, marge=1, presence=2, ecart_outil=1, accord=2, est=1, nord=1, penche_est=1, penche_nord=1))
    pd.DataFrame(kept).to_csv(FARMS, index=False)
    d[["parc", "source", "photo", "m", "id", "lon", "lat", "statut", "lu", "marge", "presence", "ecart_outil", "accord", "est", "nord", "penche_est", "penche_nord", "raisons"]].sort_values(["parc", "source", "photo", "m"]).to_csv(READINGS, index=False)


# --- le bilan ------------------------------------------------------------------------------------------------------------------------------------------------------

def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def usable(d):
    """Lectures que ``eolien offsets`` garde : machine acceptée, parc d'accord avec lui-même, 45° d'écart au plus."""
    from eolien import offsets
    return d[[offsets.usable(dict(status=s, deviation_deg=str(g), site_support=a)) is not None for s, g, a in zip(d.statut, d.ecart_outil, d.accord)]]


def table(d):
    """Écarts au parc d'après l'outil (machines x dates), et dispersion du parc à chaque date : au moins 4°, 10° s'il y a trop peu de machines."""
    ids, dates = np.unique(d.m), np.unique(d.t)
    gaps = np.full((len(ids), len(dates)), np.nan)
    gaps[np.searchsorted(ids, d.m), np.searchsorted(dates, d.t)] = d.ecart_outil
    left = np.abs(gaps - np.nanmedian(gaps, 1, keepdims=True))
    return ids, dates, gaps, np.where(np.isfinite(gaps).sum(0) >= 4, np.maximum(1.4826 * np.nanmedian(left, 0), 4.0), 10.0)


def best_split(u):
    """Pour chaque ligne (écarts divisés par la dispersion du jour, dans l'ordre des dates) : netteté du meilleur partage en un avant et un après, et sa place.
    C'est un test de Student dont la dispersion est tirée vers 1, celle du parc : quinze dates ne suffisent pas à l'estimer pour une seule machine."""
    n = u.shape[1]
    k = np.arange(SIDE, n - SIDE + 1)
    one, two = np.cumsum(u, 1), np.sum(u * u, 1)[:, None]
    before, after = one[:, k - 1] / k, (one[:, -1:] - one[:, k - 1]) / (n - k)
    spread = (PRIOR + np.maximum(two - k * before**2 - (n - k) * after**2, 0)) / (PRIOR + n - 2)
    t = np.abs(after - before) / np.sqrt(spread * (1 / k + 1 / (n - k)))
    return t.max(1), k[t.argmax(1)]


class Changes:
    """Test d'un changement d'écart. Le hasard est imité en tirant des écarts parmi ceux de toutes les machines, chacun compté depuis la médiane de la sienne."""

    def __init__(self, tables, seed=0):
        rest = []
        for _, _, gaps, spread in tables:
            n = np.isfinite(gaps).sum(1, keepdims=True)
            r = (gaps - np.nanmedian(gaps, 1, keepdims=True)) / spread * np.sqrt(n / np.maximum(n - 1, 1))
            rest.append(r[(n >= 8) & np.isfinite(r)])
        self.rest, self.rng, self.luck = np.clip(np.concatenate(rest), -CLIP, CLIP), np.random.default_rng(seed), {}

    def chance(self, n, score):
        """Part des suites de ``n`` écarts tirés au hasard dont un partage est aussi net."""
        if n not in self.luck:
            self.luck[n] = np.sort(np.concatenate([best_split(self.rng.choice(self.rest, (20000, n)))[0] for _ in range(20)]))
        q = self.luck[n]
        return (1 + len(q) - np.searchsorted(q, score - 1e-9)) / (1 + len(q))

    def __call__(self, gaps, spread):
        """(place du changement, saut en degrés, probabilité d'un partage aussi net par hasard)."""
        u = gaps / spread
        score, at = best_split((np.median(u) + np.clip(u - np.median(u), -CLIP, CLIP))[None])
        k = int(at[0])
        return k, float(np.average(gaps[k:], weights=spread[k:] ** -2) - np.average(gaps[:k], weights=spread[:k] ** -2)), self.chance(len(gaps), score[0])


def known(tables, test, most=999, seed=0):
    """Ce que vaut le test sur ces lectures : part des machines sous chaque probabilité, puis part des sauts ajoutés qu'il voit (seuil : 5 % divisés par le nombre de machines)."""
    rng, some = np.random.default_rng(seed), []
    for _, _, gaps, spread in tables:
        for g in gaps:
            t = np.flatnonzero(np.isfinite(g))
            if len(t) >= 10:
                t = np.sort(rng.choice(t, most, replace=False)) if len(t) > most else t
                some.append((g[t], spread[t]))
    p = np.array([test(*q)[2] for q in some])
    out = dict(machines=len(some), part_sous={str(x): round(float((p < x).mean()), 3) for x in (0.1, 0.01, 0.001)}, sauts_vus={})
    for size in (10, 15, 20):
        hits = []
        for g, s in some * 3:
            y = g.copy()
            y[rng.integers(SIDE, len(y) - SIDE + 1):] += size * rng.choice([-1, 1])
            _, jump, chance = test(y, s)
            hits.append(chance <= 0.05 / len(some) and abs(jump) >= 10)
        out["sauts_vus"][str(size)] = round(float(np.mean(hits)), 2)
    return out


def regler(_):
    """Le test de changement, essayé sur les lectures CBERS des essais 6 et 7, réduites à 15 dates au plus."""
    w = sibling("65_without_operator")
    c = w.sibling("63_cbers")
    d = usable(w.whole_farms(c, pd.concat([pd.read_csv(c.READINGS), pd.read_csv(c.OTHERS)], ignore_index=True)))
    tables = [table(g) for _, g in d.groupby("parc")]
    return known(tables, Changes(tables), 15)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "regler"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--work", type=Path, default=Path("annuel"))
    ap.add_argument("--processus", type=int, default=8)
    A = ap.parse_args()
    if A.etape == "lire":
        lire(A)
    else:
        print(json.dumps(regler(A), ensure_ascii=False, indent=1))
