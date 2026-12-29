"""Trouver sur Sentinel-2 les mois où une éolienne n'a rien produit, face au registre danois (docs/protocole_solutions.md, essai 45)

    python scripts/120_sentinel_long_stops.py lire --lot reglage --data vinddata.xlsx --passe historique.xlsx --work T [--part 0/4]
    python scripts/120_sentinel_long_stops.py mesurer --lot reglage --data vinddata.xlsx --passe historique.xlsx --work T    # -> results/sentinel_mois_reglage.csv
    python scripts/120_sentinel_long_stops.py juger                                                                          # sans image -> results/sentinel_mois_bilan.json

Lots : « reglage », les 52 machines de l'essai 43 (rotor de 70 m ou plus) ; « jugement », des machines jamais regardées, de 50 à 70 m.
Les mesures et la note d'un passage sont celles de scripts/119_sentinel_spinning.py, réglées sur les capteurs de Penmanshiel.
"""
import argparse
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results" / "sentinel_mois_bilan.json"
NONE, USUAL, SUMMER = 0.02, (0.8, 1.25), range(4, 10)
AROUND, CLOUDS, PASSES, SEED = 8, 50, 3, 45  # mois de chaque côté ; nuages (%) ; vues nettes par mois ; tirage
LIMIT = None


def load(n):
    spec = importlib.util.spec_from_file_location(f"s{n[:3]}", ROOT / "scripts" / n)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def chosen(a):
    """Une machine, un mois sans production tiré au sort, entre avril et septembre, suivi d'une reprise : la machine est donc toujours debout."""
    from pyproj import Transformer
    s118 = load("118_sentinel_stopped.py")
    s118.ROTOR = 40  # voisines de comparaison comprises
    m, months, share = s118.sheet(a.data, a.passe)
    old = set(pd.read_csv(s118.READ, dtype={"paire": str}).paire)
    rng, out = np.random.default_rng(SEED), []
    go = Transformer.from_crs(25832, 4326, always_xy=True)
    for i in range(len(m)):
        if m.index[i] not in old if a.lot == "reglage" else m.index[i] in old or not 50 <= m.rotor.iloc[i] < 70:
            continue
        zero = [k for k, c in enumerate(months) if int(c[5:7]) in SUMMER and share[i, k] < NONE and (share[i, k + 1:] > 0.2).any()]
        if zero:
            lon, lat = go.transform(m.x.iloc[i], m.y.iloc[i])
            out.append(dict(gsrn=m.index[i], rotor=m.rotor.iloc[i], lon=lon, lat=lat, vise=months[int(rng.choice(zero))]))
    return pd.DataFrame(out), pd.DataFrame(share, m.index, months)


def lire(a):
    s119, (part, parts) = load("119_sentinel_spinning.py"), map(int, a.part.split("/"))
    m = chosen(a)[0]
    print(len(m), "machines")
    m = m.iloc[part::parts]

    def plan(r):
        mid = pd.Period(r.vise)
        cut = [(mid + k).start_time.strftime("%Y-%m-%d") for k in (-AROUND, 0)], [(mid + k).end_time.strftime("%Y-%m-%d") for k in (-1, AROUND)]
        return r, s119.search(r.lon, r.lat, list(zip(*cut)), CLOUDS)

    with ThreadPoolExecutor(4) as ex:
        jobs = [(r, q) for r, d in ex.map(plan, m.itertuples()) for q in d.itertuples()]
    with ThreadPoolExecutor(20) as ex:
        got = list(ex.map(lambda j: s119.chips(j[1], np.array([j[0].lon]), np.array([j[0].lat])), jobs))
    rows = [(r.gsrn, q.scene, q.heure, im) for (r, q), g in zip(jobs, got) if not isinstance(g, str) for _, im in g]
    np.savez_compressed(a.work / f"mois_{a.lot}_{part}.npz", id=[q[0] for q in rows], scene=[q[1] for q in rows], heure=np.array([q[2].to_datetime64() for q in rows]), im=[q[3] for q in rows])
    print(a.lot, a.part, len(jobs), "passages", len(rows), "vignettes", sum(isinstance(g, str) for g in got), "erreurs")


def mesurer(a):
    s119, (m, share) = load("119_sentinel_spinning.py"), chosen(a)
    parts = [np.load(f) for f in sorted(a.work.glob(f"mois_{a.lot}_*.npz"))]
    d = pd.DataFrame({c: np.concatenate([p[c] for p in parts]) for c in ("id", "scene", "heure")})
    x, d["fond"] = s119.residues(d, np.concatenate([p["im"] for p in parts]).astype("float32"))
    f = pd.DataFrame([s119.features(q) for q in x])
    d["note"] = s119.score(json.loads(s119.MODEL.read_text("utf-8")), s119.inputs(f)).round(3)
    d["pic8"] = f.pic8.round(1)
    d["mois"] = d.heure.dt.strftime("%Y-%m")
    d["production"] = [round(share.at[g, k], 3) if k in share.columns else np.nan for g, k in zip(d.id, d.mois)]
    d = d.merge(m[["gsrn", "rotor", "vise"]], left_on="id", right_on="gsrn").drop(columns="gsrn")
    d["fond"] = d.fond.round(3)
    d.sort_values(["id", "heure"]).to_csv(ROOT / "results" / f"sentinel_mois_{a.lot}.csv", index=False)
    print(a.lot, len(d), "vues")


def monthly(d, clear):
    """La note d'un mois : médiane de ses vues nettes, moins la médiane des autres mois de la même machine."""
    d, out = d[d.fond > clear], []
    for g, w in d.groupby("id"):
        for k, v in w.groupby("mois"):
            rest = w[w.mois != k]
            if len(v) >= PASSES and len(rest) >= 10:
                out.append(dict(id=g, mois=k, vues=len(v), production=v.production.iloc[0], note=v.note.median() - rest.note.median(), brute=v.note.median(), pic=v.pic8.median() / max(rest.pic8.median(), 50)))
    return pd.DataFrame(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "mesurer", "juger"])
    ap.add_argument("--lot", choices=["reglage", "jugement"])
    ap.add_argument("--data", type=Path)
    ap.add_argument("--passe", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--part", default="0/1")
    o = ap.parse_args()
    dict(lire=lire, mesurer=mesurer)[o.etape](o)
