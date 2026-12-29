"""Écarts persistants : une machine est-elle tournée autrement que son parc, date après date ?

Sur une seule image, une machine en marche s'écarte de ses voisines de 8 à 10° (rafales, sillages, temps de réaction de l'orientation).
Un défaut d'alignement ne se voit donc qu'en moyennant plusieurs dates. Entrée : les CSV de ``eolien run`` sur les mêmes positions. Plusieurs
images du même jour ne comptent que pour une date : même vent, mêmes rafales.

Dans un grand parc ou en terrain accidenté, le vent tourne parfois un peu d'un bout à l'autre : les machines du bord paraissent alors toutes
décalées, sans défaut. Ce virage régulier est retiré quand il est net (``wind_turn``).

Le sillage d'une voisine ou un obstacle ne gêne que par certains vents : un écart vu par un seul vent ne prouve rien. ``both_winds`` regarde s'il
tient quand le parc fait face à des vents opposés. Cela n'écarte pas une colline : un relief doux dévie deux vents opposés du même côté.
"""
from __future__ import annotations

import csv
import logging
import math
from collections import defaultdict
from collections.abc import Iterable
from statistics import NormalDist

import numpy as np

from .fusion import diff
from .sun import parse_time
from .tables import number, read_table

log = logging.getLogger(__name__)
MAX_DEVIATION = 45.0  # au-delà, la machine est arrêtée ou mal lue : cette date ne dit rien de son alignement
MIN_SUPPORT, MIN_WIND, FLOOR = 0.8, 4.0, 3.0  # parc unanime ; vent où les machines suivent (m/s) ; précision d'une lecture (°)
LEVEL, POWER = 0.05, 0.8  # part admise de fausses alertes parmi les alertes ; chance de voir un vrai défaut
MIN_DATES, MIN_OFFSET = 3, 3.0  # en dessous de 3° : relief et vent local suffisent à l'expliquer
SAME_M = 100.0  # deux positions plus éloignées ne sont pas la même machine
SAME_H = 12.0  # deux images plus proches dans le temps, en heures, sont du même jour
TURN_LEAST, TURN_GAIN, LEVER = 8, 0.2, 0.8  # virage du vent : machines qu'il faut pour le voir ; baisse d'erreur exigée ; poids d'une machine à l'écart
PER_WIND, APART, NEAR, HOLDS = 5, 90.0, 60.0, 0.5  # deux vents opposés : dates par chacun ; angle entre eux ; étendue de chacun ; part du plus grand écart que l'autre garde
NEEDED = ("id", "status", "deviation_deg", "site_support")
FIELDS = ["id", "scenes", "dates", "offset_deg", "half_width_95_deg", "p_value", "verdict", "wind_turn_deg", "winds", "offset_by_wind"]


def usable(r):
    """Écart au parc de cette lecture, ou None si elle ne renseigne pas sur l'alignement."""
    if r["status"] != "ok" or not r["deviation_deg"] or number(r["site_support"] or 0) < MIN_SUPPORT:
        return None
    if r.get("wind_speed_ms") and number(r["wind_speed_ms"]) < MIN_WIND:
        return None
    d = number(r["deviation_deg"])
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


def wind_turn(xy, gaps):
    """Part de l'écart de chaque machine qui vient d'un vent tournant régulièrement d'un bout à l'autre du parc. ``xy`` (n, 2) : positions, en
    kilomètres ; ``gaps`` (n,) : écart moyen de chaque machine, en degrés.

    C'est un plan. Il n'est retiré que s'il prédit chaque machine, sans l'avoir vue, nettement mieux que la moyenne des autres. L'ajustement
    est robuste : une machine défaillante ne tire pas le plan à elle, donc son défaut n'est pas effacé. Une machine si loin des autres qu'elle
    fixerait la pente presque seule (plus de ``LEVER``) n'y participe pas et garde tout son écart : défaut ou vent, rien ne le dit."""
    keep, bend = np.arange(len(gaps)), np.zeros(len(gaps))
    while len(keep) >= TURN_LEAST:
        A = np.c_[np.ones(len(keep)), xy[keep] - xy[keep].mean(0)]
        H = A @ np.linalg.pinv(A)
        if (weight := np.diag(H)).max() <= LEVER:
            bend[keep] = _plane(A, H, gaps[keep])
            break
        keep = np.delete(keep, weight.argmax())
    return bend


