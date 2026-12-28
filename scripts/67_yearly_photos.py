"""Photos d'avion refaites chaque année, à 25 cm : chercher des machines mal alignées aux Pays-Bas et en Flandre (docs/protocole_solutions.md, essai 8).

L'outil livré lit chaque photo telle quelle, sans l'heure de prise, que ces mosaïques ne donnent pas : la machine seule est lue, pas son ombre.

    python scripts/67_yearly_photos.py lire --turbines turbines.parquet       # choisit les parcs, télécharge et lit -> results/annuel_parcs.csv et annuel_lectures.csv
    python scripts/67_yearly_photos.py voisines --turbines turbines.parquet   # machines à moins de 1 500 m -> results/annuel_voisines.csv
    python scripts/67_yearly_photos.py bilan                                  # sans image -> results/annuel_bilan.json

  Pays-Bas : Beeldmateriaal Nederland, par PDOK, CC BY 4.0. Flandre : Digitaal Vlaanderen, licence de données ouvertes gratuite, source à citer. Photos non redistribuées ici.
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import io
import itertools
import json
import multiprocessing
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
FARMS, READINGS, NEAR, REPORT = (ROOT / "results" / f for f in ("annuel_parcs.csv", "annuel_lectures.csv", "annuel_voisines.csv", "annuel_bilan.json"))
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
        except OSError as e:
            if k == tries - 1:
                raise OSError(f"{layer} : {e}") from None  # l'erreur d'origine garde une connexion ouverte, et ne revient pas d'un autre processus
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
        failed = []
        for k, (q, f) in enumerate(later.items()):
            if f.exception():
                failed.append(q)
            else:
                out.append(pd.DataFrame(f.result()).assign(parc=q[0], source=q[1]))
            if k % 50 == 0:
                print(k, time.strftime("%H:%M:%S"), flush=True)
        for q in failed:  # panne du serveur : une seconde lecture, à la fin
            f = ex.submit(read, job(*q))
            if f.exception():
                print("série perdue :", q, f.exception(), flush=True)
            else:
                out.append(pd.DataFrame(f.result()).assign(parc=q[0], source=q[1]))
    write(kept, out, farms)


def write(kept, out, farms):
    d = pd.concat(out, ignore_index=True)
    at = pd.concat([g.reset_index(drop=True).rename_axis("m").reset_index().assign(parc=n) for n, g in farms.items()]).set_index(["parc", "m"])
    size = dict(lu=1, marge=1, presence=2, ecart_outil=1, accord=2, est=1, nord=1, penche_est=1, penche_nord=1)
    d = d.join(at[["id", "lon", "lat"]].round(6), on=["parc", "m"]).astype(dict.fromkeys(size, float) | dict(m=int)).round(size)  # une série vide change le type des colonnes, qui ne s'arrondissent plus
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


def regler():
    """Le test de changement, essayé sur les lectures CBERS des essais 6 et 7, réduites à 15 dates au plus."""
    w = sibling("65_without_operator")
    c = w.sibling("63_cbers")
    d = usable(w.whole_farms(c, pd.concat([pd.read_csv(c.READINGS), pd.read_csv(c.OTHERS)], ignore_index=True)))
    tables = [table(g) for _, g in d.groupby("parc")]
    return known(tables, Changes(tables), 15)


def twice(d):
    """Photos reprises telles quelles l'année suivante, à certains endroits : {(pays, case, série)}. La moitié des machines au moins, et trois au moins, y sont lues à moins de 1,5° et 1,5 m."""
    out, ok = set(), d[d.statut == "ok"]
    for (s, p), g in ok.groupby(["source", "parc"]):
        lu, est, nord = (g.pivot(index="m", columns="photo", values=c) for c in ("lu", "est", "nord"))
        for a, b in itertools.combinations(lu.columns, 2):
            k = lu[a].notna() & lu[b].notna()
            same = (np.abs(diff(lu[a][k].to_numpy(), lu[b][k].to_numpy())) < 1.5) & (np.hypot(est[a][k] - est[b][k], nord[a][k] - nord[b][k]) < 1.5)
            if k.sum() >= 3 and same.mean() >= 0.5:
                out.add((s, p, b))
    return out


