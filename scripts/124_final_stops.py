"""Voir une éolienne qui vient de s'arrêter pour toujours, encore debout, sur Sentinel-2 (docs/protocole_solutions.md, essai 49).

    python scripts/124_final_stops.py choisir --registre goal100_mastr_wind_corrected_epsg_25832_2026_02_19.csv     # -> data/arrets_definitifs.csv
    python scripts/124_final_stops.py lire --work T --lot reglage --part 0/4 [--minutes 1.5]                        # reprend où il s'était arrêté
    python scripts/124_final_stops.py mesurer --work T --lot reglage                                                # -> results/arrets_definitifs_reglage.csv

Registre : Marktstammdatenregister, © Bundesnetzagentur, Datenlizenz Deutschland, Namensnennung 2.0, copie corrigée du 19 février 2026 (https://zenodo.org/records/18697247, CC BY 4.0).
Images : données Copernicus Sentinel modifiées, lues par morceaux dans l'archive publique d'AWS.
"""
import argparse
import importlib.util
import json
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STOPS, MODEL = ROOT / "data" / "arrets_definitifs.csv", ROOT / "results" / "sentinel_mois_modele.json"
FIRST, LAST = "2018-06-01", "2025-11-15"  # la copie du registre s'arrête le 19 février 2026 : trois mois de marge pour l'état des voisines
ROTOR, NEAR, SAME, PLACE, LEAST = 70, 4000, 2, 6000, 3  # rotor (m) ; voisines : distance (m), écart de rotor (m) ; un lieu (m) ; voisines au moins
TARGETS, OTHERS, SPREAD = 4, 8, 45  # par lieu : machines arrêtées, voisines, et jours entre les arrêts retenus
BEFORE, AFTER, CLOUDS, SEED, TUNE = 400, 180, 60, 49, 35  # jours regardés avant et après ; nuages de la scène (%) ; tirage ; lieux de réglage


