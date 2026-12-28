"""Précision sur du vrai satellite, sans capteur ni laser (docs/solutions.md, point 2).

Deux satellites voient parfois la même éolienne à quelques secondes d'écart. Elle n'a presque pas bougé : la différence entre les deux lectures est l'erreur
de l'outil. Le rotor et l'ombre sont deux mesures séparées ; leur désaccord sur une même image borne ce que les deux images auraient de faux en commun.

    python scripts/62_same_moment.py satellogic --work moment --turbines turbines.parquet   # images à 1 m, CC BY 4.0
    python scripts/62_same_moment.py maxar                                                  # images à 0,3 m, CC BY-NC 4.0, lues à distance
    python scripts/62_same_moment.py bilan                                                  # sans image -> results/moment_bilan.json

  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
  « apprise » : l'image est dans une maille qui a servi à entraîner les réseaux de la 1.5.0 (54_free_data.py). Les autres mailles étaient réservées.
"""
import argparse
import collections
import concurrent.futures as cf
import importlib.util
import json
import multiprocessing
import os
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT = ROOT / "results/moment_lectures.csv", ROOT / "results/moment_bilan.json"
TRIPLE = ROOT / "results/triple_lectures.csv"  # photos du cinquième essai laser (59_laser_points.py), lectures acceptées, rotor et ombre séparés
EARTHVIEW, TILE, LONGEST = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/", 384, 65  # pixels d'un mètre ; minutes
BINS = [0, 1.5, 5, 15, 65]
KEEP = dict(yaw_deg="lu", half_width_90_deg="marge", machine_yaw_deg="rotor", shadow_yaw_deg="ombre")
ENGINE = None


def reserved(lon, lat):
    spec = importlib.util.spec_from_file_location("libre", ROOT / "scripts/54_free_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.exam(lon, lat)


def get(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60).read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):  # tuile qui n'existe pas
            return None
        raise


def start():
    global ENGINE
    from eolien.engine import Engine
    ENGINE = Engine()


def read(a):
    """Lit une image avec l'outil livré, sans rien changer."""
    from eolien.pipeline import Settings, process_scene
    path, spots, extra, settings = a
    rows = process_scene(path, [dict(id=i, lon=x, lat=y) for i, x, y in spots], ENGINE, Settings(**settings))[0]
    return [extra | dict(machine=r["id"], lon=r["lon"], lat=r["lat"], statut=r["status"]) | {new: r[old] for old, new in KEEP.items()} for r in rows]


def close_in_time(d, minutes):
    """Vues d'une machine revue par un autre passage à ``minutes`` au plus."""
    d = d.sort_values(["machine", "t"])
    gap = d.groupby("machine").t.diff().dt.total_seconds() / 60
    after = -d.groupby("machine").t.diff(-1).dt.total_seconds() / 60
    return d[(gap <= minutes) | (after <= minutes)]