def dated(d):
    """Lectures prêtes pour les calculs des essais CBERS : une clé de date par série, dans l'ordre des vols (aux Pays-Bas, la série à 8 cm est prise avant l'été), et la machine pour seule lecture.
    Une photo reprise l'année suivante ne compte qu'une fois."""
    again = twice(d)
    d = d[[q not in again for q in zip(d.source, d.parc, d.photo)]]
    year = np.where(d.source == "nl", d.photo.str[:4], "20" + d.photo.str[6:8])
    return d.assign(t=year + np.where(d.photo.str.endswith("HR"), "a", "b"), parc=d.parc + "_" + d.source, rotor=d.lu, ombre=d.lu, sol_visible=~d.raisons.fillna("").str.contains("sol invisible"))


def voisines(a):
    """Machines à moins de 1 500 m de chaque machine lue, dans la liste complète -> results/annuel_voisines.csv"""
    w, t, rows = sibling("65_without_operator"), pd.read_parquet(a.turbines), []
    for q in pd.read_csv(READINGS).drop_duplicates(["parc", "m"]).itertuples():
        x, y = (t.lon.to_numpy() - q.lon) * 111320 * np.cos(np.radians(q.lat)), (t.lat.to_numpy() - q.lat) * 110570
        far = np.hypot(x, y)
        rows += [dict(id=q.id, distance=round(far[k]), vers=round(float(np.degrees(np.arctan2(x[k], y[k])) % 360))) for k in np.flatnonzero((far > 60) & (far < w.WAKE_M))]
    pd.DataFrame(rows).to_csv(NEAR, index=False)


def middle(gaps, some):
    return dict(dates=int(some.sum()), ecart=round(float(np.median(gaps[some])), 1) if some.any() else None)


def look_closer(w, name, d, near, least=10, sides=3):
    """Chaque machine signalée par « eolien offsets », virage du vent retiré, à ``least`` dates ou plus et 10° ou plus : les conditions du critère 13, une par une, sauf celle de l'œil.
    ``sides`` : dates demandées par vent d'est, et par vent d'ouest."""
    ids, dates, gaps, _ = table(d)
    first = d.drop_duplicates("m").set_index("m").loc[ids]
    xy = np.c_[first.lon * np.cos(np.radians(first.lat.mean())), first.lat] * 111
    found, bend = w.verdicts(np.stack([gaps] * 3), xy, True, False)
    farm, out = d.groupby("t").farm.first().loc[dates].to_numpy(), []
    for i, r in found.items():
        if not (r["alerte"] and r["dates"] >= least and abs(r["offset_deg"]) >= 10):
            continue
        g, side = gaps[i] - bend[i], np.sign(r["offset_deg"])
        seen = np.isfinite(g)
        beside = [k for k in np.argsort(np.hypot(*(xy - xy[i]).T)) if k != i and k in found][:2]
        to = near[near.id == first.id.iloc[i]].vers.to_numpy()
        wake = (np.abs(diff(farm[:, None], to[None])) <= w.WAKE_DEG).any(1) if len(to) else np.zeros(len(farm), bool)
        free, east, west = (middle(g, seen & k) for k in (~wake, farm < 180, farm >= 180))
        alone = float(min(side * (r["offset_deg"] - found[k]["offset_deg"]) for k in beside))
        out.append(dict(parc=name, machine=int(first.numero.iloc[i]), case=first.case.iloc[i], id=str(first.id.iloc[i]), lon=float(first.lon.iloc[i]), lat=float(first.lat.iloc[i]), dates=r["dates"], ecart=round(r["offset_deg"], 1),
                        plus_que_ses_voisines=round(alone, 1), meme_cote=int((np.sign(g[seen]) == side).sum()), sans_sillage=free, vent_d_est=east, vent_d_ouest=west,
                        tenu=bool(alone >= 10 and (np.sign(g[seen]) == side).mean() >= 0.85 and free["dates"] >= 3 and side * free["ecart"] >= 10 and all(v["dates"] >= sides and side * v["ecart"] >= 7 for v in (east, west)))))
    return out