def load(name):
    spec = importlib.util.spec_from_file_location("s" + name[:3], ROOT / "scripts" / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def choisir(a):
    d = pd.read_csv(a.registre, dtype=str, low_memory=False).rename(columns={"einheit_mastr_nummer": "id", "typenbezeichnung": "modele"})
    d = d.assign(rotor=pd.to_numeric(d.rotordurchmesser, errors="coerce"), lon=pd.to_numeric(d.lon_x, errors="coerce"), lat=pd.to_numeric(d.lat_y, errors="coerce"),
                 debut=pd.to_datetime(d.datum_inbetriebnahme, errors="coerce"), fin=pd.to_datetime(d.datum_endgueltige_stilllegung, errors="coerce"))
    d = d[d.lon.notna() & d.debut.notna()].reset_index(drop=True)
    # deux fiches au même endroit : la vieille machine et sa remplaçante
    far = lambda i, q: np.hypot((q.lon - d.lon[i]) * np.cos(np.radians(d.lat[i])), q.lat - d.lat[i]) * 111320  # noqa: E731
    day = pd.Timedelta(days=1)
    runs = lambda t: d[(d.debut < t - (BEFORE + 60) * day) & ~(d.fin < t + (AFTER + SPREAD) * day) & (d.einheit_betriebsstatus != "Vorübergehend stillgelegt")]  # noqa: E731
    pool = d[(d.rotor >= ROTOR) & d.fin.between(FIRST, LAST) & (d.debut < d.fin - (BEFORE + 60) * day)]
    left, rows, place = list(pool.sort_values(["fin", "id"]).index), [], 0
    while left:
        i = left[0]
        here = [j for j in left if far(i, d.loc[[j]]).iloc[0] < PLACE]
        left = [j for j in left if j not in here]
        # la période où le plus de machines du lieu s'arrêtent
        best = max(([j for j in here if 0 <= (d.fin[j] - d.fin[k]).days <= SPREAD] for k in here), key=len)[:TARGETS]
        n = runs(d.fin[best[0]])
        n = n.assign(far=np.min([far(j, n).to_numpy() for j in best], 0))[(n.rotor - d.rotor[best[0]]).abs() <= SAME]
        n = n[(n.far < NEAR) & (n.far > 100)].sort_values("far").head(OTHERS)
        if len(n) >= LEAST:
            rows += [dict(lieu=place, id=d.id[j], arretee=j in best, fin=f"{d.fin[j if j in best else best[0]]:%Y-%m-%d}", modele=d.modele[j], rotor=d.rotor[j], nabe=d.nabenhoehe[j], lon=round(d.lon[j], 6), lat=round(d.lat[j], 6)) for j in [*best, *n.index]]
            place += 1
    r = pd.DataFrame(rows)
    tune = np.random.default_rng(SEED).choice(place, TUNE, replace=False)
    r.insert(1, "lot", np.where(r.lieu.isin(tune), "reglage", "jugement"))
    r.to_csv(STOPS, index=False)
    print(r[r.arretee].groupby("lot").agg(lieux=("lieu", "nunique"), arretees=("id", "size")).to_string(), len(r) - r.arretee.sum(), "voisines")


def lire(a):
    s119, d, t0 = load("119_sentinel_spinning.py"), pd.read_csv(STOPS), time.time()
    part, parts = map(int, a.part.split("/"))
    for place in list(dict.fromkeys(d[d.lot == a.lot].lieu))[part::parts]:
        out = a.work / f"definitif_{place}.npz"
        if out.exists() or time.time() - t0 > a.minutes * 60:
            continue
        g = d[d.lieu == place].reset_index(drop=True)
        stop = pd.to_datetime(g[g.arretee].fin)
        cuts = pd.date_range(stop.min() - pd.Timedelta(days=BEFORE), stop.max() + pd.Timedelta(days=AFTER), periods=5)
        scenes = s119.search(g.lon[0], g.lat[0], [(f"{x:%Y-%m-%d}", f"{y - pd.Timedelta(days=1):%Y-%m-%d}") for x, y in zip(cuts, cuts[1:])], CLOUDS)
        with ThreadPoolExecutor(20) as ex:
            got = list(ex.map(lambda q, x, y: s119.chips(q, x, y), scenes.itertuples(), repeat(g.lon.to_numpy()), repeat(g.lat.to_numpy())))
        rows = [(place, g.id[j], q.scene, q.heure.to_datetime64(), im) for q, h in zip(scenes.itertuples(), got) if not isinstance(h, str) for j, im in h]
        np.savez_compressed(out, **{c: [q[k] for q in rows] for k, c in enumerate(("groupe", "id", "scene", "heure", "im"))})
        print(place, len(scenes), "passages", len(rows), "vignettes", sum(isinstance(h, str) for h in got), "erreurs", flush=True)


def measure(file):
    """Notes de l'essai 45 et mesures brutes. Le fond ne vient que d'avant l'arrêt, pour les machines arrêtées comme pour leurs voisines."""
    s119, p = load("119_sentinel_spinning.py"), np.load(file)
    d = pd.DataFrame({c: p[c] for c in ("groupe", "id", "scene", "heure")})
    q = pd.read_csv(STOPS)
    q = q[q.lieu == d.groupe[0]].set_index("id")
    d["jour"] = (d.heure - pd.to_datetime(d.id.map(q.fin))).dt.days
    x, fond = s119.residues(d, p["im"].astype("float32"), (d.jour >= 0).to_numpy())
    keep = np.flatnonzero(fond > 0.3)
    f = pd.DataFrame([s119.features(x[i]) for i in keep], index=keep)
    return pd.concat([d.iloc[keep].assign(arretee=d.id.map(q.arretee), rotor=d.id.map(q.rotor), fond=fond[keep].round(3), note=s119.score(json.loads(MODEL.read_text("utf-8")), s119.inputs(f)).round(3)), f.round(4)], axis=1)


def mesurer(a):
    q = pd.read_csv(STOPS)
    files = [f for f in (a.work / f"definitif_{k}.npz" for k in q[q.lot == a.lot].lieu.unique()) if f.exists()]
    with ProcessPoolExecutor(a.processus) as ex:
        d = pd.concat(ex.map(measure, files), ignore_index=True)
    d.to_parquet(a.work / f"mesures_{a.lot}.parquet")
    d[["groupe", "id", "scene", "heure", "jour", "arretee", "fond", "note"]].sort_values(["groupe", "id", "heure"]).to_csv(ROOT / "results" / f"arrets_definitifs_{a.lot}.csv", index=False)
    print(len(files), "lieux", len(d), "vues")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["choisir", "lire", "mesurer"])
    ap.add_argument("--registre", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--lot", choices=["reglage", "jugement"], default="reglage")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--minutes", type=float, default=1e9)
    ap.add_argument("--processus", type=int, default=4)
    o = ap.parse_args()
    dict(choisir=choisir, lire=lire, mesurer=mesurer)[o.etape](o)
