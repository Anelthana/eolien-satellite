"""Lire l'ombre d'une éolienne sur des images grossières : VENµS (5 m) et Sentinel-2 (10 m). Étude, pas livrée (docs/solutions.md, point 1).

Le lecteur calcule l'ombre que ferait la machine pour chaque orientation et chaque position des pales. Il retire le fond du terrain, prédit par les autres dates,
puis garde l'orientation qui explique le mieux ce qui reste. Le vent d'ERA5 aide à nettoyer les autres dates, pas la date lue : d'où les points témoins.

    python scripts/64_coarse_shadow.py venus --turbines turbines.parquet       # huit parcs -> results/grossier_parcs.csv et grossier_machines.csv (--parc FR-LQ1)
    python scripts/64_coarse_shadow.py sentinel2 --turbines turbines.parquet   # les mêmes ; hauteur, rayon et position viennent de « venus »
    python scripts/64_coarse_shadow.py temoins --turbines turbines.parquet     # points sans éolienne, en Oklahoma, avec et sans le vent (temoins_venus : 8 Go de mémoire)
    python scripts/64_coarse_shadow.py defauts --turbines turbines.parquet     # ombres simulées au défaut connu, ajoutées aux images -> results/grossier_defauts.csv
    python scripts/64_coarse_shadow.py bilan                                   # sans image -> results/grossier_bilan.json

  Images : VENµS, CNES et ISA, CC BY-NC 4.0, https://registry.opendata.aws/venus-l2a-cogs/ ; Sentinel-2, Copernicus, https://registry.opendata.aws/sentinel-2-l2a-cogs/
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import collections
import concurrent.futures as cf
import importlib.util
import json
import multiprocessing
import os
import re
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

from eolien.fusion import diff
from eolien.sun import sun

ROOT = Path(__file__).resolve().parents[1]
FARMS, MACHINES, DEFECTS, REPORT = (ROOT / "results" / f for f in ("grossier_parcs.csv", "grossier_machines.csv", "grossier_defauts.csv", "grossier_bilan.json"))
VENUS, COPERNICUS = "https://venus-l2a-cogs.s3.us-east-1.amazonaws.com", "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
TRIAL = "ARM"  # parc de réglage, en Oklahoma ; les sept autres sont jugés
SITES = {"ARM": (-97.6657, -97.6186, 36.5684, 36.6043), "ES-IC3XG": (-7.9676, -7.9279, 41.7216, 41.7567), "DUOLUN3": (116.3026, 116.3506, 41.8505, 41.8842), "OSTERILD": (8.6671, 8.7285, 56.9854, 57.021),
         "FR-LQ1": (2.6547, 2.6946, 45.7083, 45.7304), "FR-LUS": (0.0573, 0.0977, 46.3287, 46.3614), "ANJI": (119.8942, 119.9327, 30.7132, 30.7337), "ANANTAP": (77.5043, 77.537, 14.2659, 14.3018)}
SIZES = [(45, 25), (60, 35), (65, 26), (70, 45), (80, 41), (80, 50), (95, 50), (95, 60), (110, 57), (110, 70), (130, 65), (130, 80)]  # hauteur et rayon essayés
D, EVERY = np.pi / 180, np.arange(0, 360, 1.0)


class Satellite(NamedTuple):
    name: str
    px: float  # taille du pixel, en mètres
    blur: float  # flou, écart-type en mètres
    dark: tuple  # assombrissement d'un sol à l'ombre, par bande
    predictors: tuple  # bandes qui prédisent le fond
    smooth: int  # pixels ; les variations plus larges sont retirées
    mask: float  # mètres autour du mât laissés de côté
    near: int  # dates voisines qui prédisent le fond
    margin: float  # mètres autour de l'ombre
    lag: tuple = ()  # secondes entre les bandes


VENUS_5M = Satellite("VENµS", 5.0, 3.4, (0.72, 0.78, 0.82, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.93), (1, 4, 5, 8), 13, 20, 16, 22.5)  # bandes B3 à B12
S2_10M = Satellite("Sentinel-2", 10.0, 7.0, (0.70, 0.78, 0.84, 0.92), (0, 1, 2, 3), 9, 25, 24, 45, (0.0, 0.527, 1.005, 0.264))  # B02, B03, B04, B08


class View(NamedTuple):
    """Une machine, toutes ses dates."""
    image: np.ndarray  # [date, bande, ligne, colonne]
    x: np.ndarray  # est des colonnes et nord des lignes, en mètres depuis le mât
    y: np.ndarray
    suns: list
    turn: float  # nord de la grille - nord vrai


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- l'ombre calculée ---------------------------------------------------------------------------------------------------------------------------------------

def shadow_points(R, H, az, el, psi, theta, over=4.5, tilt=6, step=3.0):
    """Ombre des pales et de la nacelle : points au sol (est, nord) et surface de chacun, pour chaque orientation et chaque position des pales."""
    front = np.stack([np.sin(psi * D), np.cos(psi * D)], -1)[:, None, None, :]
    side = np.stack([np.cos(psi * D), -np.sin(psi * D)], -1)[:, None, None, :]
    s, cot, ct, st = np.array([np.sin(az * D), np.cos(az * D)]), 1 / np.tan(el * D), np.cos(tilt * D), np.sin(tilt * D)
    r = np.arange(step / 2 + 1, R, step)
    a = np.repeat((theta[:, None] + np.array([0, 120, 240])) * D, len(r), 1)[None]
    rr = np.tile(r, 3)[None, None, :]
    u, v = rr * np.sin(a), rr * np.cos(a)
    ground = (over - v * st)[..., None] * front + u[..., None] * side - ((H + v * ct + over * st) * cot)[..., None] * s
    chord = R * np.interp(rr / R, [0, 0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 1], [0.035, 0.04, 0.072, 0.055, 0.041, 0.031, 0.02, 0.005])
    facing = np.cos(el * D) * ct * np.cos((psi - az) * D) + np.sin(el * D) * st
    area = np.broadcast_to(chord * step * np.sqrt(facing ** 2 + 0.15 ** 2)[:, None, None] / np.sin(el * D), ground.shape[:3])
    q, d = np.linspace(-1, -10, 4) + 1, (psi - az) * D  # nacelle : 4 m de large et de haut, 10 m de long
    box = np.broadcast_to(q[None, None, :, None] * front - H * cot * s, (len(psi), len(theta), 4, 2))
    box_area = (4 * 10 + 4 * cot * (10 * np.abs(np.sin(d)) + 4 * np.abs(np.cos(d)))) / 4
    return np.concatenate([ground, box], 2), np.concatenate([area, np.broadcast_to(box_area[:, None, None], box.shape[:3])], 2)


def splat(ground, area, x, y, sat):
    """Part de chaque pixel à l'ombre : une tache par point, au flou du satellite."""
    gx, gy = (np.exp(-0.5 * ((ground[..., k, None] - c) / sat.blur) ** 2).astype(np.float32) for k, c in ((0, x), (1, y)))
    a = (area / (2 * np.pi * sat.blur ** 2)).astype(np.float32)[..., None]
    k = ground.shape[-2]
    return np.matmul((gy * a).reshape(-1, k, len(y)).transpose(0, 2, 1), gx.reshape(-1, k, len(x))).reshape(*ground.shape[:-2], len(y), len(x))