def _plane(A, H, gaps):
    n = len(gaps)
    flat, tilt = np.abs(gaps - gaps.mean()) / (1 - 1 / n), np.abs(gaps - H @ gaps) / np.maximum(1 - np.diag(H), 0.05)
    if tilt.mean() > (1 - TURN_GAIN) * flat.mean():
        return np.zeros(n)
    weight, plane = np.ones(n), gaps
    for _ in range(30):
        w = np.sqrt(weight)[:, None]
        plane = A @ np.linalg.lstsq(A * w, gaps * w[:, 0], rcond=None)[0]
        left = np.abs(gaps - plane)
        weight = np.minimum(1, 1.345 * max(1.4826 * float(np.median(left)), 1.0) / np.maximum(left, 1e-6))
    return plane - np.median(plane)


def turns(seen, at):
    """{machine: virage du vent en degrés}, parc par parc. ``at`` : {machine: (longitude, latitude)}."""
    from .pipeline import Settings, group_sites
    ids = [i for i, v in seen.items() if len(v) >= MIN_DATES and i in at]
    if len(ids) < TURN_LEAST:
        return {}
    lon, lat = np.array([at[i] for i in ids], float).T
    farm, out = group_sites(lon, lat, Settings.site_radius_km), {}
    for g in np.unique(farm):
        k = np.flatnonzero(farm == g)
        bend = wind_turn(np.c_[lon[k] * math.cos(math.radians(lat[k].mean())), lat[k]] * 111, np.array([np.mean(seen[ids[j]]) for j in k]))
        out |= {ids[j]: float(b) for j, b in zip(k, bend, strict=True)}
    return out


def middle(angles):
    """Direction moyenne, 0 à 360°."""
    return math.degrees(np.angle(np.exp(1j * np.radians(angles)).mean())) % 360


def by_day(readings):
    """[(écart, direction du parc)] d'une machine, un par jour. ``readings`` : (heure ou None, écart, direction). Sans heure, une image compte pour un jour."""
    days, start = [[(d, w)] for t, d, w in readings if t is None], None
    for t, d, w in sorted((q for q in readings if q[0] is not None), key=lambda q: q[0]):
        if start is None or (t - start).total_seconds() > SAME_H * 3600:
            start = t
            days.append([])
        days[-1].append((d, w))
    return [(float(np.mean([d for d, _ in v])), middle([w for _, w in v])) for v in days]


def opposed(faces):
    """Les dates de deux vents opposés, (n,) et (n,), d'après la seule direction du parc, jamais d'après l'écart. None s'il en manque d'un côté.

    Une date à plus de ``NEAR`` de la direction de son groupe n'est comptée nulle part : sinon des dates du vent dominant, mêlées à deux ou trois
    autres, passeraient pour un second vent."""
    faces, best = np.asarray(faces, float), None
    if not np.isfinite(faces).all():
        return None
    for axis in range(0, 180, 5):
        side = np.abs(diff(faces, axis)) < 90
        if min(side.sum(), (~side).sum()) < PER_WIND:
            continue
        one, two = (g & (np.abs(diff(faces, middle(faces[g]))) <= NEAR) for g in (side, ~side))
        least = int(min(one.sum(), two.sum()))
        if least >= PER_WIND and (apart := abs(float(diff(middle(faces[one]), middle(faces[two]))))) >= APART and (best is None or (least, apart) > best[:2]):
            best = least, apart, one, two
    return best and best[2:]


def both_winds(gaps, faces):
    """L'écart tient-il par des vents opposés ? ``gaps`` : écarts, un par date ; ``faces`` : direction du parc ce jour-là. Renvoie (réponse, détail).

    « tient par deux vents » n'est pas une preuve : c'est une raison de douter en moins."""
    if (groups := opposed(faces)) is None:
        return "un seul vent", ""
    gaps, faces = np.asarray(gaps, float), np.asarray(faces, float)
    parts = [(middle(faces[g]), float(np.median(gaps[g])), int(g.sum())) for g in groups]
    small, large = sorted((v for _, v, _ in parts), key=abs)
    return ("tient par deux vents" if small * large > 0 and abs(small) >= HOLDS * abs(large) else "change avec le vent",
            " ; ".join(f"{w:.0f} deg : {v:+.1f} ({n} dates)" for w, v, n in sorted(parts)))


