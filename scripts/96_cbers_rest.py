"""Les parcs d'Amérique du Sud que CBERS-4A a vus de 14 à 19 jours, jamais lus : y a-t-il une autre machine mal tournée ? (docs/protocole_solutions.md, essai 25).

    python scripts/96_cbers_rest.py lire --turbines turbines.parquet --part 0 --parts 2 --processus 2   # une moitié des parcs -> WORK/reste_0.csv
    python scripts/96_cbers_rest.py reunir                                                               # les parts -> results/cbers_reste_lectures.csv
    python scripts/96_cbers_rest.py juger                                                                # sans image -> results/cbers_reste_bilan.json

WORK (« cbers » par défaut) : le dossier de scripts/63_cbers.py, avec sa liste de scènes archive.json.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT = ROOT / "results/cbers_reste_lectures.csv", ROOT / "results/cbers_reste_bilan.json"
DAYS, SIZE = 14, 8  # jours de prise et machines jamais lues, au moins


def sibling(name):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m  # les processus lancés à neuf le retrouvent par son nom
    spec.loader.exec_module(m)
    return m


def cells(c, A, t):
    """{nom : machines} des cases de 4 km, comme à l'essai 7, avec un seuil de jours plus bas."""
    read = set(pd.read_csv(c.READINGS).id) | set(pd.read_csv(c.OTHERS).id)
    t = t[(A.days(t.lon.to_numpy(), t.lat.to_numpy()) >= DAYS) & ~t.id.astype(str).isin(read)]
    groups = t.groupby([np.floor(t.lon * np.cos(np.radians(t.lat)) * 111.2 / 4), np.floor(t.lat * 111.2 / 4)])
    return {f"e{k:02d}": g for k, g in enumerate(g for _, g in groups if len(g) >= SIZE)}


def lire(a):
    c = sibling("63_cbers")
    A, out = c.Archive(a.work), a.work / f"reste_{a.part}.csv"
    farms = cells(c, A, pd.read_parquet(a.turbines))
    print(len(farms), "parcs,", sum(map(len, farms.values())), "machines", flush=True)
    done = set(pd.read_csv(out).parc) if out.exists() else set()
    for k, (name, g) in enumerate(farms.items()):
        if k % a.parts != a.part or name in done:
            continue
        try:
            c.write(c.read_farm(name, (g.lon.min() + g.lon.max()) / 2, (g.lat.min() + g.lat.max()) / 2, A, g, a), out)
        except Exception as e:  # un parc illisible n'arrête pas les autres ; il est annoncé
            print(name, len(g), "machines, échec :", type(e).__name__, str(e)[:200], flush=True)


def reunir(a):
    d = pd.concat([pd.read_csv(f) for f in sorted(a.work.glob("reste_*.csv"))])
    d.sort_values(["parc", "t", "m"]).to_csv(READINGS, index=False)
    print(d.parc.nunique(), "parcs,", d.id.nunique(), "machines")


def lasting(d, m):
    """Écart médian d'une machine dans la première et dans la seconde moitié de ses dates."""
    c = sibling("63_cbers")
    gap = c.persistent(d)[2][d.m == m]
    v = gap.loc[d.loc[gap.index].sort_values("t").index].to_numpy()
    return [round(float(np.median(q)), 1) for q in (v[:len(v) // 2], v[len(v) // 2:])]


def candidates(d):
    """Règle stricte de l'essai 3, plus la leçon du Brésil : 7° ou plus, du même côté, dans chaque moitié des dates."""
    out = []
    for q in sibling("63_cbers").suspects(d):
        q["moities"] = lasting(d, q["machine"])
        q["retenue"] = all(np.sign(q["ecart"]) * v >= 7 for v in q["moities"])
        out.append(q)
    return out


def juger(a=None):
    c = sibling("63_cbers")
    farms = {name: c.readable(d) for name, d in pd.read_csv(READINGS).groupby("parc")}
    enough = {name: d for name, d in farms.items() if d.t.nunique() >= 10}
    found = [dict(parc=name, **q) for name, d in enough.items() for q in candidates(d)]
    judged = {name: int((d.groupby("m").size() >= 10).sum()) for name, d in enough.items()}
    out = dict(parcs=len(farms), machines=int(pd.read_csv(READINGS).id.nunique()), parcs_a_10_dates=len(enough), machines_a_10_dates=sum(judged.values()),
               par_hasard=c.by_chance([d for name, d in enough.items() if judged[name]], np.random.default_rng(25)) if a else None, suspectes=found, critere_46=any(q["retenue"] for q in found))
    if a:
        REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "reunir", "juger"])
    ap.add_argument("--work", type=Path, default=Path("cbers"))
    ap.add_argument("--turbines", type=Path)
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--parts", type=int, default=1)
    ap.add_argument("--processus", type=int, default=4)
    A = ap.parse_args()
    dict(lire=lire, reunir=reunir, juger=juger)[A.etape](A)
