"""Planche de contrôle : ce que la chaîne a lu, machine par machine, sur l'image et sur l'ombre redressée."""
from __future__ import annotations

import glob
import json
import math
import re
import unicodedata
from pathlib import Path

import cv2
import numpy as np

from . import shadow
from .fusion import diff
from .pipeline import Settings, _Scene, grid_to_true
from .sun import shadow_shift
from .tables import read_table

DECIMAL = re.compile(r"-?\d+,\d+")  # nombre réécrit par un tableur français
SHOWN = ("ok", "review", "no_turbine")  # une position hors de l'image ou impossible n'a rien à montrer
SIDE, HALF_M, TITLE = 300, 80.0, 44  # côté d'une vue (pixels), demi-côté au sol (m), bandeau de texte
FINAL, MACHINE, SHADOW = (0, 255, 255), (255, 200, 0), (255, 0, 255)  # jaune, bleu ciel, magenta (BVR)


def _text(img, lines):
    for k, (t, color) in enumerate(lines):
        t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()  # polices d'OpenCV : pas d'accents
        cv2.putText(img, t[:78], (6, 17 + 19 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)


def _arrow(img, tail, tip, color):
    a, b = (tuple(int(round(float(v))) for v in p) for p in (tail, tip))
    cv2.arrowedLine(img, a, b, (0, 0, 0), 4, cv2.LINE_AA, tipLength=0.25)
    cv2.arrowedLine(img, a, b, color, 2, cv2.LINE_AA, tipLength=0.25)


def _number(r, k):
    return float(r[k]) if r.get(k) not in (None, "") else None


def _readings(r):
    """Azimuts à dessiner : la lecture retenue ; les deux avis en plus s'ils se contredisent."""
    y, m, o = (_number(r, k) for k in ("yaw_deg", "machine_yaw_deg", "shadow_yaw_deg"))
    apart = m is not None and o is not None and abs(diff(m, o)) > Settings.shadow_gap
    return [(a, c) for a, c in ((m if apart else None, MACHINE), (o if apart else None, SHADOW), (y, FINAL)) if a is not None]


def lit(s, r):
    """(azimut, hauteur) du soleil, si l'ombre de cette machine a pu être cherchée ; sinon None."""
    sky = s.sun_at(float(r["lon"]), float(r["lat"])) if s.use_shadow else None
    return sky if sky is not None and shadow.SUN_RANGE[0] <= sky[1] <= shadow.SUN_RANGE[1] else None


def cell(sc, r, s, big=False):
    """Une machine : bandeau, image nord en haut, ombre redressée. Les flèches vont du moyeu vers où regarde le rotor.
    ``big`` : aucune ombre à montrer, l'image prend toute la place."""
    side = 2 * SIDE if big else SIDE
    out, (x, y) = np.zeros((TITLE + side, 2 * SIDE, 3), np.uint8), sc.to_grid.transform(float(r["lon"]), float(r["lat"]))
    north, arrows = grid_to_true(sc.to_grid, float(r["lon"]), float(r["lat"])), _readings(r)
    yaw, wide = _number(r, "yaw_deg"), _number(r, "half_width_90_deg")
    what = "aucun azimut" if yaw is None else f"{yaw:.0f} +/- {wide:.0f} deg, confiance {_number(r, 'confidence') or 0:.2f}"
    _text(out, [(f"{r['id']} : {r['status']}, {what}", (255, 255, 255)), (r.get("reasons") or "", (180, 180, 180))])
    hub = x + (_number(r, "hub_east_m") or 0), y + (_number(r, "hub_north_m") or 0)
    im, k, sky = sc.chip(*hub, HALF_M), side / (2 * HALF_M), lit(s, r)
    if im is not None:
        view = cv2.resize(im, (side, side), interpolation=cv2.INTER_CUBIC)
        for a, c in arrows:
            t = math.radians(a + north)
            u, mid = np.array([math.sin(t), -math.cos(t)]) * k, (side - 1) / 2
            _arrow(view, mid + 18 * u, mid + 55 * u, c)
        out[TITLE:, :side] = view
    if sky is not None and not big:
        az, el, height = sky[0] + north, sky[1], _number(r, "hub_height_m") or s.hub_height
        (e, n), half = shadow_shift(az, el, height), shadow.reach(el, height)
        im = sc.chip(x + e, y + n, half)
        if im is not None:
            v = shadow.view(sc.g, sc.within(x, y, (x + e, y + n), half), az, el, height)
            view, k = cv2.resize(v.warp(im), (SIDE, SIDE), interpolation=cv2.INTER_CUBIC), SIDE / v.size
            for a, c in arrows if _number(r, "shadow_yaw_deg") is not None else []:
                t = math.radians(a + north)
                d = np.array([math.sin(t), -math.cos(t)])  # vers où regarde le rotor, au sol, en pixels de l'image
                tail, tip = (np.array(v.pixel(m * d @ v.right, height + m * d @ v.up / v.cot)) * k for m in (18, 55))
                _arrow(view, tail, tip, c)
            out[TITLE:, SIDE:] = view
    return out


def sheets(report, status=("review",), scene=None, columns=3, lines=6):
    """Écrit ``<scène>.planche_01.jpg``... à côté du rapport. Renvoie les chemins (aucun s'il n'y a rien à montrer)."""
    import rasterio
    base = str(report).removesuffix(".report.json")
    rep = json.loads(Path(f"{base}.report.json").read_text(encoding="utf-8"))
    names, table = read_table(f"{base}.csv")
    if not {"status", "lon", "lat", "yaw_deg"} <= set(names):
        raise ValueError(f"{base}.csv : ce n'est plus le CSV écrit par « eolien run »")
    rows = [{k: v.replace(",", ".") if DECIMAL.fullmatch(v) else v for k, v in r.items()} for _, r in table if r["status"] in status]
    s, out = Settings(**rep["settings"]), []
    for old in Path(base).parent.glob(glob.escape(Path(base).name) + ".planche_*.jpg"):  # les pages d'un lancement précédent ne disent plus la même chose
        old.unlink()
    if not rows:
        return out
    big = not any(lit(s, r) for r in rows)
    lines = lines // 2 if big else lines
    with rasterio.open(scene or rep["scene"]) as src:
        sc = _Scene(src, s)
        cells = [cv2.copyMakeBorder(cell(sc, r, s, big), 0, 8, 0, 8, cv2.BORDER_CONSTANT) for r in rows]
        sc.v.close()
    for a in range(0, len(cells), columns * lines):
        page = cells[a:a + columns * lines]
        page += [np.zeros_like(cells[0])] * (-len(page) % columns)
        out.append(f"{base}.planche_{len(out) + 1:02d}.jpg")
        whole = np.vstack([np.hstack(page[i:i + columns]) for i in range(0, len(page), columns)])
        Path(out[-1]).write_bytes(cv2.imencode(".jpg", whole, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes())  # cv2.imwrite échoue sans rien dire
    return out