def offsets(files):
    """Une ligne par machine, des écarts les plus sûrs aux moins sûrs, et la dispersion d'une date à l'autre."""
    seen, total, at, timeless = defaultdict(list), defaultdict(int), {}, []
    for f in files:
        names, rows = read_table(f)
        if lost := [k for k in NEEDED if k not in names]:
            raise ValueError(f"{f} : ce n'est pas un CSV écrit par « eolien run » (colonne absente : {', '.join(lost)})")
        for _, r in rows:
            total[r["id"]] += 1
            if (d := usable(r)) is not None:
                seen[r["id"]].append((when := parse_time(r["acquired"]) if r.get("acquired") else None, d, number(r["site_direction_deg"]) if r.get("site_direction_deg") else math.nan))
                if when is None and f not in timeless:
                    timeless.append(f)
            if r.get("lon") and r.get("lat"):
                x, y = number(r["lon"]), number(r["lat"])
                u, v = at.setdefault(r["id"], (x, y))
                if (far := math.hypot((x - u) * math.cos(math.radians(v)), y - v) * 111320) > SAME_M:
                    raise ValueError(f"{f} : « {r['id']} » est à {far:.0f} m de la machine de ce nom dans les autres fichiers. Lisez toutes les dates avec la même liste de positions")
    if timeless:
        log.warning("heure de prise absente de %d fichier%s : chacun compte pour une date. Vérifiez que ces images ne sont pas du même jour", len(timeless), "s" * (len(timeless) > 1))
    days = {i: by_day(v) for i, v in seen.items()}
    gaps = {i: [d for d, _ in v] for i, v in days.items()}
    return judge(gaps, total, turns(gaps, at), {i: [w for _, w in v] for i, v in days.items()})


def judge(seen, total, bend=None, faces=None):
    """Verdict de Benjamini-Hochberg : au plus 5 % de fausses alertes parmi les alertes. ``seen`` : {machine: écarts} ; ``bend`` : {machine:
    degrés à retrancher}, le virage du vent ; ``faces`` : {machine: direction du parc à chaque date}, pour dire si une alerte tient par des vents
    opposés. Cette réponse ne change jamais le verdict."""
    sigma, rows, bend, faces = scatter(seen.values()), [], bend or {}, faces or {}
    for i, n in total.items():
        v = [d - bend.get(i, 0.0) for d in seen.get(i, [])]
        se = sigma / math.sqrt(len(v)) if v else math.nan
        m = float(np.mean(v)) if v else math.nan
        p = 2 * (1 - NormalDist().cdf(abs(m) / se)) if len(v) >= MIN_DATES else 1.0
        rows.append(dict(id=i, scenes=n, dates=len(v), offset_deg=m, half_width_95_deg=1.96 * se, p_value=p, wind_turn_deg=bend.get(i, 0.0)))
    rows.sort(key=lambda r: r["p_value"])
    tested = sum(r["dates"] >= MIN_DATES for r in rows)
    last = max((k for k, r in enumerate(rows, 1) if r["dates"] >= MIN_DATES and r["p_value"] <= LEVEL * k / tested), default=0)
    for k, r in enumerate(rows, 1):
        r["verdict"] = "pas assez de dates" if r["dates"] < MIN_DATES else "écart persistant" if k <= last and abs(r["offset_deg"]) >= MIN_OFFSET else "rien de net"
        r["winds"], r["offset_by_wind"] = both_winds([d - bend.get(r["id"], 0.0) for d in seen[r["id"]]], faces.get(r["id"], [math.nan] * r["dates"])) if r["verdict"] == "écart persistant" else ("", "")
    return rows, sigma


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, FIELDS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: "" if isinstance(v, float) and math.isnan(v) else round(v, 5 if k == "p_value" else 1) if isinstance(v, float) else v for k, v in r.items()})