def tower(H, az, el, x, y, sat):
    z = np.arange(1.0, H, 2.0)
    ground = -(z / np.tan(el * D))[:, None] * np.array([np.sin(az * D), np.cos(az * D)])
    return splat(ground[None], (np.interp(z, [0, H], (4.2, 2.6)) * 2 / np.tan(el * D))[None], x, y, sat)[0]


# --- une machine --------------------------------------------------------------------------------------------------------------------------------------------

def sharp(a, k):
    """Retire les variations plus larges que ``k`` pixels."""
    from scipy.ndimage import uniform_filter
    return a - uniform_filter(a, k, mode="reflect")


def background(clean, target, d, sat, lam=0.05):
    """Fond de la date ``d``, prédit par les dates voisines."""
    near = np.argsort(np.abs(np.arange(len(clean)) - d), kind="stable")
    x = clean[near[near != d][:sat.near]][:, list(sat.predictors)].reshape(-1, clean.shape[-1]).T
    x = np.c_[(x - x.mean(0)) / (x.std(0) + 1e-6), np.ones(len(x))]
    ridge, y, w = np.eye(x.shape[1]) * lam * len(x), target.T, np.ones(len(x))
    ridge[-1, -1] = 0
    for _ in range(2):
        c = np.linalg.solve(x.T @ (w[:, None] * x) + ridge, x.T @ (w[:, None] * y))
        r = y - x @ c
        w = np.minimum(1, 2.5 / (np.abs(r / (1.48 * np.median(np.abs(r), 0) + 1e-6)).max(1) / 1.5 + 1e-9))
    return (x @ c).T


def residual(v, sat, R, H, wind):
    """Ce qui reste d'une image une fois le fond retiré, et son bruit. ``wind`` : direction supposée de la machine aux autres dates, ou None."""
    n, B, h, w = v.image.shape
    dark, shade = np.array(sat.dark)[None, :, None, None], np.zeros((n, h, w), np.float32)
    for k, (az, el) in enumerate(v.suns):
        el = max(el, 5)
        psi = np.array([wind[k] + v.turn]) if wind is not None and np.isfinite(wind[k]) else np.arange(0, 180, 20.0)
        shade[k] = tower(H, az, el, v.x, v.y, sat) + splat(*shadow_points(R, H, az, el, psi, np.arange(0, 120, 10.0)), v.x, v.y, sat).reshape(-1, h, w).mean(0)
    image = v.image.astype(np.float64)
    clean = (image / np.maximum(1 - dark * shade[:, None], 0.3)).reshape(n, B, -1)
    left = np.stack([(image[d] / np.maximum(background(clean, image[d].reshape(B, -1), d, sat).reshape(B, h, w), 1e-3) - 1).astype(np.float32) for d in range(n)])
    noise = np.maximum(1.48 * np.median(np.abs([[sharp(b, sat.smooth) for b in a] for a in left + dark * shade[:, None]]), 0), 0.008)
    noise[:, np.hypot(v.x[None], v.y[:, None]) < sat.mask] = 1e3
    return np.stack([[sharp(b, sat.smooth) for b in a] for a in left]), noise


