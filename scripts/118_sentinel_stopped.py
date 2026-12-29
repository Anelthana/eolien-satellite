"""Une éolienne à l'arrêt se voit-elle sur Sentinel-2 (10 m, gratuit, tous les 2 à 5 jours) ? Face à la production mensuelle danoise (docs/protocole_solutions.md, essai 43)

    python scripts/118_sentinel_stopped.py lire --data vinddata.xlsx --passe historique.xlsx --part reglage     # 24 machines, regardées avant d'écrire la règle
    python scripts/118_sentinel_stopped.py lire --data vinddata.xlsx --passe historique.xlsx --part jugement    # les autres, et une voisine en marche pour chacune
    python scripts/118_sentinel_stopped.py juger                                                               # sans image -> results/sentinel_arret_bilan.json

Images : Sentinel-2 L2A, Copernicus, copie ouverte d'Amazon (sentinel-cogs), cherchées par Earth Search, sans compte. Seules des positions de machines publiques sont envoyées.
"""
import argparse
import importlib.util
import json
import os
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
READ, REPORT = ROOT / "results" / "sentinel_arret_lectures.csv", ROOT / "results" / "sentinel_arret_bilan.json"
STAC = "https://earth-search.aws.element84.com/v1/search"
ROTOR, SUMMER, NONE, USUAL = 70, range(4, 10), 0.02, (0.8, 1.25)  # rotor (m) ; mois au soleil haut ; production, rapportée à l'habitude : nulle, normale
SEED, TUNE, CLOUDS, HALF, DISK, RING = 43, 24, 60, 12, 4.5, (6, 11)  # tirage ; machines de réglage ; nuages (%) ; demi-côté, disque et couronne (pixels de 10 m)
BAD = (0, 1, 3, 8, 9, 10)  # classes de sol de Sentinel-2 : vide, défaut, ombre de nuage, nuages
NEAR = 30e3


def sheet(data, past):
    """Machines, mois, et production de chaque mois rapportée à celle des 12 plus proches voisines, puis à l'habitude de la machine."""
    from scipy.spatial import cKDTree
    spec = importlib.util.spec_from_file_location("danish110", ROOT / "scripts" / "110_danish_alerts.py")
    d110 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d110)
    m, p = d110.register(data, past)
    m, p = m.set_index("gsrn"), p[~p.index.duplicated()]
    ids = [g for g in p.index if g in m.index and m.rotor[g] >= ROTOR]
    m, p = m.loc[ids], p.loc[ids]
    v = p.to_numpy(float) / m.rotor.to_numpy()[:, None] ** 2
    near = cKDTree(m[["x", "y"]]).query(m[["x", "y"]], k=13)[1][:, 1:]
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        share = v / np.nanmedian(v[near], 1)
        share /= np.nanmedian(np.where(share > 0.05, share, np.nan), 1)[:, None]
    return m, list(p.columns), share


def pairs(m, months, share):
    """(machine, mois sans production, mois normal le plus proche dans l'année), dans un ordre tiré au sort."""
    warm = [k for k, c in enumerate(months) if int(c[5:7]) in SUMMER]
    zero = {}
    for i, k in ((i, k) for i in range(len(m)) for k in warm if share[i, k] < NONE):
        zero.setdefault(i, []).append(k)
    rng, out = np.random.default_rng(SEED), []
    for i in rng.permutation(sorted(zero)):
        fine = [k for k in warm if USUAL[0] < share[i, k] < USUAL[1]]
        if fine:
            k = int(rng.choice(zero[i]))
            out.append((int(i), k, min(fine, key=lambda q: (abs(q % 12 - k % 12), abs(q - k)))))
    return out


def running(i, a, b, m, share):
    """La plus proche machine en marche normale pendant les deux mois : mêmes dates, même soleil."""
    far = np.hypot(m.x - m.x.iloc[i], m.y - m.y.iloc[i]).to_numpy()
    ok = [j for j in np.argsort(far) if 300 < far[j] < NEAR and all(USUAL[0] < share[j, k] < USUAL[1] for k in (a, b))]
    return int(ok[0]) if ok else None


def brightness(im):
    """Éclat de la machine au-dessus du sol, présent dans les trois couleurs à la fois : moyenne des trois pixels les plus forts du minimum bleu-vert-rouge."""
    yy, xx = np.mgrid[-HALF:HALF + 1, -HALF:HALF + 1]
    r = np.hypot(xx, yy)
    over = im - np.array([np.median(c[(r > RING[0]) & (r <= RING[1])]) for c in im])[:, None, None]
    return float(np.sort(over[:, r <= DISK].min(0))[-3:].mean())


