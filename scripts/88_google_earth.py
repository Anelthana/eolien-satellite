"""Essais 16 et 18 : les machines suspectes de Wallonie et de l'Illinois, lues à l'aveugle sur les images datées de Google Earth (docs/protocole_solutions.md, critères 28 et 32).

    python scripts/88_google_earth.py    # sans image -> results/google_earth_bilan.json et google_earth_illinois_bilan.json

Lectures faites à l'écran par Claude dans Chrome, chez le responsable : results/google_earth_*lectures.csv. Aucune image n'est copiée.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
SUSPECT, OTHERS, FARM = 5, [3, 4, 6], "049_0027"
DATES, FOUND, REFUTED, SAME = 4, 7.0, 3.0, 0.8


def spread(v):
    """Plus grand écart entre deux directions."""
    return float(np.abs(diff(np.array(v)[:, None], np.array(v)[None])).max())


def middle(v):
    return (v[0] + float(np.median(diff(np.array(v), v[0])))) % 360


def bilan():
    d = pd.read_csv(ROOT / "results/google_earth_lectures.csv").merge(pd.read_csv(ROOT / "data/google_earth_cle.csv")[["lettre", "machine"]], on="lettre")
    ours = pd.read_csv(ROOT / "results/pays_lectures.csv.gz", low_memory=False)
    ours = ours[(ours.parc.astype(str) == FARM) & (ours.source == "wl")]
    ours = ours[ours.m.isin([3, 4, 5, 6, 7])]
    dates = []
    for day, g in d.groupby("date"):
        v = g.set_index("machine").direction
        why = None
        if np.isnan(v[SUSPECT]):
            why = "machine 5 non lue"
        elif v[OTHERS].isna().any():
            why = "une des machines 3, 4 et 6 non lue"
        elif spread(v[OTHERS]) > 30:
            why = "machines 3, 4 et 6 à plus de 30° les unes des autres"
        else:
            for t, q in ours[ours.photo.str[:4] == day[:4]].groupby("photo"):
                q = q.set_index("m").lu.reindex(v.index)
                if q.notna().all() and (np.abs(diff(q.to_numpy(), v.to_numpy())) <= 10).all():
                    why = f"même photo que la nôtre ({t})"
        dates.append(dict(date=day, ecart=None if why else round(float(diff(v[SUSPECT], middle(v[OTHERS].tolist()))), 1), ecartee=why))
    e = np.array([q["ecart"] for q in dates if q["ecart"] is not None])
    mean = round(float(e.mean()), 1) if len(e) else None
    enough = len(e) >= DATES
    return dict(dates=dates, dates_utiles=len(e), moyenne=mean,
                verdict="retrouvé" if enough and mean >= FOUND and (e > 0).mean() >= SAME else "démenti" if enough and mean <= REFUTED else "rien n'est tranché")


def illinois(suspect=3043402):
    """Critère 32 : cinq dates neuves, médiane à −8° ou plus loin de zéro, même côté sur 80 % ; démenti au-dessus de −3°."""
    d = pd.read_csv(ROOT / "results/google_earth_illinois_lectures.csv").merge(pd.read_csv(ROOT / "data/google_earth_cle_illinois.csv")[["lettre", "machine"]], on="lettre")
    ours = pd.read_csv(ROOT / "results/usa_lectures.csv.gz", usecols=["id", "jour"])
    ours, dates = pd.to_datetime(ours[ours.id == suspect].jour), []
    for day, g in d.groupby("date"):
        v = g[g.sur == "oui"].set_index("machine").direction.dropna()
        rest, why, gap = v.drop(suspect, errors="ignore").tolist(), None, None
        if g.source.str.contains("USDA|FSA", na=False).any() or ((ours - pd.Timestamp(day)).abs() <= pd.Timedelta(days=3)).any():
            why = "même photo que la nôtre"
        elif suspect not in v:
            why = "machine non lue"
        elif len(rest) < 3 or (np.abs(diff(np.array(rest), middle(rest))) <= 20).sum() < 3:
            why = "moins de trois voisines d'accord"
        else:
            gap = round(float(diff(v[suspect], middle(rest))), 1)
            if abs(gap) > 45:
                why, gap = "écart de plus de 45°", None
        dates.append(dict(date=day, ecart=gap, ecartee=why))
    e = np.array([q["ecart"] for q in dates if q["ecart"] is not None])
    mid = round(float(np.median(e)), 1) if len(e) else None
    found = len(e) >= 5 and mid <= -8 and (e < 0).mean() >= 0.8
    return dict(dates=dates, dates_utiles=len(e), mediane=mid, verdict="retrouvé" if found else "démenti" if len(e) >= 5 and mid > -3 else "rien n'est tranché")


if __name__ == "__main__":
    for name, B in (("google_earth_bilan.json", bilan()), ("google_earth_illinois_bilan.json", illinois())):
        (ROOT / "results" / name).write_text(json.dumps(B, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(name, json.dumps(B, ensure_ascii=False))