def likelihood(left, noise, v, sat, R, H, psi, theta, dates, bands=None):
    """Vraisemblance de chaque orientation et de chaque position des pales : [date, bande, orientation, position]."""
    from scipy.ndimage import uniform_filter1d
    bands = range(left.shape[1]) if bands is None else bands
    out = np.zeros((len(dates), len(bands), len(psi), len(theta)), np.float32)
    for q, d in enumerate(dates):
        az, el = v.suns[d]
        cot, sx, sy = 1 / np.tan(el * D), np.sin(az * D), np.cos(az * D)
        c = np.flatnonzero(np.abs(v.x + H * cot * sx) < R + R * cot * abs(sx) + sat.margin)
        r = np.flatnonzero(np.abs(v.y + H * cot * sy) < R + R * cot * abs(sy) + sat.margin)
        if min(len(c), len(r)) < 6:
            continue
        c, r = slice(c[0], c[-1] + 1), slice(r[0], r[-1] + 1)
        s = splat(*shadow_points(R, H, az, el, psi, theta), v.x[c], v.y[r], sat).reshape(len(psi) * len(theta), *left[0, 0][r, c].shape)
        s = (s - uniform_filter1d(uniform_filter1d(s, sat.smooth, axis=1, mode="constant"), sat.smooth, axis=2, mode="constant")).reshape(len(s), -1)
        mast = sharp(tower(H, az, el, v.x, v.y, sat), sat.smooth)[r, c].ravel()
        for i, b in enumerate(bands):
            z = left[d, b] / noise[b]
            scale = max(1.0, 1.48 * np.median(np.abs(z)))
            w = 1 / (noise[b][r, c].ravel() * scale)
            z, m, t = np.clip(z[r, c].ravel() / scale, -8, 8), mast * w, s * (w * sat.dark[b]).astype(np.float32)
            m = m / (np.linalg.norm(m) + 1e-9)  # l'ombre du mât ne dit rien de l'orientation
            z, t = z - m * (m @ z), t - (t @ m)[:, None] * m
            fit, size = -(t @ z), np.einsum("ij,ij->i", t, t) + 1e-6
            a = np.clip(fit / size, 0.3, 1.2)
            out[q, i] = (a * fit - 0.5 * a * a * size).reshape(len(psi), len(theta))
    return out


def any_phase(L):
    """La position des pales est inconnue dans chaque bande : moyenne sur les positions, somme sur les bandes. -> [date, orientation]"""
    m = L.max(-1, keepdims=True)
    return (m[..., 0] + np.log(np.exp(L - m).mean(-1))).sum(-2)


def job(a):
    """Lecture d'une machine à chaque date."""
    v, sat, R, H, wind, step, phases, dates = a
    return any_phase(likelihood(*residual(v, sat, R, H, wind), v, sat, R, H, np.arange(0, 360, step, dtype=float), np.arange(0, 120, 120 / phases), dates))


def strength(P):
    return float((np.sign(P) * np.sqrt(np.abs(2 * P))).sum())


def size_job(a):
    """Quelle hauteur et quel rayon expliquent le mieux les images ? La direction n'est pas imposée."""
    v, sat, wind, dates = a
    left, noise = residual(v, sat, 41, 80, wind)
    return [strength(any_phase(likelihood(left, noise, v, sat, R, H, np.arange(0, 360, 20.0), np.arange(0, 120, 30.0), dates, (1, 3, 5, 8))).max(-1)) for H, R in SIZES]


def around(left, noise, v, sat, R, H, farm, dates, dx=0.0, dy=0.0):
    """Vraisemblance d'une position, d'une hauteur et d'un rayon, la machine étant à 30° au plus de la direction du parc."""
    v, tot = v._replace(x=v.x - dx, y=v.y - dy), 0.0
    for d in dates:
        P = any_phase(likelihood(left, noise, v, sat, R, H, farm[d] + v.turn + np.arange(-30, 31, 10.0), np.arange(0, 120, 20.0), [d], (1, 3, 5, 8)))[0]
        tot += strength(P.max() + np.log(np.exp(P - P.max()).mean()))
    return tot


def mast_job(a):
    """Position du mât : on part de la carte et on avance tant que l'image s'explique mieux."""
    v, sat, R, H, wind, farm, dates = a
    left, noise = residual(v, sat, R, H, wind)
    at, best = np.zeros(2), around(left, noise, v, sat, R, H, farm, dates)
    for step in (8, 4, 2, 1):
        for _ in range(3):
            tries = [at + q for q in ((step, 0), (-step, 0), (0, step), (0, -step))]
            s = [around(left, noise, v, sat, R, H, farm, dates, *q) for q in tries]
            if max(s) <= best:
                break
            at, best = tries[int(np.argmax(s))], max(s)
    return at.tolist()


def refine_job(a):
    v, sat, R, H, wind, farm, dates = a
    left, noise = residual(v, sat, R, H, wind)
    return [[around(left, noise, v, sat, r, h, farm, dates) for r in (R - 6, R, R + 6)] for h in (H - 10, H, H + 10)]


# --- un parc ------------------------------------------------------------------------------------------------------------------------------------------------

def smooth(P, psi, turn, natural):
    """Probabilité de chaque lecture, étalée par la dispersion naturelle des machines, en azimut vrai : [machine, date, 360]."""
    p = np.exp(P - P.max(-1, keepdims=True))
    p = p / p.sum(-1, keepdims=True) @ (np.exp(-0.5 * (diff(EVERY[None], psi[:, None]) / natural) ** 2) / (natural * np.sqrt(2 * np.pi)))
    return np.stack([[np.interp((EVERY + c) % 360, np.r_[EVERY, 360], np.r_[r, r[0]]) for r in q] for q, c in zip(p, turn)])


