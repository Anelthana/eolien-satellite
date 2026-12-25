"""Écarts persistants : une machine est-elle tournée autrement que son parc, date après date ?

Sur une seule image, une machine en marche s'écarte de ses voisines de 8 à 10° (rafales, sillages, temps de réaction de l'orientation).
Un défaut d'alignement ne se voit donc qu'en moyennant plusieurs dates. Entrée : les CSV de ``eolien run`` sur les mêmes positions.
"""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from collections.abc import Iterable
from statistics import NormalDist

import numpy as np

MAX_DEVIATION = 45.0  # au-delà, la machine est arrêtée ou mal lue : cette date ne dit rien de son alignement
MIN_SUPPORT, MIN_WIND, FLOOR = 0.8, 4.0, 3.0  # parc unanime ; vent où les machines suivent (m/s) ; précision d'une lecture (°)
LEVEL, POWER = 0.05, 0.8  # part admise de fausses alertes parmi les alertes ; chance de voir un vrai défaut
MIN_DATES, MIN_OFFSET = 3, 3.0  # en dessous de 3° : relief et vent local suffisent à l'expliquer


def usable(r):
    """Écart au parc de cette lecture, ou None si elle ne renseigne pas sur l'alignement."""
    if r["status"] != "ok" or not r["deviation_deg"] or float(r["site_support"] or 0) < MIN_SUPPORT:
        return None
    if r.get("wind_speed_ms") and float(r["wind_speed_ms"]) < MIN_WIND:
        return None
    d = float(r["deviation_deg"])
    return d if abs(d) <= MAX_DEVIATION else None


def scatter(groups: Iterable[list[float]]):
    """Dispersion d'une date à l'autre (écart-type, °), commune à toutes les machines vues au moins deux fois."""
    g = [np.asarray(v) for v in groups if len(v) > 1]
    n = sum(len(v) - 1 for v in g)
    return max(math.sqrt(sum(((v - v.mean()) ** 2).sum() for v in g) / n), FLOOR) if n >= 5 else 10.0  # trop peu de dates : valeur usuelle


def dates_needed(offset, sigma, machines=1):
    """Nombre de dates pour détecter ``offset`` degrés, parmi ``machines`` machines examinées ensemble."""
    z = NormalDist().inv_cdf(1 - LEVEL / 2 / max(machines, 1)) + NormalDist().inv_cdf(POWER)
    return math.ceil((z * sigma / offset) ** 2)


def offsets(files):
    """Une ligne par machine, des écarts les plus sûrs aux moins sûrs, et la dispersion d'une date à l'autre."""
    seen, total = defaultdict(list), defaultdict(int)
    for f in files:
        with open(f, newline="", encoding="utf-8") as h:
            for r in csv.DictReader(h):
                total[r["id"]] += 1
                if (d := usable(r)) is not None:
                    seen[r["id"]].append(d)
    return judge(seen, total)


def judge(seen, total):
    """Verdict de Benjamini-Hochberg : au plus 5 % de fausses alertes parmi les alertes. ``seen`` : {machine: écarts}."""
    sigma, rows = scatter(seen.values()), []
    for i, n in total.items():
        v = seen.get(i, [])
        se = sigma / math.sqrt(len(v)) if v else math.nan
        m = float(np.mean(v)) if v else math.nan
        p = 2 * (1 - NormalDist().cdf(abs(m) / se)) if len(v) >= MIN_DATES else 1.0
        rows.append(dict(id=i, scenes=n, dates=len(v), offset_deg=m, half_width_95_deg=1.96 * se, p_value=p))
    rows.sort(key=lambda r: r["p_value"])
    tested = sum(r["dates"] >= MIN_DATES for r in rows)
    last = max((k for k, r in enumerate(rows, 1) if r["dates"] >= MIN_DATES and r["p_value"] <= LEVEL * k / tested), default=0)
    for k, r in enumerate(rows, 1):
        r["verdict"] = "pas assez de dates" if r["dates"] < MIN_DATES else "écart persistant" if k <= last and abs(r["offset_deg"]) >= MIN_OFFSET else "rien de net"
    return rows, sigma


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, ["id", "scenes", "dates", "offset_deg", "half_width_95_deg", "p_value", "verdict"], lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if isinstance(v, float) and math.isnan(v) else round(v, 5 if k == "p_value" else 1) if isinstance(v, float) else v for k, v in r.items()})
