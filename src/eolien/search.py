"""Recherche des éoliennes d'une scène, sans liste de positions.

1. Deux balayages de toute l'image : l'un cherche des moyeux, l'autre des ombres de rotor, scène redressée comme vue du soleil.
2. Chaque candidat est relu, recentré, sur les huit symétries. Une ombre trouvée seule dit où regarder pour voir sa machine.
3. Moyeu et ombre doivent aller ensemble. Soleil et angle de visée imposent où l'ombre tombe pour une hauteur donnée : un pylône ou un
   carrefour n'en ont pas de semblable. La paire donne alors le pied du mât et sa hauteur ; une ombre ne sert qu'une machine.
"""
from __future__ import annotations

import csv
import io
import math
import time
from pathlib import Path

import cv2
import numpy as np

from . import shadow
from .data import center_crop
from .engine import Engine, peaks
from .pipeline import Settings, _replace, _Scene, complete, expected_shift, grid_to_true
from .sun import SunView, shadow_shift

STEP, BLOCK = 120, 8  # pas du balayage en pixels de 0,8 m (96 m, pour des vues de 128 m) ; vues lues d'un coup, par côté
COARSE, FINE, SURE = 0.3, 0.5, 0.8  # présence exigée au balayage, puis à la relecture, et de l'ombre qui confirme
APART = 40.0  # deux éoliennes ne sont jamais plus proches, en mètres
TALL = 20, 200  # hauteurs de moyeu possibles ; en dessous, le « moyeu » est en fait posé sur l'ombre
SLACK = {True: (30.0, 15.0), False: (50.0, 40.0)}  # angle de visée connu ou non : écart admis entre moyeu et ombre, et écart courant
CLEAR, FAINT = 0.6, 0.25  # solidité d'une paire moyeu-ombre : elle se suffit, ou bien elle doit s'accorder avec les autres machines de la scène
ASKEW = 8.0  # écart courant entre moyeux et ombres (m) : au-delà, l'image est prise de biais ; vue d'aplomb ou visée connue, il vaut 1 à 2
FIELDS = ["id", "lon", "lat", "hub_height", "confirmed", "presence", "shadow_presence", "misfit_m"]


def scan(engine, im, void, kind=""):
    """Lit un bloc (n * STEP + 40 pixels de 0,8 m) par vues qui se recouvrent. Renvoie [(x, y, vraisemblance)] en pixels du bloc."""
    wide, n = engine.WIDE, (len(im) - engine.WIDE) // STEP + 1
    at = [(i * STEP, j * STEP) for i in range(n) for j in range(n) if void[j * STEP:j * STEP + wide, i * STEP:i * STEP + wide].mean() < 0.5]
    if not at:
        return []
    H, presence = engine.heat(np.stack([im[j:j + wide, i:i + wide] for i, j in at]), kind, (0,))
    xy, w = peaks(H)
    return [(i + x, j + y, float(k)) for (i, j), q, v, p in zip(at, xy, w, presence, strict=True) for (x, y), k in zip(q, v, strict=True) if p >= COARSE and k >= COARSE / 2]


def sweep(sc, engine):
    """Balaye la scène à la recherche de moyeux. Renvoie leurs positions (n, 2) sur la grille UTM, et leurs vraisemblances."""
    gsd, px, out = engine.WIDE_GSD, (BLOCK - 1) * STEP + engine.WIDE, []
    span, hop = px * gsd / sc.g, BLOCK * STEP * gsd / sc.g  # côté d'un bloc et pas d'un bloc au suivant, en pixels de la scène
    n = [max(1, math.ceil(k / hop)) for k in (sc.v.width, sc.v.height)]
    for a in range(n[0]):
        for b in range(n[1]):
            col, row, side = round(a * hop - (span - hop) / 2), round(b * hop - (span - hop) / 2), math.ceil(span)
            raw = sc.window(col, row, side)
            void = (raw.max(0) == 0).astype(np.float32)
            if void.mean() > 0.98:
                continue
            for x, y, k in scan(engine, center_crop(sc.render(raw), sc.g, gsd, px), cv2.resize(void, (px, px), interpolation=cv2.INTER_AREA)):
                c, r = (x + 0.5 - px / 2) * gsd / sc.g + side / 2 + col, (y + 0.5 - px / 2) * gsd / sc.g + side / 2 + row
                out.append((sc.v.transform.c + c * sc.g, sc.v.transform.f - r * sc.g, k))
    q = np.array(out).reshape(-1, 3)
    return q[:, :2], q[:, 2]