def persistent(q, dates=None, rounds=6):
    """Écart persistant de chaque machine et direction du parc à chaque date, tour à tour. Une lecture sur cinq peut être fausse."""
    lq = np.log(0.8 * (q if dates is None else q[:, dates]) + 0.2 / 360)
    own, tries = np.zeros(len(q)), np.arange(-60, 61)
    for _ in range(rounds):
        shifted = np.stack([[np.interp((EVERY + o) % 360, np.r_[EVERY, 360], np.r_[r, r[0]]) for r in m] for m, o in zip(lq, own)])
        whole, new = shifted.sum(0), np.empty(len(q))
        for i in range(len(q)):
            others = EVERY[(whole - shifted[i]).argmax(-1)]
            curve = np.take_along_axis(lq[i], ((others[:, None] + tries) % 360).astype(int), 1).sum(0)
            k = int(np.clip(curve.argmax(), 1, len(tries) - 2))
            a, b, c = curve[k - 1:k + 2]
            new[i] = tries[k] + (0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c < 0 else 0)
        own = new - np.median(new)
    return own, EVERY[whole.argmax(-1)]


def register(A):
    """Superpose toutes les dates : [date, bande, ligne, colonne] -> décalage de chaque date, en pixels."""
    c = sibling("63_cbers")
    f = np.stack([[c.outline(b) for b in a] for a in A])
    cur, move = f.copy(), np.zeros((len(A), 2))
    for _ in range(3):
        ref = np.median(cur, 0)
        for d in range(len(A)):
            q = np.array([c.offset(b, r, 5) for b, r in zip(cur[d], ref)])
            move[d] += np.average(q[:, :2], axis=0, weights=np.maximum(q[:, 2], 1e-3))
            cur[d] = [c.moved(b, *move[d]) for b in f[d]]
    return move - np.median(move, 0)


def shift(A, move):
    """Déplace chaque date, sur place : toutes ensemble, elles tiendraient deux fois en mémoire."""
    moved = sibling("63_cbers").moved
    for a, m in zip(A, move):
        for b in a:
            b[:] = moved(b, *m)


def views(crop, x, y, epsg, times, off=None):
    """Une ``View`` par machine. ``crop`` : fonction (est, nord) -> (image, coin ouest, coin nord), en mètres de la grille."""
    from pyproj import Transformer
    tr, out = Transformer.from_crs(4326, epsg, always_xy=True), []
    when = [datetime.fromisoformat(t).replace(tzinfo=UTC) for t in times]
    for i, (e, n) in enumerate(zip(x, y)):
        im, west, north, px = crop(i, e, n)
        lon, lat = tr.transform(e, n, direction="INVERSE")
        e2, n2 = tr.transform(lon, lat + 0.001)
        turn, (dx, dy) = np.degrees(np.arctan2(e2 - e, n2 - n)), (0, 0) if off is None else off[i]
        out.append(View(im, west + (np.arange(im.shape[-1]) + 0.5) * px - e - dx, north - (np.arange(im.shape[-2]) + 0.5) * px - n - dy, [(a + turn, b) for a, b in (sun(t, lon, lat) for t in when)], turn))
    return out


def record(essai, site, times, wind, own, halves, farm, t, extra):
    """Ajoute un parc aux deux fichiers publiés."""
    new = (pd.DataFrame(dict(essai=essai, parc=site, t=times, direction=farm.astype(int), vent=wind[:, 0].round(1), vent_de=wind[:, 1].round(0).astype(int))),
           pd.DataFrame(dict(essai=essai, parc=site, id=t.id.astype(str).to_numpy(), lon=t.lon.round(6).to_numpy(), lat=t.lat.round(6).to_numpy(), dates=len(times), ecart=own.round(2), dates_paires=halves[0].round(2), dates_impaires=halves[1].round(2)) | extra))
    for f, d in zip((FARMS, MACHINES), new):
        old = pd.read_csv(f, dtype=dict(id=str)) if f.exists() else d[:0]
        pd.concat([old[(old.essai != essai) | (old.parc != site)], d]).sort_values(["essai", "parc"], kind="stable").to_csv(f, index=False)


def read_farm(essai, site, V, sat, R, H, times, wind, t, ex, step, phases, natural, every=1, given=True, extra=None):
    dates = [d for d in range(0, len(times), every) if V[0].suns[d][1] > 12]
    known = np.where(wind[:, 0] >= 4, wind[:, 1], np.nan) if given else None
    P = np.stack(list(ex.map(job, [(v, sat, R, H, known, step, phases, dates) for v in V])))
    q = smooth(P, np.arange(0, 360, step, dtype=float), [v.turn for v in V], natural)
    own, farm = persistent(q)
    half = [persistent(q, np.arange(k, len(dates), 2))[0] for k in (0, 1)]
    record(essai, site, [times[d] for d in dates], wind[dates], own, half, farm, t, extra or {})
    e = np.abs(diff(farm, wind[dates][:, 1]))[wind[dates][:, 0] >= 5]
    print(f"{essai} {site} : {len(V)} machines, {len(dates)} dates, dont {len(e)} à 5 m/s ; axe à {np.median(np.minimum(e, 180 - e)):.0f}° du vent, bon sens {(e < 90).mean():.2f}", flush=True)
    return own, farm, dates


