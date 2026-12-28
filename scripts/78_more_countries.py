"""Photos d'avion de Wallonie et du Mecklembourg-Poméranie : chercher des machines mal alignées, comme dans scripts/67_yearly_photos.py (docs/protocole_solutions.md, essai 14).

    python scripts/78_more_countries.py lire --turbines turbines.parquet       # télécharge et lit -> results/pays_parcs.csv et pays_lectures.csv.gz
    python scripts/78_more_countries.py voisines --turbines turbines.parquet   # machines à moins de 1 500 m -> results/pays_voisines.csv
    python scripts/78_more_countries.py relief                                 # relief autour de la machine retenue -> results/pays_relief.csv
    python scripts/78_more_countries.py bilan                                  # sans image -> results/pays_bilan.json
    python scripts/78_more_countries.py disparues                              # sans image -> results/pays_disparues.json

  Wallonie : Service public de Wallonie, CC BY 4.0. Mecklembourg-Poméranie : © GeoBasis-DE/M-V 2025. Photos non redistribuées ici.
  Relief : Copernicus DEM GLO-30, © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH 2014-2018, fourni par l'Union européenne et l'ESA.
  Une série d'un parc lue est gardée dans --work : un arrêt ne fait rien perdre, relancer la même commande suffit.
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

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
FARMS, READINGS, NEAR, REPORT = (ROOT / "results" / f for f in ("pays_parcs.csv", "pays_lectures.csv.gz", "pays_voisines.csv", "pays_bilan.json"))
SOURCES = {
    "wl": ("https://geoservices.wallonie.be/arcgis/rest/services/IMAGERIE/ORTHO_", 31370,
           ["2006_2007", "2009_2010", "2012_2013", *(str(y) for y in range(2015, 2022)), "2022_PRINTEMPS", "2022_ETE", "2023_ETE", "2024", "2025_PRINTEMPS", "2025_ETE", "2026_PRINTEMPS"]),
    "mv": ("https://www.geodaten-mv.de/dienste/doparchiv_wms", 25833, [f"rgb{y}" for y in range(2002, 2026)]),
}
BOX = dict(wl=(2.8, 6.45, 49.45, 50.85), mv=(10.55, 14.45, 53.05, 54.75))  # longitudes et latitudes ; hors du pays, la photo est vide
CELL, LEAST = 4000, 8  # côté d'une case (m) ; machines par parc
TRIAL = {("wl", "024_0035"), ("wl", "053_0035"), ("mv", "076_1494"), ("mv", "065_1494")}  # cases de mise au point, tirées au sort, hors jugement
KEPT, SLOPES = ("049_0027", 5), ROOT / "results" / "pays_relief.csv"  # la machine retenue par le critère 24, et le relief autour d'elle
ASKED = dict(wl=(10, 3), mv=(7, 2))  # dates utiles, et dates de chaque côté du vent, pour un défaut établi
Y = None


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def picture(url, layer, epsg, x0, y1, side, tries=5):
    """Comme dans 67, avec le serveur de Wallonie en plus, qui n'est pas un WMS."""
    if "wallonie" not in url:
        return Y.wms(url, layer, epsg, x0, y1, side, tries)
    from PIL import Image
    n = round(side / Y.GSD)
    q = dict(bbox=f"{x0},{y1 - side},{x0 + side},{y1}", bboxSR=epsg, imageSR=epsg, size=f"{n},{n}", format="jpg", f="image")
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}{layer}/MapServer/export?{urllib.parse.urlencode(q)}", headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
                if "image" not in r.headers.get("Content-Type", ""):
                    raise OSError(r.read(200))
                a = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"))
            return a if a.std() > 3 else None
        except OSError as e:
            if k == tries - 1:
                raise OSError(f"{layer} : {e}") from None
            time.sleep(2 + 3 * k)


def yearly():
    """scripts/67_yearly_photos.py, avec les sources d'ici."""
    global Y
    if Y is None:
        Y = sibling("67_yearly_photos")
        Y.wms, Y.picture, Y.SOURCES = Y.picture, picture, SOURCES
    return Y


def start():
    yearly().start()


