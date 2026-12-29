"""Quelles éoliennes sont de travers du vent, donc sans doute à l'arrêt ? Une image suffit.

Une machine en marche regarde le vent. Une machine arrêtée reste souvent bloquée dans une autre direction. Entrée : les CSV de ``eolien run``.
Ni la cause ni la durée de l'arrêt ne se lisent sur une image, et une machine en panne restée face au vent n'est pas vue. Avec trois dates ou plus,
une machine qui n'a pas bougé alors que le vent a tourné est dite bloquée entre la première et la dernière. Chaque lecture a sa
ligne en sortie : ce qui n'a pas pu être jugé est dit, avec la raison."""
from __future__ import annotations

import csv
import math

import numpy as np

from .fusion import diff
from .sun import parse_time
from .tables import number, read_table

CONF, WIND = 0.8, 5.0  # lecture nette ; en dessous de ce vent (m/s), une machine en marche peut regarder ailleurs
OFF, NEXT = 60.0, 45.0  # écart au vent, puis aux voisines, à partir duquel une machine est de travers (°)
FACING, SURE = 150.0, 0.9998  # si loin du vent ou des voisines, le plus fréquent est une machine en marche lue à l'envers : le sens doit être presque certain
OTHERS, NEAR, APART, TIME = 3, 20.0, 0.02, 3600.0  # voisines : nombre, distance (km), distance sous laquelle c'est la même machine, délai (s)
AGREE, SECOND = 30.0, 4.0  # machine sans assez de voisines : écart permis entre les deux météos (°), et vent de la seconde, prise plus bas (m/s)
STILL, DATES, TURNED, LIGHT = 20.0, 3, 60.0, 3.0  # bloquée : même position à (°), dates au moins, vent qui a tourné d'autant (°), vent à partir duquel il compte (m/s)
ALERT, CHECK, DOUBT, FINE, UNJUDGED = "de travers, sans doute à l'arrêt", "de travers, à vérifier", "vent douteux", "pas d'alerte", "non jugée"
NEEDED = ("id", "lon", "lat", "status", "yaw_deg", "confidence", "p_front", "sense_from_context", "acquired")
REFUSED = {"review": "lecture à vérifier", "no_turbine": "aucune éolienne vue"}
FIELDS = ["id", "acquired", "verdict", "reason", "lon", "lat", "yaw_deg", "p_front", "wind_from_deg", "wind_speed_ms", "wind_source", "off_wind_deg", "neighbours", "off_neighbours_deg", "second_wind_from_deg", "same_position_dates", "same_position_from", "same_position_to"]
ALONE, GROUP = "pas assez de voisines pour vérifier le vent", "tournée comme ses voisines : le vent est sans doute faux ici"


def load(files):
    """Une ligne par lecture, avec la raison de ne pas la juger s'il y en a déjà une."""
    out = []
    for f in files:
        names, rows = read_table(f)
        if lost := [k for k in NEEDED if k not in names]:
            raise ValueError(f"{f} : ce n'est pas un CSV écrit par « eolien run » (colonne absente : {', '.join(lost)})")
        for _, r in rows:
            ok = r["status"] == "ok"
            why = "" if ok else REFUSED.get(r["status"], "position hors de l'image ou inutilisable")
            if ok and r["sense_from_context"].lower() == "true":  # l'image n'a pas tranché : ne pas compter 180° d'écart à tort
                why = "avant et arrière départagés par le parc ou le vent, pas par l'image"
            elif ok and not r["acquired"]:
                why = "heure de prise absente : relancez « eolien run » avec --acquired"
            own = r.get("wind_from_deg") and r.get("wind_speed_ms")
            out.append(dict.fromkeys(FIELDS, "") | dict(
                id=r["id"], acquired=r["acquired"], reason=why, lon=number(r["lon"]) if r["lon"] else "", lat=number(r["lat"]) if r["lat"] else "",
                yaw_deg=number(r["yaw_deg"]) if ok else "", p_front=number(r["p_front"]) if ok else "", when=parse_time(r["acquired"]) if r["acquired"] else None, sharp=ok and number(r["confidence"]) >= CONF,
                wind=(number(r["wind_speed_ms"]), number(r["wind_from_deg"])) if own else None, wind_source="eolien run" if own else ""))
    return out