# --- VENµS --------------------------------------------------------------------------------------------------------------------------------------------------

def listing(bucket, prefix, folders=True):
    get, out, token = sibling("63_cbers").get, [], None
    while True:
        q = {"prefix": prefix, "list-type": 2} | ({"delimiter": "/"} if folders else {}) | ({"continuation-token": token} if token else {})
        text = get(f"{bucket}/?{urllib.parse.urlencode(q)}")
        out += re.findall(r"<CommonPrefixes><Prefix>([^<]*)" if folders else r"<Key>([^<]*)</Key>", text)
        token = re.search(r"<NextContinuationToken>([^<]*)", text)
        if not token:
            return out
        token = token[1].replace("&amp;", "&")


def remote(url, lon, lat, west, east, south, north):
    """Fenêtre d'une image à distance, en mètres autour des points donnés : (pixels, transformation, projection, est et nord des points)."""
    import rasterio
    from rasterio.warp import transform
    from rasterio.windows import from_bounds
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", VSI_CACHE="TRUE")
    with rasterio.open(f"/vsicurl/{url}") as s:
        x, y = map(np.array, transform("EPSG:4326", s.crs, list(lon), list(lat)))
        w = from_bounds(x.min() - west, y.min() - south, x.max() + east, y.max() + north, s.transform).round_offsets().round_lengths()
        return s.read(1, window=w, boundless=True, fill_value=0), s.window_transform(w), s.crs.to_epsg(), x, y


def farm_machines(site, turbines):
    a, b, c, d = SITES[site]
    t = pd.read_parquet(turbines)
    return t[t.lon.between(a, b) & t.lat.between(c, d)].sort_values("lon")[:22 if site == TRIAL else 20]


def venus_images(site, t, work):
    """Dates à 2 % de nuages au plus, bandes B3 à B12, superposées."""
    f = work / f"venus_{site}.npz"
    if not f.exists():
        get = sibling("63_cbers").get
        with cf.ThreadPoolExecutor(48) as ex:
            days = [f"{site}/"]
            for _ in range(4):  # année, mois, jour, passage
                days = sum(ex.map(lambda p: listing(VENUS, p), days), [])
            files = list(ex.map(lambda p: listing(VENUS, p, False), days))
            clouds = list(ex.map(lambda k: json.loads(get(f"{VENUS}/{next(x for x in k if x.endswith('STAC.json'))}"))["properties"].get("eo:cloud_cover"), files))
        keep = sorted((d.split("XS_")[1][:15], k) for d, k, c in zip(days, files, clouds) if c is not None and c <= 2)
        url = [(i, b, next(x for x in k if x.endswith(f"SRE_B{b}.tif"))) for i, (_, k) in enumerate(keep) for b in range(3, 13)]
        with cf.ThreadPoolExecutor(40) as ex:
            got = list(ex.map(lambda q: remote(f"{VENUS}/{q[2]}", t.lon, t.lat, 300, 300, 200, 400), url))
        h, w = (min(g[0].shape[k] for g in got) for k in (0, 1))
        A = np.stack([g[0][:h, :w] for g in got]).reshape(len(keep), 10, h, w).astype(np.float32)
        _, T, epsg, x, y = got[0]
        del got  # plusieurs Go
        shift(A, register(A[:, [4, 8], :900, :900]))
        when = [f"{d[:4]}-{d[4:6]}-{d[6:8]}T{d[9:11]}:{d[11:13]}:{d[13:15]}" for d, _ in keep]
        work.mkdir(parents=True, exist_ok=True)
        np.savez(f, A=A, corner=[T.c, T.f], epsg=epsg, x=x, y=y, when=when, wind=sibling("63_cbers").winds(when, t.lat.mean(), t.lon.mean()))
    return np.load(f)


def cropper(A, corner, px, west, east, south, north):
    def crop(_, e, n):
        c0, c1 = int((e - west - corner[0]) / px), int((e + east - corner[0]) / px)
        r0, r1 = int((corner[1] - n - north) / px), int((corner[1] - n + south) / px)
        return A[:, :, r0:r1, c0:c1], corner[0] + c0 * px, corner[1] - r0 * px, px
    return crop