def read(job):
    """Une série d'un parc, lue par l'outil livré, réglages d'origine ; rangée à côté."""
    kept = Path(job[0]).with_suffix(".json")
    if not kept.exists():
        text = json.dumps(yearly().read(job), default=float)
        kept.with_suffix(".tmp").write_text(text, encoding="utf-8")
        kept.with_suffix(".tmp").replace(kept)
    return json.loads(kept.read_text(encoding="utf-8"))


def cells(turbines):
    """Cases de 4 km avec au moins ``LEAST`` machines, jamais lues à l'essai 8 : {(pays, case): machines}."""
    from pyproj import Transformer
    t = pd.read_parquet(turbines)
    done = set(pd.read_csv(ROOT / "results/annuel_lectures.csv", usecols=["id"]).id.astype(str))
    t, out = t[~t.id.astype(str).isin(done)], {}
    for land, (a, b, c, d) in BOX.items():
        g = t[t.lon.between(a, b) & t.lat.between(c, d)]
        x, y = Transformer.from_crs(4326, SOURCES[land][1], always_xy=True).transform(g.lon.to_numpy(), g.lat.to_numpy())
        out |= {(land, f"{i:03d}_{j:04d}"): q.sort_values(["lon", "lat"]) for (i, j), q in g.groupby([(x // CELL).astype(int), (y // CELL).astype(int)]) if len(q) >= LEAST}
    return out


def lire(a):
    farms = {k: g for k, g in cells(a.turbines).items() if (k in TRIAL) == a.essai}
    a.work.mkdir(parents=True, exist_ok=True)
    jobs = {(land, n, s): (str(a.work / f"{land}_{n}_{s}.tif"), land, s, [dict(id=str(i), lon=q.lon, lat=q.lat) for i, q in enumerate(g.itertuples())]) for (land, n), g in farms.items() for s in SOURCES[land][2]}
    print(len(farms), "cases,", sum(map(len, farms.values())), "machines,", len(jobs), "séries", flush=True)
    out, begin = [], time.time()
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=start) as ex:
        todo = {ex.submit(read, j): k for k, j in jobs.items()}
        failed = []
        for n, f in enumerate(cf.as_completed(todo), 1):
            if f.exception():
                failed.append(todo[f])
            elif f.result():
                out.append(pd.DataFrame(f.result()).assign(source=todo[f][0], parc=todo[f][1]))
            if n % 100 == 0:
                print(n, "séries sur", len(jobs), round(time.time() - begin), "s", flush=True)
        for k in failed:  # panne du serveur : une seconde lecture, à la fin
            f = ex.submit(read, jobs[k])
            if f.exception():
                print("série perdue :", k, f.exception(), flush=True)
            elif f.result():
                out.append(pd.DataFrame(f.result()).assign(source=k[0], parc=k[1]))
    d = pd.concat(out, ignore_index=True)
    at = pd.concat([g.reset_index(drop=True).rename_axis("m").reset_index().assign(source=k[0], parc=k[1]) for k, g in farms.items()]).set_index(["source", "parc", "m"])
    size = dict(lu=1, marge=1, presence=2, ecart_outil=1, accord=2, est=1, nord=1, penche_est=1, penche_nord=1)
    d = d.join(at[["id", "lon", "lat"]].round(6), on=["source", "parc", "m"]).astype(dict.fromkeys(size, float) | dict(m=int)).round(size)
    seen = d[d.statut.isin(["ok", "review"])].groupby(["source", "parc", "photo"]).size().groupby(["source", "parc"]).max()
    parts = d.groupby(["source", "parc"]).agg(machines=("m", "nunique"), series=("photo", "nunique")).join(seen.rename("vues_au_mieux")).fillna(0).astype(int)
    parts["lu"] = parts.vues_au_mieux >= LEAST
    keep = d.set_index(["source", "parc"]).index.isin(parts.index[parts.lu])
    where = a.work if a.essai else ROOT / "results"
    parts.reset_index().to_csv(where / FARMS.name, index=False)
    d[keep][["parc", "source", "photo", "m", "id", "lon", "lat", "statut", "lu", "marge", "presence", "ecart_outil", "accord", "est", "nord", "penche_est", "penche_nord", "raisons"]].sort_values(["source", "parc", "photo", "m"]).to_csv(where / READINGS.name, index=False)
    print(len(d), "lectures,", int(parts.lu.sum()), "parcs gardés sur", len(parts))


def dated(d):
    """Une clé de date par série, dans l'ordre des vols. Une photo reprise l'année suivante ne compte qu'une fois."""
    again = yearly().twice(d)
    d = d[[q not in again for q in zip(d.source, d.parc, d.photo)]]
    t = np.where(d.source == "mv", d.photo.str[3:], d.photo.str[:4] + np.where(d.photo.str.endswith("ETE"), "b", "a"))
    return d.assign(t=t, parc=d.parc + "_" + d.source, rotor=d.lu, ombre=d.lu, sol_visible=~d.raisons.fillna("").str.contains("sol invisible"))


def voisines(a):
    yearly()
    Y.READINGS, Y.NEAR = READINGS, NEAR
    Y.voisines(a)


def lost(readings=READINGS):
    """Critère 26 : la règle des machines disparues de l'étude sur la France, telle quelle ; une série sans jour de vol est placée au 1er juillet, ou au 1er avril pour un printemps."""
    d = dated(pd.read_csv(readings, dtype=dict(photo=str)))
    year = np.where(d.source == "mv", d.photo.str[3:], d.photo.str[:4])
    d["t"] = [f"{y}-{'04' if q.endswith('PRINTEMPS') else '07'}-01 {q}" for y, q in zip(year, d.photo, strict=True)]
    at = d.drop_duplicates(["parc", "m"]).set_index(["parc", "m"])
    rows = [r | dict(id=str(at.id[(r["parc"], r["machine"])]), lon=round(float(at.lon[(r["parc"], r["machine"])]), 6), lat=round(float(at.lat[(r["parc"], r["machine"])]), 6))
            for parc, g in d.groupby("parc") for r in sibling("74_france").vanished(parc, g)]
    read = d[d.statut == "ok"].groupby(["parc", "m"]).size()
    return dict(machines_lues_3_fois=int((read >= 3).sum()), machines=len({(r["parc"], r["machine"]) for r in rows}), periodes=rows)


def disparues(a):
    out = lost()
    (ROOT / "results" / "pays_disparues.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: v for k, v in out.items() if k != "periodes"})


def bilan(readings=READINGS, near=NEAR, added=True):
    """Critères 23 à 25, avec les calculs de l'essai 8. ``added`` : avec les défauts ajoutés et la part du hasard, le plus long du calcul."""
    y, w = yearly(), sibling("65_without_operator")
    c, near, every = w.sibling("63_cbers"), pd.read_csv(near), pd.read_csv(readings, dtype=dict(photo=str))
    d = dated(every)
    parts = {k: c.farm_report(g, 6)[0] for k, g in d.groupby("parc")}
    seen = {k: v for k, v in parts.items() if v["dates_lisibles"] >= 6}
    size, again = [int(c.readable(d[d.parc == k]).shape[0]) for k in seen], [v["repetition"] for v in seen.values() if "repetition" in v]
    out = dict(parcs={s: int(g.parc.nunique()) for s, g in d.groupby("source")}, machines={s: len(g.drop_duplicates(["parc", "m"])) for s, g in d.groupby("source")}, photos_reprises=len(y.twice(every)), lectures=len(d),
               acceptees=int((d.statut == "ok").sum()), absentes=int((d.statut == "no_turbine").sum()))
    near_farm = round(float(np.average([v["a_moins_de_20"] for v in seen.values()], weights=size)), 2) if seen else None
    out["critere_23"] = dict(parcs=len(seen), lectures=sum(size), a_moins_de_20=near_farm, parcs_pour_la_repetition=len(again), repetition_mediane=round(float(np.median(again)), 1) if again else None,
                             tenu=bool(again and near_farm >= 0.8 and np.median(again) <= 3))
    d = d.assign(case=d.parc, numero=d.m)
    out["commande_livree"] = w.command(d, True, False, added)
    ok = y.usable(d)
    ok = ok.assign(farm=((ok.lu - ok.ecart_outil) % 360).groupby([ok.parc, ok.t]).transform("median"))
    farms = {k: g for k, g in ok.groupby("parc") if g.m.nunique() >= 4}
    tables = [y.table(g) for g in farms.values()]
    out["critere_24"] = dict(machines=sum((y.look_closer(w, k, g, near, *ASKED[k[-2:]]) for k, g in farms.items()), []), par_hasard=by_chance(w, y, farms, near) if added else None)
    out["critere_25"] = y.changed(w, farms, near, y.Changes(tables))
    out["ecarts_durables"] = lasting(w, farms, y)
    return out


def by_chance(w, y, farms, near, draws=100, seed=0):
    """Machines retenues par le critère 24 quand, à chaque date, les écarts sont redistribués entre les machines du parc : moyenne par tirage."""
    rng, kept = np.random.default_rng(seed), 0
    for _ in range(draws):
        for k, g in farms.items():
            mixed = g.assign(ecart_outil=g.groupby("t").ecart_outil.transform(lambda q: rng.permutation(q.to_numpy())))
            kept += sum(r["tenu"] for r in y.look_closer(w, k, mixed, near, *ASKED[k[-2:]]))
    return round(kept / draws, 2)


def relief(a):
    """Relief autour des cinq machines groupées du parc de la machine retenue (critère 24), avec le calcul de l'essai 6."""
    w, d = yearly().sibling("65_without_operator"), pd.read_csv(READINGS, dtype=dict(photo=str))
    g = d[(d.source == "wl") & (d.parc == KEPT[0]) & (d.m >= 3)].drop_duplicates("m").sort_values("m")
    lon, lat = g.lon.mean(), g.lat.mean()
    h = w.ground(lon, lat)
    fields = (h, np.hypot(*np.gradient(h, w.STEP)), *w.flow(h))
    j, i = (np.rint(q / w.STEP + w.SIDE / 2).astype(int) for q in ((g.lat - lat) * 110570, (g.lon - lon) * 111320 * np.cos(np.radians(lat))))
    v = [f[j, i] for f in fields]
    pd.DataFrame(dict(parc=KEPT[0], m=g.m, altitude=v[0].round(), pente=v[1].round(3), a=v[2].round(4), b=v[3].round(4), acceleration=v[4].round(3))).to_csv(SLOPES, index=False)


def on_slopes(who=None):
    """Pour chaque date : l'écart de la machine aux autres du groupe, tel que lu, et tel que le relief seul le donnerait."""
    who = KEPT[1] if who is None else who
    y, d, r = yearly(), pd.read_csv(READINGS, dtype=dict(photo=str)), pd.read_csv(SLOPES).set_index("m")
    w, rows = y.sibling("65_without_operator"), []
    for name, g in d[(d.source == "wl") & (d.parc == KEPT[0]) & (d.statut == "ok") & (d.m >= 3)].groupby("photo"):
        q = g.set_index("m")
        if who in q.index and len(q) >= 4:
            wind, rest = float((q.lu - q.ecart_outil).iloc[0]) % 360, q.index.drop(who)
            bent = {m: float(w.bend(r.loc[m], wind)) for m in q.index}
            rows.append(dict(photo=name, vent=round(wind), lu=round(float(np.median(diff(q.lu[who], q.lu[rest].to_numpy()))), 1), relief=round(bent[who] - float(np.median([bent[m] for m in rest])), 2)))
    return pd.DataFrame(rows)


def lasting(w, farms, y):
    """Combien de machines à 10 dates ou plus ont un écart durable d'au moins 5, 10 et 15°, virage du vent retiré."""
    size = []
    for d in farms.values():
        ids, _, gaps, _ = y.table(d)
        first = d.drop_duplicates("m").set_index("m").loc[ids]
        found, _ = w.verdicts(np.stack([gaps] * 3), np.c_[first.lon * np.cos(np.radians(first.lat.mean())), first.lat] * 111, True, False)
        size += [abs(r["offset_deg"]) for r in found.values() if r["dates"] >= 10]
    return dict(machines=len(size)) | {f"{k} deg ou plus": int(np.sum(np.array(size) >= k)) for k in (5, 10, 15)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "voisines", "relief", "bilan", "disparues"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--work", type=Path, default=Path("pays"))
    ap.add_argument("--processus", type=int, default=6)
    ap.add_argument("--essai", action="store_true", help="seulement les cases de mise au point, écrites dans --work")
    A = ap.parse_args()
    if A.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        print(json.dumps(B, indent=1, ensure_ascii=False))
    else:
        dict(lire=lire, voisines=voisines, relief=relief, disparues=disparues)[A.etape](A)