def changed(w, farms, near, test):
    """Critère 14 : machines dont l'écart change à une date. Seuil : 5 % de fausses découvertes parmi toutes les machines testées. La plus nette est toujours décrite."""
    tests = []
    for name, d in farms.items():
        ids, dates, gaps, spread = table(d)
        first = d.drop_duplicates("m").set_index("m").loc[ids]
        x, y, farm = first.lon * np.cos(np.radians(first.lat.mean())), first.lat, d.groupby("t").farm.first().loc[dates].to_numpy()
        for i in range(len(ids)):
            k = np.flatnonzero(np.isfinite(gaps[i]))
            if len(k) >= 10:
                at, jump, p = test(gaps[i, k], spread[k])
                tests.append(dict(p=p, jump=jump, day=k[at], i=i, k=k, name=name, first=first, dates=dates, gaps=gaps, farm=farm, order=np.argsort(np.hypot(x - x.iloc[i], y - y.iloc[i]).to_numpy())))

    def step(g, day, some=slice(None)):
        keep = np.zeros(len(g), bool)
        keep[some] = True
        a, b = (g[keep & np.isfinite(g) & q] for q in (np.arange(len(g)) < day, np.arange(len(g)) >= day))
        return round(float(np.median(b) - np.median(a)), 1) if min(len(a), len(b)) >= 3 else None
    tests.sort(key=lambda q: q["p"])
    good = [n for n, q in enumerate(tests, 1) if q["p"] <= 0.05 * n / len(tests)]
    out = []
    for n, q in enumerate(tests, 1):
        if n > max(good, default=1):
            break
        side, first = np.sign(q["jump"]), q["first"]
        to = near[near.id == first.id.iloc[q["i"]]].vers.to_numpy()
        wake = (np.abs(diff(q["farm"][:, None], to[None])) <= w.WAKE_DEG).any(1) if len(to) else np.zeros(len(q["farm"]), bool)
        beside = [v for v in (step(q["gaps"][k], q["day"]) for k in q["order"] if k != q["i"]) if v is not None][:2]
        free = step(q["gaps"][q["i"]], q["day"], ~wake)
        out.append(dict(parc=q["name"], machine=int(first.numero.iloc[q["i"]]), case=first.case.iloc[q["i"]], id=str(first.id.iloc[q["i"]]), lon=float(first.lon.iloc[q["i"]]), lat=float(first.lat.iloc[q["i"]]), dates=len(q["k"]), a_partir_de=str(q["dates"][q["day"]]),
                        saut=round(q["jump"], 1), hasard=float(f"{q['p']:.2g}"), voisines=beside, sans_sillage=free,
                        tenu=bool(n <= max(good, default=0) and abs(q["jump"]) >= 10 and len(beside) == 2 and max(map(abs, beside)) < 7 and free is not None and side * free >= 7)))
    return dict(machines_testees=len(tests), sous_le_seuil=max(good, default=0), changements=out)


def beside(xy, some, i):
    """La plus proche voisine de la machine ``i`` parmi ``some``, ou None."""
    return min((k for k in some if k != i), key=lambda k: np.hypot(*(xy[k] - xy[i])), default=None)