def venus(a, ex):
    for site in [s for s in SITES if a.parc in (None, s)]:
        t, sat = farm_machines(site, a.turbines), VENUS_5M
        z = venus_images(site, t, a.work)
        times, wind, crop = z["when"].tolist(), z["wind"], cropper(z["A"], z["corner"], 5.0, 250, 250, 150, 350)
        V, known, few = views(crop, z["x"], z["y"], int(z["epsg"]), times), np.where(wind[:, 0] >= 4, wind[:, 1], np.nan), range(0, len(times), max(1, len(times) // 24))
        H, R = SIZES[int(np.sum(list(ex.map(size_job, [(v, sat, known, few) for v in V[::max(1, len(V) // 7)]])), 0).argmax())]
        up = [d for d in range(len(times)) if V[0].suns[d][1] > 12]
        P = np.stack(list(ex.map(job, [(v, sat, R, H, known, 10, 4, up) for v in V])))
        farm = np.full(len(times), np.nan)
        farm[up] = persistent(smooth(P, np.arange(0, 360, 10.0), [v.turn for v in V], 10))[1]
        some = up[::max(1, len(up) // 24)]
        off = list(ex.map(mast_job, [(v, sat, R, H, known, farm, some) for v in V]))
        V = views(crop, z["x"], z["y"], int(z["epsg"]), times, off)
        s = np.sum(list(ex.map(refine_job, [(v, sat, R, H, known, farm, some[::2]) for v in V[::max(1, len(V) // 8)]])), 0)
        i, k = np.unravel_index(s.argmax(), s.shape)
        H, R, off = H + 10 * (i - 1), R + 6 * (k - 1), np.array(off)
        read_farm("VENµS", site, V, sat, R, H, times, wind, t, ex, 5, 8, 10, extra=dict(moyeu=H, rayon=R, est=off[:, 0], nord=off[:, 1]))


# --- Sentinel-2 ---------------------------------------------------------------------------------------------------------------------------------------------

def tile(lon, lat, zone):
    """Case de l'archive qui contient ce point, dans ce fuseau."""
    from rasterio.warp import transform
    (e,), (n,) = transform("EPSG:4326", f"EPSG:{(32600 if lat >= 0 else 32700) + zone}", [lon], [lat])
    col = ("STUVWXYZ", "ABCDEFGH", "JKLMNPQR")[zone % 3][int(e // 1e5) - 1]
    return f"{zone}/{'CDEFGHJKLMNPQRSTUVWX'[int((lat + 80) // 8)]}/{col}{'ABCDEFGHJKLMNPQRSTUV'[(int(n // 1e5) + (5 if zone % 2 == 0 else 0)) % 20]}"


def sentinel2_images(name, lon, lat, years, half, work):
    """Passages dont le sol est visible à 95 % autour du parc, bandes B02, B03, B04, B08, superposés."""
    f = work / f"s2_{name}.npz"
    if not f.exists():
        get, at = sibling("63_cbers").get, ((lon,), (lat,), half, half, half, half)

        def meta(p):
            m = json.loads(get(f"{COPERNICUS}/{p}{p.rstrip('/').rsplit('/', 1)[1]}.json") or "{}")
            return (m["properties"]["datetime"][:19], p) if m else None

        def clear(q):
            try:
                return np.isin(remote(f"{COPERNICUS}/{q[1]}SCL.tif", *at)[0], [4, 5, 6, 7, 11]).mean() > 0.95
            except OSError:
                return False
        with cf.ThreadPoolExecutor(48) as ex:
            zone = int((lon + 180) // 6) + 1
            case = next(c for c in (tile(lon, lat, z) for z in (zone, zone - 1, zone + 1)) if listing(COPERNICUS, f"sentinel-s2-l2a-cogs/{c}/"))  # au bord d'un fuseau, seule une des deux cases existe
            found = sum(ex.map(lambda p: listing(COPERNICUS, f"sentinel-s2-l2a-cogs/{case}/{p}/"), [f"{y}/{m}" for y in years for m in range(1, 13)]), [])
            one = {}
            for q in sorted(filter(None, ex.map(meta, found)), key=lambda q: q[1]):
                one[q[1].rstrip("/").rsplit("/", 1)[1][:3], q[0][:16]] = q  # un seul traitement par passage, le plus récent
            keep = sorted(q for q, ok in zip(one.values(), ex.map(clear, one.values())) if ok)
            got = list(ex.map(lambda u: remote(u, *at), [f"{COPERNICUS}/{p}{b}.tif" for _, p in keep for b in ("B02", "B03", "B04", "B08")]))
        h, w = (min(g[0].shape[k] for g in got) for k in (0, 1))
        A = np.stack([g[0][:h, :w] for g in got]).reshape(len(keep), 4, h, w).astype(np.float32)
        shift(A, register(A[:, 1:]))
        when = [q[0] for q in keep]
        work.mkdir(parents=True, exist_ok=True)
        np.savez(f, A=A, corner=[got[0][1].c, got[0][1].f], epsg=got[0][2], when=when, wind=sibling("63_cbers").winds(when, lat, lon))
    return np.load(f)


def sentinel2_views(z, lon, lat, off):
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, int(z["epsg"]), always_xy=True).transform(np.asarray(lon), np.asarray(lat))
    return views(cropper(z["A"], z["corner"], 10.0, 300, 300, 150, 600), x, y, int(z["epsg"]), z["when"].tolist(), off)


def same_farm(site, work):
    """Les machines déjà lues par VENµS, décalages compris, et leurs images Sentinel-2 des deux années où VENµS en a le plus."""
    t, when = (d[(d.essai == "VENµS") & (d.parc == site)] for d in (pd.read_csv(MACHINES, dtype=dict(id=str)), pd.read_csv(FARMS)))
    years = collections.Counter(d[:4] for d in when.t)
    years = range(2018, 2026) if site == TRIAL else sorted(sorted(years, key=years.get, reverse=True)[:2])
    half = max(np.ptp(t.lon) / 2 * np.cos(t.lat.mean() * D) * 111320, np.ptp(t.lat) / 2 * 110570) + 1000
    return t, sentinel2_images(site, t.lon.mean(), t.lat.mean(), years, half, work)


def sentinel2(a, ex):
    for site in [s for s in SITES if a.parc in (None, s)]:
        t, z = same_farm(site, a.work)
        off = t[["est", "nord"]].to_numpy()
        read_farm("Sentinel-2", site, sentinel2_views(z, t.lon, t.lat, off), S2_10M, t.rayon.iloc[0], t.moyeu.iloc[0], z["when"].tolist(), z["wind"], t, ex, 10, 8, 12)


# --- points vides et défauts cachés -------------------------------------------------------------------------------------------------------------------------

def empty_points(z, turbines, n=40, far=450.0, seed=1):
    """Points à plus de 450 m de toute éolienne et à plus de 250 m les uns des autres."""
    from pyproj import Transformer
    tr, (x0, y0), side, r, out = Transformer.from_crs(4326, int(z["epsg"]), always_xy=True), z["corner"], z["A"].shape[-1] * 10.0, np.random.default_rng(seed), []
    lon, lat = tr.transform(x0 + side / 2, y0 - side / 2, direction="INVERSE")
    t = pd.read_parquet(turbines)
    t = t[(t.lon - lon).abs().lt(0.08) & (t.lat - lat).abs().lt(0.06)]
    x, y = tr.transform(t.lon.to_numpy(), t.lat.to_numpy())
    while len(out) < n:
        a, b = x0 + r.uniform(480, side - 480), y0 - r.uniform(800, side - 400)
        if np.hypot(x - a, y - b).min() > far and (not out or np.hypot(*(np.array(out) - (a, b)).T).min() > 250):
            out.append((a, b))
    lon, lat = tr.transform(*np.array(out).T, direction="INVERSE")
    return pd.DataFrame(dict(id=[f"vide{i}" for i in range(n)], lon=lon, lat=lat))


def temoins(a, ex):
    """Le vent donné au nettoyage du fond suffit-il à le retrouver ? Points vides, puis vraies machines, avec et sans lui."""
    t, z = same_farm(TRIAL, a.work)
    empty = empty_points(z, a.turbines)[:12]
    for name, p in (("points vides", empty), ("machines", t[:12])):
        V = sentinel2_views(z, p.lon, p.lat, None)
        for given in (True, False):
            read_farm(f"Sentinel-2, {name}, {'avec' if given else 'sans'} vent", TRIAL, V, S2_10M, 41, 80, z["when"].tolist(), z["wind"], p, ex, 15, 4, 12, every=3, given=given)


def temoins_venus(a, ex):
    """Le même contrôle avec VENµS. Un point vide est à 170 m de chaque machine, hors de son ombre."""
    t = pd.read_csv(MACHINES, dtype=dict(id=str)).query("essai == 'VENµS' and parc == @TRIAL")
    z = venus_images(TRIAL, t, a.work)
    crop, off = cropper(z["A"], z["corner"], 5.0, 250, 250, 150, 350), t[["est", "nord"]].to_numpy()
    for name, away in (("points vides", (140, -100)), ("machines", (0, 0))):
        V = views(crop, z["x"], z["y"], int(z["epsg"]), z["when"].tolist(), off + away)[::2]
        for given in (True, False):
            read_farm(f"VENµS, {name}, {'avec' if given else 'sans'} vent", TRIAL, V, VENUS_5M, 41, 80, z["when"].tolist(), z["wind"], t[::2], ex, 15, 4, 10, every=2, given=given)


def drawn(a):
    """Ombre d'une éolienne simulée par le simulateur du dépôt, à chaque date et dans chaque bande : part de lumière qui reste."""
    import cv2

    from eolien.satsim import ground_projection, shadow_mask
    from eolien.simulator import Turbine
    v, yaw, seed = a
    r = np.random.default_rng(seed)
    R, H, blur, dark = 41 * r.uniform(0.97, 1.03), 80 * r.uniform(0.97, 1.03), r.uniform(6, 7.5), np.array(S2_10M.dark) * r.uniform(0.85, 1.0)
    out = np.ones((len(yaw), 4, len(v.y), len(v.x)), np.float32)
    for d, (az, el) in enumerate(v.suns):
        if el < 12:
            continue
        speed, first = r.uniform(60, 100) * r.choice([1, 0], p=[0.85, 0.15]), r.uniform(0, 120)  # degrés par seconde ; une machine sur sept est arrêtée
        reach = H / np.tan(el * D)
        c = -np.array([np.sin(az * D), np.cos(az * D)]) * reach / 2
        n = int((reach + 2 * R / np.tan(el * D) + 2 * R + 80) / 2)
        n = min(n + n % 2, 420)
        gx, gy = np.meshgrid((v.x - c[0]) / 2 + n / 2 - 0.5, n / 2 - 0.5 - (v.y - c[1]) / 2)
        for b, lag in enumerate(S2_10M.lag):
            m = shadow_mask(Turbine(yaw=yaw[d], hub_h=H, radius=R, phase=first + speed * lag, pitch=3.0, sun=(az, el)), n, 2.0, -c, ground_projection((az, el)))
            out[d, b] -= dark[b] * cv2.remap(cv2.GaussianBlur(m, (0, 0), blur / 2), gx.astype(np.float32), gy.astype(np.float32), cv2.INTER_LINEAR, borderValue=0)
    return out


def defauts(a, ex):
    """Quarante éoliennes simulées, seize sans défaut, les autres à 5, 10 ou 15° : retrouve-t-on le défaut ?"""
    _, z = same_farm(TRIAL, a.work)
    p, r, wind = empty_points(z, a.turbines), np.random.default_rng(7), z["wind"]
    defect = r.permutation(np.r_[np.zeros(16), np.tile([5, -5], 4), np.tile([10, -10], 4), np.tile([15, -15], 4)])
    yaw = wind[None, :, 1] + defect[:, None] + r.normal(0, 9, (len(p), len(wind)))
    V = sentinel2_views(z, p.lon, p.lat, None)
    V = [v._replace(image=v.image * m) for v, m in zip(V, ex.map(drawn, [(v, (y + v.turn) % 360, 100 + i) for i, (v, y) in enumerate(zip(V, yaw))]))]
    V = [v._replace(x=v.x - e, y=v.y - n) for v, (e, n) in zip(V, r.normal(0, 1.5, (len(p), 2)))]  # position connue à 1,5 m près
    dates, known = [d for d in range(0, len(wind), 2) if V[0].suns[d][1] > 12], np.where(wind[:, 0] >= 4, wind[:, 1], np.nan)
    P = np.stack(list(ex.map(job, [(v, S2_10M, 41, 80, known, 10, 8, dates) for v in V])))
    q = smooth(P, np.arange(0, 360, 10.0), [v.turn for v in V], 12)
    own = {n: persistent(q, np.linspace(0, len(dates) - 1, n).round().astype(int))[0] for n in (20, 40, 80, len(dates))}
    pd.DataFrame(dict(point=p.id, lon=p.lon.round(6), lat=p.lat.round(6), defaut=defect.astype(int)) | {f"ecart_{n}": (o - np.median(o[defect == 0])).round(2) for n, o in own.items()}).to_csv(DEFECTS, index=False)


# --- le bilan -----------------------------------------------------------------------------------------------------------------------------------------------

def bilan():
    f, m, h = pd.read_csv(FARMS), pd.read_csv(MACHINES, dtype=dict(id=str)), pd.read_csv(DEFECTS)
    out = dict(parcs=[])
    for (essai, site), g in f.groupby(["essai", "parc"], sort=False):
        k, w = m[(m.essai == essai) & (m.parc == site)], g[g.vent >= 5]
        e = np.abs(diff(w.direction, w.vent_de))
        axis, sense = float(np.median(np.minimum(e, 180 - e))), float((e < 90).mean())
        out["parcs"].append(dict(essai=essai, parc=site, machines=len(k), dates=len(g), dates_ventees=len(w), axe_au_vent=round(axis, 0), bon_sens=round(sense, 2), tenu=bool(axis <= 20 and sense >= 0.8),
                                 repetition=round(float((k.dates_paires - k.dates_impaires).std() / 2), 1), correlation=round(float(np.corrcoef(k.dates_paires, k.dates_impaires)[0, 1]), 2)))
    p = pd.DataFrame(out["parcs"])
    judged = p[(p.essai == "VENµS") & (p.parc != TRIAL)]
    out["critere_1"] = dict(parcs=len(judged), tenus=int(judged.tenu.sum()))
    out["critere_2"] = dict(repetition_mediane=round(float(judged.repetition.median()), 1))
    both = m[m.essai == "VENµS"].merge(m[m.essai == "Sentinel-2"], on=["parc", "id"], suffixes=("_v", "_s"))
    for name, q in (("critere_3", both[both.parc != TRIAL]), ("oklahoma", both[both.parc == TRIAL])):
        if len(q):
            out[name] = agreement(q)
    n = [c for c in h if c.startswith("ecart_")]
    zero = h.defaut == 0
    out["critere_6"] = {c[6:]: dict(fausse_alerte_max=round(float(h[c][zero].abs().max()), 1), vus={str(s): round(float((h[c][h.defaut.abs() == s].abs() > h[c][zero].abs().max()).mean()), 2) for s in (5, 10, 15)},
                                    erreur=round(float((h[c] - h.defaut).std()), 1), pente=round(float(np.polyfit(h.defaut, h[c], 1)[0]), 2)) for c in n}
    return out


def agreement(q, draws=10000):
    """Les écarts des deux satellites concordent-ils ? Hasard : machines échangées à l'intérieur de chaque parc."""
    a, b = (q[c] - q.groupby("parc")[c].transform("mean") for c in ("ecart_v", "ecart_s"))
    r, rng, groups = float(np.corrcoef(a, b)[0, 1]), np.random.default_rng(0), list(q.reset_index(drop=True).groupby("parc").indices.values())
    a, b, more = a.to_numpy(), b.to_numpy(), 0
    for _ in range(draws):
        c = b.copy()
        for g in groups:
            c[g] = b[rng.permutation(g)]
        more += np.corrcoef(a, c)[0, 1] >= r
    return dict(machines=len(q), correlation=round(r, 2), hasard=round((more + 1) / (draws + 1), 3), ecart_type=round(float((a - b).std()), 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["venus", "sentinel2", "temoins", "temoins_venus", "defauts", "bilan"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    ap.add_argument("--work", type=Path, default=Path("grossier"))
    ap.add_argument("--parc", choices=list(SITES), help="un seul parc")
    ap.add_argument("--processus", type=int, default=4)
    a = ap.parse_args()
    if a.etape == "bilan":
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(pd.DataFrame(B.pop("parcs")).to_string(), *B.items(), sep="\n")
    else:
        with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn")) as pool:  # « fork » se bloque parfois après un téléchargement
            dict(venus=venus, sentinel2=sentinel2, temoins=temoins, temoins_venus=temoins_venus, defauts=defauts)[a.etape](a, pool)