def sweep_shadows(sc, engine, az, el):
    """Balaye la scène redressée à la recherche d'ombres de rotor. Renvoie leurs positions au sol (n, 2), et leurs vraisemblances."""
    gsd, cot, t = engine.WIDE_GSD, 1 / math.tan(math.radians(el)), math.radians(az)
    right, up = np.array([-math.cos(t), math.sin(t)]), -cot * np.array([math.sin(t), math.cos(t)])  # est et nord, par mètre de la vue
    m = max(1, min(BLOCK, int(BLOCK / max(cot, 1))))  # soleil bas : ombres longues, blocs plus petits
    px, hop, out = (m - 1) * STEP + engine.WIDE, m * STEP * gsd, []
    size = np.array([sc.v.width, sc.v.height]) * sc.g
    mid, half = np.array([sc.v.transform.c, sc.v.transform.f]) + size / 2 * [1, -1], size / 2
    reach = [math.ceil(half @ np.abs(k) / (k @ k) / hop + 0.5) for k in (right, up)]
    corner = px * gsd / 2 * (np.abs(right) + np.abs(up))  # demi-étendue au sol d'un bloc
    for a in range(-reach[0], reach[0] + 1):
        for b in range(-reach[1], reach[1] + 1):
            p = mid + a * hop * right + b * hop * up
            if np.any(np.abs(p - mid) > half + corner):
                continue
            k = math.ceil(corner.max() / sc.g) + 3
            (c, r), side = sc.pixel(*p), 2 * k
            raw = sc.window(round(c) - k, round(r) - k, side)
            void = (raw.max(0) == 0).astype(np.uint8)
            if void.mean() > 0.98:
                continue
            v = SunView(sc.g, (c - round(c) + k - 0.5, r - round(r) + k - 0.5), az, el, 0.0, px, gsd)
            for x, y, w in scan(engine, v.warp(sc.render(raw)), v.warp(void * 255) / 255, "shadow_"):
                across, high = v.metres((x, y))
                out.append((*(p + across * right + high * up), w))
    q = np.array(out).reshape(-1, 3)
    return q[:, :2], q[:, 2]


def covered(sc, p, half=12.0):
    """Le point (est, nord) est-il dans l'image ? Une ombre noire vaut zéro, comme l'absence d'image : on juge sur ses environs."""
    (c, r), k = sc.pixel(*p), max(1, round(half / sc.g))
    return bool((sc.window(round(c) - k, round(r) - k, 2 * k).max(0) > 0).mean() > 0.6)


def spread(xy, w, gap=APART):
    """Indices des candidats retenus : le plus vraisemblable d'abord, rien d'autre à moins de ``gap`` mètres."""
    keep: list[int] = []
    for i in np.argsort(-np.asarray(w), kind="stable"):
        if all(math.hypot(*(xy[i] - xy[k])) >= gap for k in keep):
            keep.append(int(i))
    return keep


def refine(sc, engine, xy, chunk=64):
    """Relit chaque candidat au centre d'une vue, sur toutes les symétries. Renvoie (positions, présences, vraisemblances) : une vue
    peut proposer plusieurs moyeux, que leur ombre départagera."""
    pos, pres, like = [], [], []
    for a in range(0, len(xy), chunk):
        got = [(p, im) for p in xy[a:a + chunk] if (im := sc.chip(*p, 70)) is not None]
        if not got:
            continue
        hub, w, seen = engine.locate([im for _, im in got], sc.g)
        for (p, im), h, k, s in zip(got, hub, w, seen, strict=True):
            for q, v in zip(h, k, strict=True):
                if s >= FINE and v >= 0.1:
                    at = p + np.array(sc.metres(q, im.shape[0]))
                    if covered(sc, at):
                        pos.append(at)
                        pres.append(float(s))
                        like.append(float(v))
    pos, pres, like = np.array(pos).reshape(-1, 2), np.array(pres), np.array(like)
    keep = spread(pos, like, 5.0)
    return pos[keep], pres[keep], like[keep]


def solve(hub, shade, lean, cot, az):
    """Pied et hauteur du mât qui expliquent à la fois le moyeu vu dans l'image et son ombre au sol. Renvoie (pied, hauteur, écart en mètres).

    ``lean`` : décalage du moyeu, et ``cot`` celui de son ombre, par mètre de hauteur."""
    away = np.array([math.sin(math.radians(az + 180)), math.cos(math.radians(az + 180))])
    v = cot * away - lean
    gap = np.asarray(shade) - hub
    h = float(gap @ v / max(v @ v, 1e-6))
    return hub - h * np.asarray(lean), h, float(np.hypot(*(gap - h * v)))