def set_wind(rows, given=None, ask=None):
    """Vent de chaque lecture : celui qu'on donne, sinon celui de « eolien run », sinon celui que rend ``ask([(lat, lon, heure)])``.

    Seules les lectures qui peuvent être jugées sont demandées. Renvoie leur nombre."""
    todo = [r for r in rows if not r["reason"]]
    if given:
        times = [r["when"].timestamp() for r in todo]
        if times and max(times) - min(times) > TIME:
            raise ValueError("un seul vent donné pour des images prises à plus d'une heure d'écart : lancez la commande une fois par date")
        for r in todo:
            r.update(wind=given, wind_source="donné")
        return 0
    todo = [r for r in todo if r["sharp"] and r["wind"] is None]
    if todo and ask:
        for r, w in zip(todo, ask([(r["lat"], r["lon"], r["when"]) for r in todo]), strict=True):
            r.update(wind=w, wind_source="ERA5" if w else "")
    return len(todo)


def _around(rows):
    """Pour chaque lecture utilisable : directions des autres machines lues dans l'heure à moins de ``NEAR`` km, une seule fois chacune."""
    good = sorted((r for r in rows if not r["reason"]), key=lambda r: r["when"])
    t = np.array([r["when"].timestamp() for r in good])
    yaw, lon, lat = (np.array([r[k] for r in good], float) for k in ("yaw_deg", "lon", "lat"))
    for i, r in enumerate(good):
        a, b = np.searchsorted(t, t[i] - TIME), np.searchsorted(t, t[i] + TIME, "right")
        x, y = diff(lon[a:b], lon[i]) * math.cos(math.radians(lat[i])) * 111.3, (lat[a:b] - lat[i]) * 111.3
        far = np.hypot(x, y)
        kept: list[int] = []
        for k in sorted(np.flatnonzero((far <= NEAR) & (far > APART)), key=lambda k: abs(t[a + k] - t[i])):
            if all(math.hypot(x[k] - x[j], y[k] - y[j]) > APART for j in kept):
                kept.append(int(k))
        yield r, yaw[a:b][kept]


def _second(rows, ask):
    """Sans voisines pour vérifier le vent, une autre météo le fait. ``ask`` : comme pour ``set_wind``."""
    todo = [r for r in rows if r["reason"] in (ALONE, GROUP)]
    for r, w in zip(todo, ask([(r["lat"], r["lon"], r["when"]) for r in todo]) if todo else [], strict=True):
        if not w:
            continue
        r["second_wind_from_deg"] = w[1]
        if w[0] < SECOND or abs(diff(w[1], r["wind"][1])) > AGREE or abs(diff(r["yaw_deg"], w[1])) < OFF:
            r["reason"] += " ; une seconde météo ne le confirme pas"
        elif r["verdict"] == DOUBT:
            r.update(verdict=CHECK, reason="ses voisines sont de travers aussi, et une seconde météo confirme le vent : arrêtées ensemble, ou modèle à rotor derrière le mât")
        elif not r["alone"]:
            r["reason"] = "une voisine est de travers aussi, et une seconde météo confirme le vent : arrêtées ensemble, ou modèle à rotor derrière le mât"
        elif abs(r["off_wind_deg"]) >= FACING:
            r["reason"] = "machine isolée, à l'opposé du vent, qu'une seconde météo confirme : à l'arrêt, ou modèle à rotor derrière le mât"
        else:
            r.update(verdict=ALERT, reason="machine isolée : le vent est confirmé par une seconde météo")


