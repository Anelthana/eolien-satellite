"""Essai 52 : un parc français dont le défaut a été mesuré au laser puis corrigé, relu sur les images (docs/protocole_solutions.md, critères 120 à 122).

    python scripts/127_corrected_farm.py    # sans image, depuis results/france_lectures.csv.gz -> results/parc_corrige.csv et parc_corrige_bilan.json

Le défaut (-8,8° en moyenne sur quatre machines) est publié par Vaisala, sans nommer le parc :
https://www.vaisala.com/en/case/optimizing-wind-farm-performance-windcube-nacelle-mounted-lidar
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
FARM, MACHINES = "1163_1", [7, 10, 13, 14]  # Champs Perdus, Hangest-en-Santerre (Somme)
NEAR, NEIGHBOURS, LEAST = 10.0, 8, 3  # rayon (km), voisines et machines du groupe au moins, par date
BEFORE, AFTER = ("2015", "2016"), ("2020", "2021", "2022", "2023", "2024", "2025")

REPORT = ROOT / "results/parc_corrige_bilan.json"
READINGS = ROOT / "results/parc_corrige.csv"


def middle(v):
    """Direction médiane, autour de la moyenne vectorielle."""
    m = np.degrees(np.arctan2(np.sin(np.radians(v)).mean(), np.cos(np.radians(v)).mean()))
    return (m + float(np.median(diff(np.asarray(v), m)))) % 360


def gaps(d, group):
    """Écart d'un groupe à ses voisines, date par date : même prise pour le satellite, même série pour l'avion."""
    c = group[["x", "y"]].mean()
    near = d[np.hypot(d.x - c.x, d.y - c.y) <= NEAR]
    mine = near.id.isin(group.id)
    out = []
    for (photo, utc), g in near.assign(mine=mine).groupby(["photo", "utc"]):
        a, b = g[g.mine].lu.to_numpy(), g[~g.mine].lu.to_numpy()
        if len(a) >= LEAST and len(b) >= NEIGHBOURS:
            out.append(dict(photo=photo, utc=utc, machines=len(a), voisines=len(b), ecart=round(float(diff(middle(a), middle(b))), 1)))
    return pd.DataFrame(out, columns=["photo", "utc", "machines", "voisines", "ecart"])


def periods(e):
    """Écart moyen avant et après, satellite seul ; None s'il manque des dates."""
    e = e[e.photo.str.startswith("SPOT")]
    a, b = (e[e.photo.str[-4:].isin(p)].ecart for p in (BEFORE, AFTER))
    return (float(a.mean()), float(b.mean()), a.tolist()) if len(a) == len(BEFORE) and len(b) >= 3 else None


def groups(m):
    """Toutes les machines de France rangées par quatre voisines, sans partage."""
    for _, g in m.groupby("parc"):
        left = g.sort_values(["x", "y"])
        while len(left) >= 4:
            f = left.iloc[0]
            pick = left.loc[np.hypot(left.x - f.x, left.y - f.y).nsmallest(4).index]
            left = left.drop(pick.index)
            if np.hypot(pick.x - f.x, pick.y - f.y).max() <= 3:
                yield pick


def main():
    m = pd.read_csv(ROOT / "results/france_machines.csv")
    m["x"], m["y"] = m.lon * 111.32 * np.cos(np.radians(m.lat.mean())), m.lat * 111.2
    d = pd.read_csv(ROOT / "results/france_lectures.csv.gz", usecols=["parc", "photo", "utc", "m", "statut", "lu"])
    d = d[d.statut == "ok"].fillna({"utc": ""}).merge(m[["parc", "m", "id", "x", "y"]], on=["parc", "m"])
    farm = m[(m.parc == FARM) & m.m.isin(MACHINES)]
    e = gaps(d, farm)
    e.to_csv(READINGS, index=False)
    before, after, each = periods(e)
    others = []
    spot = d[d.photo.str.startswith("SPOT") & d.photo.str[-4:].isin(BEFORE + AFTER)]
    old = set(spot[spot.photo.str[-4:].isin(BEFORE)].id)
    for g in groups(m[m.id.isin(old) & ~m.id.isin(farm.id)]):
        p = periods(gaps(spot, g))
        if p:
            others.append(p[0] - p[1])
    others, change = np.array(others), before - after
    rare = float((np.abs(others) >= abs(change)).mean())
    out = dict(avant=round(before, 1), apres=round(after, 1), changement=round(change, 1), groupes=len(others), changement_ordinaire=round(float(np.std(others)), 1), part_aussi_grande=round(rare, 3),
               critere_120=bool(abs(before) >= 5 and len({np.sign(v) for v in each}) == 1), critere_121=bool(abs(after) <= 3), critere_122=bool(abs(change) >= 5 and rare <= 0.05 and len(others) >= 50))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print(e.to_string(index=False), out, sep="\n")


if __name__ == "__main__":
    main()