def views(lon, lat, month):
    import rasterio
    import requests
    from pyproj import Transformer
    from rasterio.windows import Window
    end = pd.Period(month).end_time.strftime("%Y-%m-%dT%H:%M:%SZ")
    ask = dict(collections=["sentinel-2-l2a"], intersects=dict(type="Point", coordinates=[lon, lat]), datetime=f"{month}-01T00:00:00Z/{end}", limit=60, query={"eo:cloud_cover": {"lt": CLOUDS}})
    for wait in (2, 10, 30, None):
        try:
            r = requests.post(STAC, json=ask, timeout=40, headers={"User-Agent": "eolien-research/1.0"})
            r.raise_for_status()
            break
        except requests.RequestException:
            if wait is None:
                raise
            time.sleep(wait)
    seen = set()
    for f in r.json()["features"]:
        day, bands = f["properties"]["datetime"][:10], []
        if day in seen:
            continue
        for b in ("scl", "blue", "green", "red"):
            with rasterio.open(f["assets"][b]["href"]) as d:
                x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(lon, lat)
                c, w = map(int, ~d.transform * (x, y))
                if b == "scl":
                    if int(d.read(1, window=Window(c, w, 1, 1))[0, 0]) in BAD:
                        break
                else:
                    bands.append(d.read(1, window=Window(c - HALF, w - HALF, 2 * HALF + 1, 2 * HALF + 1), boundless=True).astype(float))
        if len(bands) == 3 and min(b.min() for b in bands) > 0:
            seen.add(day)
            yield f["properties"]["datetime"], brightness(np.stack(bands))


def lire(a):
    from pyproj import Transformer
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1")
    m, months, share = sheet(a.data, a.passe)
    every = pairs(m, months, share)
    todo = []
    for i, k, n in every[:TUNE] if a.part == "reglage" else every[TUNE:]:
        j = running(i, k, n, m, share)
        todo += [(i, i, "machine", q, s) for q, s in ((k, "arret"), (n, "marche"))] + ([(i, j, "voisine", q, s) for q, s in ((k, "arret"), (n, "marche"))] if j is not None else [])
    go = Transformer.from_crs(25832, 4326, always_xy=True)

    def one(t):
        i, j, who, k, state = t
        lon, lat = go.transform(m.x.iloc[j], m.y.iloc[j])
        return [dict(part=a.part, paire=m.index[i], qui=who, gsrn=m.index[j], lon=round(lon, 5), lat=round(lat, 5), mois=months[k], etat=state, production=round(share[j, k], 3), heure=h, eclat=round(e, 1)) for h, e in views(lon, lat, months[k])]

    with ThreadPoolExecutor(24) as ex:
        new = pd.DataFrame([r for rows in ex.map(one, todo) for r in rows])
    old = pd.read_csv(READ, dtype={"paire": str, "gsrn": str}) if READ.exists() else new.iloc[:0]
    pd.concat([old[old.part != a.part], new]).sort_values(["part", "paire", "qui", "etat", "heure"]).to_csv(READ, index=False)
    print(len(every), "paires,", len(new), "vues")


def score(d):
    q = d.groupby(["paire", "etat"]).eclat.median().unstack().dropna()
    return q.arret, q.marche


def judge():
    from math import comb
    d, out = pd.read_csv(READ, dtype={"paire": str, "gsrn": str}), {}
    for part, p in d.groupby("part"):
        a, b = score(p[p.qui == "machine"])
        c, e = score(p[p.qui == "voisine"])
        both = a.index.intersection(c.index)
        gain = (a - b)[both] > (c - e)[both]
        n, k = len(a), int((a > b).sum())
        out[part] = dict(vues=len(p), machines=n, plus_brillantes_a_l_arret=k, hasard=round(sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n, 5), rapport_median=round(float((a / b)[b > 0].median()), 2),
                         voisines=len(c), voisines_plus_brillantes=int((c > e).sum()), comparees_a_leur_voisine=len(both), gagnent_plus_que_leur_voisine=int(gain.sum()))
    if "jugement" in out:
        q = out["jugement"]
        out["critere_94"] = bool(q["machines"] >= 20 and q["plus_brillantes_a_l_arret"] >= 0.8 * q["machines"])
        out["critere_95"] = bool(q["comparees_a_leur_voisine"] >= 15 and q["gagnent_plus_que_leur_voisine"] >= 0.75 * q["comparees_a_leur_voisine"])
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "juger"])
    ap.add_argument("--data", type=Path)
    ap.add_argument("--passe", type=Path)
    ap.add_argument("--part", choices=["reglage", "jugement"])
    o = ap.parse_args()
    lire(o) if o.etape == "lire" else judge()