def _blocked(rows):
    """Machine de travers restée dans la même position à plusieurs dates pendant que le vent tournait : elle ne le suit plus."""
    by: dict[str, list] = {}
    for r in rows:
        if r["sharp"] and r["when"] and not r["reason"].startswith("avant et arrière"):
            by.setdefault(r["id"], []).append(r)
    for seen in by.values():
        seen.sort(key=lambda r: r["when"])
        for r in (r for r in seen if r["verdict"] in (ALERT, CHECK, DOUBT)):
            i = j = next(k for k, q in enumerate(seen) if q is r)
            like = [abs(diff(q["yaw_deg"], r["yaw_deg"])) <= STILL and math.hypot((q["lat"] - r["lat"]) * 111.3, float(diff(q["lon"], r["lon"])) * math.cos(math.radians(r["lat"])) * 111.3) < 0.05
                    for q in seen]
            while i and like[i - 1]:
                i -= 1
            while j + 1 < len(seen) and like[j + 1]:
                j += 1
            days = {f"{q['when']:%Y-%m-%d}": q for q in seen[i:j + 1]}
            blows = [q for q in days.values() if q["wind"] and q["wind"][0] >= LIGHT]
            away = sum(abs(diff(q["yaw_deg"], q["wind"][1])) >= OFF for q in blows)
            turned = max((abs(diff(a["wind"][1], b["wind"][1])) for a in blows for b in blows), default=0)
            if len(days) >= DATES and away >= 2 and turned >= TURNED:
                r.update(verdict=ALERT, reason="même position à plusieurs dates alors que le vent a tourné : sans doute bloquée", same_position_dates=len(days), same_position_from=min(days), same_position_to=max(days))


def judge(rows, second=None):
    """Remplit verdict et raison de chaque ligne. ``second`` : une autre météo, interrogée comme celle de ``set_wind``, pour les machines isolées."""
    for r, v in _around(rows):
        gap = float(diff(r["yaw_deg"], v[0] + np.median(diff(v, v[0])))) if len(v) >= OTHERS else None
        same = len(v) >= 2 and int((np.abs(diff(v, r["yaw_deg"])) < NEXT).sum()) > max(1, len(v) / 2)
        r.update(neighbours=len(v), off_neighbours_deg="" if gap is None else gap)
        if r["wind"]:
            r.update(wind_speed_ms=r["wind"][0], wind_from_deg=r["wind"][1], off_wind_deg=float(diff(r["yaw_deg"], r["wind"][1])))
        if not r["sharp"]:
            r["reason"] = "lecture pas assez nette"
        elif not r["wind"]:
            r["reason"] = "vent inconnu"
        elif r["wind"][0] < WIND:
            r["reason"] = f"vent sous {WIND:.0f} m/s"
        elif abs(r["off_wind_deg"]) < OFF:
            r["verdict"] = FINE
        elif same:
            r.update(verdict=DOUBT, reason=GROUP)
        elif max(abs(r["off_wind_deg"]), abs(gap or 0)) >= FACING and r["p_front"] < SURE:
            r.update(verdict=CHECK, reason="presque à l'opposé du vent : peut-être une machine en marche, lue à l'envers")
        elif gap is not None and abs(gap) >= NEXT:
            r["verdict"] = ALERT
        else:
            r.update(verdict=CHECK, reason="les voisines ne tranchent pas" if gap is not None else ALONE, alone=not (np.abs(diff(v, r["yaw_deg"])) < NEXT).any())
    if second:
        _second(rows, second)
    _blocked(rows)
    for r in rows:
        r["verdict"] = r["verdict"] or UNJUDGED
    order = [ALERT, CHECK, DOUBT, UNJUDGED, FINE]
    return sorted(rows, key=lambda r: order.index(r["verdict"]))


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, FIELDS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: round(v, 6 if k in ("lon", "lat", "p_front") else 1) if isinstance(v, float) else v for k, v in r.items()})