def credible(h, gap, usual):
    """Vraisemblance d'une paire moyeu-ombre, pour choisir entre plusieurs : elles s'alignent ; la hauteur ne fait que départager."""
    return math.exp(-((1.5 * gap / usual) ** 2) - 0.5 * math.log(h / 85) ** 2)


def agree(options, hubs):
    """Une paire par moyeu, parmi {indice: [(vraisemblance, paire), ...]} : à vraisemblance proche, celle dont la hauteur revient chez d'autres
    machines de la scène (autre moyeu, autre ombre)."""
    def echo(i, q):
        return sum(max((v * math.exp(-((math.log(q[1] / p[1]) / 0.2) ** 2)) for v, p in o if math.hypot(*(p[4] - q[4])) > APART), default=0.0)
                   for j, o in options.items() if math.hypot(*(hubs[i] - hubs[j])) > APART)
    return {i: max(o, key=lambda c: c[0] * (0.3 + echo(i, c[1])))[1] for i, o in options.items() if o}


def vouched(pairs):
    """Paires à croire parmi {indice: (solidité, hauteur)}. Une paire faible réunit parfois une machine et l'ombre d'une autre : sa hauteur
    de moyeu doit alors être, à un quart près, celle des paires nettes de la scène, s'il y en a."""
    clear = [h for v, h in pairs.values() if v >= CLEAR]
    alike = (lambda h: abs(math.log(h / np.median(clear))) < 0.22) if clear else (lambda h: True)
    return {i for i, (v, h) in pairs.items() if v >= CLEAR or v >= FAINT and alike(h)}


def settle(hubs, presence, like, shade, usual):
    """Choisit entre les candidats. Renvoie (indices retenus, indices confirmés par leur ombre)."""
    proof = {i: float(presence[i]) * seen * math.exp(-((gap / usual) ** 2)) for i, (_, _, gap, seen, _) in shade.items()}
    score = np.array([v * (1 + 9 * proof[i] * credible(shade[i][1], 0, usual) if i in shade else 1) for i, v in enumerate(like)])
    keep = spread(hubs, score)
    paired = [i for i in keep if i in shade]  # une ombre ne sert qu'une machine, celle qui lui convient le mieux
    paired = [paired[j] for j in spread([shade[i][4] for i in paired], score[paired])]
    sure = vouched({i: (proof[i], shade[i][1]) for i in paired})

    def cast(i):
        """Est-ce l'ombre d'une autre machine, bien plus nette, qui passe pour une machine ?"""
        return any(math.hypot(*(hubs[i] - shade[j][4])) < (25 if i in sure else 0.6 * shade[j][1]) for j in sure if j != i and score[j] > 2 * score[i])
    keep = [i for i in keep if not cast(i)]
    return keep, sure & set(keep)


def shadows(sc, engine, s, hubs):
    """Cherche l'ombre de chaque moyeu, à plusieurs hauteurs tant qu'aucune ne s'aligne bien. Renvoie {indice: (pied, hauteur, écart,
    présence, ombre au sol)}."""
    known = s.off_nadir is not None and s.view_azimuth is not None
    lean, sky = np.array(expected_shift(s)) / s.hub_height, {i: q for i, p in enumerate(hubs) if (q := sun_over(sc, s, *p))}
    (limit, usual), options = SLACK[known], {i: [] for i in sky}
    for high in (shadow.HEIGHT * k for k in shadow.LOOKS):
        views = []
        for i, (az, el) in sky.items():
            if any(q[2] < usual / 3 for _, q in options[i]):
                continue
            foot, half = hubs[i] - lean * high, shadow.reach(el, high)
            e, n = shadow_shift(az, el, high)
            im = sc.chip(foot[0] + e, foot[1] + n, half)
            if im is not None:
                v = shadow.view(sc.g, sc.within(*foot, (foot[0] + e, foot[1] + n), half), az, el, high)
                views.append((i, foot, v, v.warp(im)))
        if not views:
            continue
        spots, weights, seen = engine.locate([im for *_, im in views], shadow.GSD, kind="shadow_")
        for (i, foot, v, _), xy, w, p in zip(views, spots, weights, seen, strict=True):
            az, el = sky[i]
            cot, t = 1 / math.tan(math.radians(el)), math.radians(az)
            for q, k in zip(xy, w, strict=True):
                across, height = v.metres(q)
                spot = foot + across * np.array([-math.cos(t), math.sin(t)]) - height * cot * np.array([math.sin(t), math.cos(t)])
                base, h, gap = solve(hubs[i], spot, lean, cot, az)
                if p >= SURE and k >= 0.1 and TALL[0] <= h <= TALL[1] and gap <= limit and covered(sc, spot):
                    options[i].append((k * credible(h, gap, usual), (base, h, gap, float(p), spot)))
    return agree(options, hubs)