def shared(farms, draws=4000, seed=0):
    """L'écart durable est-il propre à la machine, ou commun avec sa plus proche voisine, comme le serait un vent local ? Les dates paires de l'une sont comparées aux dates impaires
    de l'autre : ce que deux voisines partagent un même jour ne compte pas."""
    own, near, far = [], [], []
    for g in farms.values():
        ids, _, gaps, _ = table(g)
        first = g.drop_duplicates("m").set_index("m").loc[ids]
        xy = np.c_[first.lon * np.cos(np.radians(first.lat.mean())), first.lat] * 111
        n = np.array([np.isfinite(gaps[:, k::2]).sum(1) for k in (0, 1)])
        some = np.flatnonzero((n.sum(0) >= 10) & (n.min(0) >= 3))
        if len(some) < 4:
            continue
        half = np.array([np.nanmean(gaps[some, k::2], 1) for k in (0, 1)]).T
        pairs = [beside(xy[some], range(len(some)), i) for i in range(len(some))]
        own.append(half)
        near.append(np.r_[np.c_[half[:, 0], half[pairs, 1]], np.c_[half[:, 1], half[pairs, 0]]])
        far += [float(np.hypot(*(xy[some][i] - xy[some][j]))) for i, j in enumerate(pairs)]

    def both(k):
        return [float(np.cov(np.concatenate([q[i] for i in k]).T)[0, 1]) for q in (own, near)]
    rng = np.random.default_rng(seed)
    (a, b), tries = both(range(len(own))), [both(rng.integers(len(own), size=len(own))) for _ in range(draws)]
    return dict(machines=len(far), cases=len(own), voisine_a_km=round(float(np.median(far)), 2), ecart_type_durable=round(float(np.sqrt(max(a, 0))), 1), part_commune_avec_la_voisine=round(b / a, 2),
                intervalle_95=[round(float(v), 2) for v in np.quantile([y / x for x, y in tries if x > 0], (0.025, 0.975))])


def bilan(added=True):
    """``added`` : avec les défauts et les sauts ajoutés, le plus long du calcul."""
    w = sibling("65_without_operator")
    c, near, d = w.sibling("63_cbers"), pd.read_csv(NEAR), dated(pd.read_csv(READINGS))
    parts = {k: c.farm_report(g)[0] for k, g in d.groupby("parc")}
    seen = {k: v for k, v in parts.items() if v["dates_lisibles"] >= 10}
    size, again = [int((c.readable(d[d.parc == k])).shape[0]) for k in seen], [v["repetition"] for v in seen.values() if "repetition" in v]
    out = dict(cases=len(parts), machines=len(d.drop_duplicates(["parc", "m"])), photos_reprises=len(twice(pd.read_csv(READINGS))), lectures=len(d), acceptees=int((d.statut == "ok").sum()), absentes=int((d.statut == "no_turbine").sum()))
    out["critere_11"] = dict(cases=len(seen), lectures=sum(size), a_moins_de_20=round(float(np.average([v["a_moins_de_20"] for v in seen.values()], weights=size)), 2), a_l_envers=round(float(np.average([v["a_l_envers"] for v in seen.values()], weights=size)), 3),
                             cases_pour_la_repetition=len(again), repetition_mediane=round(float(np.median(again)), 1), d_une_date_a_l_autre=round(float(np.median([v["d_une_date_a_l_autre"] for v in seen.values()])), 1))
    out["part_qui_se_repete"] = c.repeated([np.array([e["moitie"] for e in v["ecarts"].values()]).T for v in seen.values() if "ecarts" in v], np.random.default_rng(0))
    every = d.assign(case=d.parc, numero=d.m)  # une case = un parc : dans une mosaïque, deux cases voisines peuvent venir de deux vols
    out["critere_12"] = {name: w.command(every, turning, False, added) for name, turning in (("commande_livree", False), ("virage_retire", True))}
    ok = usable(every)
    ok = ok.assign(farm=((ok.lu - ok.ecart_outil) % 360).groupby([ok.parc, ok.t]).transform("median"))
    farms = {k: g for k, g in ok.groupby("parc") if g.m.nunique() >= 4}
    tables = [table(g) for g in farms.values()]
    test = Changes(tables)
    out["critere_13"] = sum((look_closer(w, k, g, near) for k, g in farms.items()), [])
    out["critere_14"] = changed(w, farms, near, test)
    out["propre_a_la_machine"] = shared(farms)
    if added:
        out["critere_14"]["sauts_ajoutes"] = known(tables, test)
        out["test_regle_sur_cbers"] = regler()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "voisines", "bilan"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--work", type=Path, default=Path("annuel"))
    ap.add_argument("--processus", type=int, default=8)
    A = ap.parse_args()
    if A.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(json.dumps(B, indent=1, ensure_ascii=False))
    else:
        dict(lire=lire, voisines=voisines)[A.etape](A)