def satellogic(a):
    """Tuiles autour de chaque vue, réunies par prise, puis lues avec toutes leurs machines : la chaîne se sert du parc."""
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import Affine
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    a.work.mkdir(parents=True, exist_ok=True)
    v = pd.read_csv(ROOT / "results/satellogic_vues.csv", dtype=dict(jour=str, heure=str, zone=str)).rename(columns=dict(id="machine"))
    v["heure"] = v.heure.str.zfill(6)
    v["t"] = pd.to_datetime(v.jour + v.heure, format="%Y%m%d%H%M%S")
    v = close_in_time(v.drop_duplicates(["machine", "t"]), LONGEST)
    want = {(r.jour, r.heure, r.satellite, r.zone, r.est + i, r.nord + j) for r in v.itertuples() for i in (-TILE, 0, TILE) for j in (-TILE, 0, TILE)}

    def fetch(q):
        day, hour, sat, zone, e, n = q
        name = f"{day}_{hour}_{sat}_{zone}_{e}_{n}"
        f, k = a.work / f"{name}.tif", f"zone={zone}/region={e}_{n}/date={day[:4]}-{day[4:6]}-{day[6:]}/{name}"
        if not f.exists() and (b := get(f"{EARTHVIEW}tif/{k}_VISUAL.tif")):
            f.with_suffix(".json").write_text(json.dumps(json.loads(get(f"{EARTHVIEW}json/{k}_metadata.json"))["properties"]))
            f.write_bytes(b)
        return (q, f) if f.exists() else None
    takes = collections.defaultdict(dict)
    with cf.ThreadPoolExecutor(48) as ex:
        for q, f in filter(None, ex.map(fetch, sorted(want))):
            takes[q[:4]][q[4:]] = f
    world, jobs = pd.read_parquet(a.turbines), []
    for (day, hour, sat, zone), tiles in takes.items():
        corner, number, north = np.array(list(tiles)), int(zone[:-1]), zone[-1] == "N"
        near = cKDTree(corner).query_pairs(TILE + 0.5, p=np.inf, output_type="ndarray")
        label = connected_components(coo_matrix((np.ones(len(near)), near.T), (len(corner), len(corner))), False)[1]
        epsg, t = (32600 if north else 32700) + number, world[(((world.lon - number * 6 + 363) % 360 - 180).abs() < 4) & ((world.lat > -1) if north else (world.lat < 1))]
        x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(t.lon.to_numpy(), t.lat.to_numpy())
        for k in range(label.max() + 1):
            c = corner[label == k]
            x0, y1 = c.min(0)[0], c.max(0)[1]
            w, h = np.ptp(c, 0) + TILE
            covered = cKDTree(c + [TILE / 2, -TILE / 2]).query(np.c_[x, y], p=np.inf)[0] < TILE / 2
            i = np.flatnonzero(covered & (x > x0 + 40) & (x < x0 + w - 40) & (y < y1 - 40) & (y > y1 - h + 40))
            if not len(i):
                continue
            image, meta = np.zeros((3, h, w), np.uint8), None
            for e, n in c:
                f = tiles[e, n]
                with rasterio.open(f) as s:
                    image[:, y1 - n:y1 - n + TILE, e - x0:e - x0 + TILE] = s.read((1, 2, 3))
                meta = meta or json.loads(f.with_suffix(".json").read_text())
            f = a.work / f"m_{day}_{hour}_{sat}_{zone}_{k}.tif"
            with rasterio.open(f, "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs=f"EPSG:{epsg}", transform=Affine(1, 0, x0, 0, -1, y1)) as s:
                s.write(image)
            settings = dict(acquired=meta["datetime"][:19] + "Z", off_nadir=meta["view:off_nadir"], view_azimuth=meta["view:azimuth"], use_metadata=False)
            jobs.append((str(f), list(zip(t.id.iloc[i].astype(str), t.lon.iloc[i], t.lat.iloc[i])), dict(source="Satellogic", finesse=1.0, passage=sat, t=meta["datetime"][:23] + "Z"), settings))
    return jobs


def maxar(a):
    """Vues datées de data/satellite_vues.csv, lues à distance dans l'archive publique."""
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3")
    v = pd.read_csv(ROOT / "data/satellite_vues.csv")
    v = v[v.heure.str.startswith("à la")].assign(t=lambda d: pd.to_datetime(d.date))
    v = close_in_time(v, LONGEST)
    return [("/vsicurl/" + image, list(zip(g.machine, g.lon, g.lat)), dict(source="Maxar", finesse=float(g.finesse.min()), passage=passage, t=date[:19] + "Z"), dict(acquired=date[:19] + "Z"))
            for (image, passage, date), g in v.groupby(["image", "passage", "date"])]


def pairs(d):
    """Toutes les paires d'une même machine, vue par deux passages différents à LONGEST minutes au plus."""
    d, out = d.assign(t=pd.to_datetime(d.t, format="ISO8601", utc=True)), []
    for _, g in d.sort_values("t").groupby(["source", "machine"]):
        r = g.to_dict("records")
        for i, p in enumerate(r):
            for q in r[i + 1:]:
                gap = (q["t"] - p["t"]).total_seconds() / 60
                if gap > LONGEST:
                    break
                if gap > 0.05 and p["passage"] != q["passage"]:
                    out.append({k: p[k] for k in ("source", "machine", "apprise")} | dict(
                        minutes=gap, acceptees=p["statut"] == q["statut"] == "ok", prise=f"{p['t']:%Y%m%d%H%M%S}{q['t']:%H%M%S}", lecture=diff(q["lu"], p["lu"]), rotor=diff(q["rotor"], p["rotor"]),
                        ombre=diff(q["ombre"], p["ombre"]), rotor_ombre=(diff(p["rotor"], p["ombre"]), diff(q["rotor"], q["ombre"]))))
    return pd.DataFrame(out)


def spread(x):
    """Écart-type robuste."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return 1.4826 * float(np.median(np.abs(x - np.median(x))))


def neighbours(d, reach=6.0, least=3):
    """Direction médiane des voisines photographiées au même moment, à 6 km au plus, la machine elle-même exclue."""
    lon, lat, lu, out, every = d.lon.to_numpy(), d.lat.to_numpy(), d.lu.to_numpy(), np.full(len(d), np.nan), np.arange(0, 360, 1.0)
    for g in d.groupby("vol").indices.values():
        x, y = lon[g] * np.cos(np.radians(lat[g].mean())) * 111.2, lat[g] * 111.2
        for i, j in enumerate(g):
            k = np.hypot(x - x[i], y - y[i]) < reach
            k[i] = False
            if k.sum() >= least:
                out[j] = every[np.abs(diff(lu[g[k]][:, None], every)).sum(0).argmin()]
    return out


def three_way(rotor, shadow, third):
    """Erreur du rotor et de l'ombre, déduites de trois mesures deux à deux, si leurs erreurs sont indépendantes (« triple comparaison »)."""
    x, y = diff(rotor, third), diff(shadow, third)
    k = (np.abs(x) < 45) & (np.abs(y) < 45)
    x, y = x[k] - np.median(x[k]), y[k] - np.median(y[k])
    return dict(machines=int(k.sum()), rotor=round(float(max(np.mean(x * (x - y)), 0) ** 0.5), 1), ombre=round(float(max(np.mean(y * (y - x)), 0) ** 0.5), 1))


def triple():
    """La méthode sans vérité donne-t-elle, à 1° près, ce que donne le laser ? Sinon elle ne prouve rien."""
    d = pd.read_csv(TRIPLE)
    d["voisines"] = neighbours(d)
    without, near = d.dropna(subset=["voisines"]), d[d.minutes <= 10]
    a, b = (three_way(q.rotor.to_numpy(), q.ombre.to_numpy(), q[c].to_numpy()) for q, c in ((without, "voisines"), (near, "laser")))
    return dict(sans_verite=a, avec_le_laser=b, a_un_degre_pres=all(abs(a[k] - b[k]) <= 1 for k in ("rotor", "ombre")))


def bilan(d=None, draws=2000):
    d = pd.read_csv(READINGS) if d is None else d
    p = pairs(d)
    out = dict(lectures=len(d), lectures_acceptees=int((d.statut == "ok").sum()), paires=len(p), paires_acceptees=int(p.acceptees.sum()), lignes=[])
    p, rng = p[p.acceptees], np.random.default_rng(0)
    for (source, seen), g in p.groupby(["source", "apprise"]):
        for k, q in g.groupby(pd.cut(g.minutes, BINS), observed=True):
            x, gap = q.lecture.to_numpy(), q.lecture.abs()
            sd = [spread(x[rng.integers(0, len(x), len(x))]) / 2 ** 0.5 for _ in range(draws)]
            out["lignes"].append(dict(source=source, apprise=bool(seen), minutes=[k.left, k.right], paires=len(q), machines=q.machine.nunique(), prises=q.prise.nunique(), ecart_median=round(float(gap.median()), 1),
                                      ecart_90=round(float(gap.quantile(0.9)), 1), plus_de_30=int((gap > 30).sum()), a_l_envers=int((gap > 90).sum()), une_lecture=round(spread(x) / 2 ** 0.5, 1),
                                      une_lecture_95=[round(float(np.percentile(sd, t)), 1) for t in (2.5, 97.5)], rotor_contre_ombre=round(spread(np.concatenate(q.rotor_ombre.to_list())), 1)))
    near = p[p.minutes <= 5]
    out["cinq_minutes"] = dict(paires=len(near), machines=int(near.groupby(["source", "machine"]).ngroups), a_l_envers=int((near.lecture.abs() > 90).sum()), plus_de_30=int((near.lecture.abs() > 30).sum()),
                               ecart_median=round(float(near.lecture.abs().median()), 1))
    away = near[~near.apprise.astype(bool)]  # images d'endroits où les réseaux n'ont rien appris
    out["cinq_minutes_hors_apprentissage"] = dict(paires=len(away), machines=int(away.groupby(["source", "machine"]).ngroups), ecart_median=round(float(away.lecture.abs().median()), 1))
    turn = near[(near.source == "Maxar") & (near.lecture.abs() > 5)]
    out["machines_en_train_de_tourner"] = [dict(secondes=round(r.minutes * 60), rotor=round(r.rotor, 1), ombre=round(r.ombre, 1)) for r in turn.itertuples()]
    out["triple_comparaison"] = triple()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["satellogic", "maxar", "bilan"])
    ap.add_argument("--work", type=Path, default=Path("moment"))
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--processus", type=int, default=2)
    a = ap.parse_args()
    if a.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(pd.DataFrame(B["lignes"]).to_string(), B["cinq_minutes"], *B["machines_en_train_de_tourner"], B["triple_comparaison"], sep="\n")
    else:
        jobs = dict(satellogic=satellogic, maxar=maxar)[a.etape](a)
        with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
            D = pd.DataFrame(sum(ex.map(read, jobs), []))
        D["apprise"] = [s == "Satellogic" and not reserved(x, y) for s, x, y in zip(D.source, D.lon, D.lat)]
        old = pd.read_csv(READINGS) if READINGS.exists() else D[:0]
        D = pd.concat([old[old.source != D.source[0]], D]).round(dict(lon=6, lat=6, lu=1, marge=1, rotor=1, ombre=1)).sort_values(["source", "machine", "t"])
        D.to_csv(READINGS, index=False)
        print(len(D), "lectures", D.groupby(["source", "statut"]).size().to_dict())