def sun_over(sc, s, x, y):
    """Azimut du soleil compté depuis le nord de la grille, et hauteur ; None s'il est inconnu, trop bas ou trop haut."""
    lon, lat = sc.to_grid.transform(x, y, direction="INVERSE")
    q = s.sun_at(lon, lat)
    if q is None or not shadow.SUN_RANGE[0] <= q[1] <= shadow.SUN_RANGE[1]:
        return None
    return q[0] + grid_to_true(sc.to_grid, lon, lat), q[1]


def find(scene, engine: Engine | None = None, s: Settings | None = None):
    """Cherche les éoliennes d'une scène. Renvoie (liste de dictionnaires, résumé). ``confirmed`` : l'ombre est là où elle doit être."""
    import rasterio
    t0, s, engine = time.time(), s or Settings(), engine or Engine()
    s.check()
    with rasterio.open(scene) as src:
        sc = _Scene(src, s)
        s, _, warned = complete(s, scene, *src.lnglat())
        s.check()
        sc.load()
        xy, w = sweep(sc, engine)
        xy, lean = xy[spread(xy, w, 25.0)], np.array(expected_shift(s))
        sky = sun_over(sc, s, *(np.array([sc.v.transform.c, sc.v.transform.f]) + np.array([sc.v.width, -sc.v.height]) * sc.g / 2))
        lit = s.use_shadow and "shadow_hub" in engine.s and sky is not None
        if lit:
            spots, k = sweep_shadows(sc, engine, *sky)
            t, cot = math.radians(sky[0]), 1 / math.tan(math.radians(sky[1]))
            v = -cot * np.array([math.sin(t), math.cos(t)]) - lean / s.hub_height  # de la machine à son ombre, par mètre de hauteur
            more = [p - h * v for p in spots[spread(spots, k, 25.0)] for h in (shadow.HEIGHT * u for u in shadow.LOOKS)]
            xy = np.concatenate([xy, np.array(more).reshape(-1, 2)])
        hubs, presence, like = refine(sc, engine, xy)
        shade = shadows(sc, engine, s, hubs) if lit else {}
        keep, sure = settle(hubs, presence, like, shade, SLACK[s.off_nadir is not None and s.view_azimuth is not None][1])
        if not lit and len(hubs):
            warned.append("position du soleil inconnue ou hors limites : aucune éolienne n'a pu être confirmée par son ombre")
        rows = []
        for i in keep:
            p, q = hubs[i], presence[i]
            base, h, gap, seen, _ = shade[i] if i in sure else (p - lean, None, None, None, None)
            lon, lat = sc.to_grid.transform(*base, direction="INVERSE")
            rows.append(dict(lon=round(lon, 7), lat=round(lat, 7), hub_height=None if h is None else round(h), confirmed=int(h is not None), presence=round(float(q), 3),
                             shadow_presence=None if seen is None else round(seen, 3), misfit_m=None if gap is None else round(gap, 1)))
        apart = [shade[i][2] for i in sure]
        if len(apart) >= 3 and np.median(apart) > ASKEW and (s.off_nadir is None or s.view_azimuth is None):
            warned.append(f"image prise de biais : moyeux et ombres ne s'alignent qu'à {np.median(apart):.0f} m près. Les pieds de mât sont donc mal placés : donnez l'angle de visée (--off-nadir et --view-azimuth)")
        area = sc.v.width * sc.v.height * sc.g**2 / 1e6
        sc.v.close()
    rows.sort(key=lambda r: (-r["confirmed"], -r["lat"], r["lon"]))
    rows = [dict(id=f"T{i + 1:04d}") | r for i, r in enumerate(rows)]
    return rows, dict(scene=str(scene), km2=round(area, 2), shadow_checked=bool(lit), confirmed=sum(r["confirmed"] for r in rows), unconfirmed=sum(1 - r["confirmed"] for r in rows),
                      warnings=warned, seconds=round(time.time() - t0, 1))


def trusted(rows, rep):
    """Les machines à lire : celles que leur ombre confirme ; toutes, si le soleil n'a pas permis d'en juger."""
    return [r for r in rows if r["confirmed"] or not rep["shadow_checked"]]


def write(rows, path):
    """Fichier de positions lisible par ``eolien run``."""
    h = io.StringIO(newline="")
    w = csv.DictWriter(h, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    _replace(path, h.getvalue())
