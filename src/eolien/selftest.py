"""Contrôle d'installation : une scène simulée d'azimuts connus, traitée par la chaîne complète."""
from __future__ import annotations

import dataclasses
import tempfile
from pathlib import Path

import cv2
import numpy as np

from .fusion import diff
from .pipeline import Settings, grid_to_true, process_scene, utm_epsg
from .satsim import _layers
from .simulator import Turbine

SCENE = Settings(off_nadir=16.3, view_azimuth=202, sun_azimuth=150, sun_elevation=45, hub_height=80, use_context=False)  # vérité de la scène simulée


def make_scene(path, crs="utm", dtype="uint8", seed=0, n=9, res=0.5, view=(0.12, 0.3), odd=(), hidden=(), bare=(), size=1.0):
    """Scène de 900 m : ``n`` éoliennes simulées d'azimuts connus. Renvoie [(id, lon, lat, azimut vrai)].

    Soleil à 150° et 45° de hauteur. Machines ``odd`` : dessinées à l'envers de leur ombre, qui reste juste ;
    ``hidden`` : invisibles, seule leur ombre est là ; ``bare`` : sans ombre. ``size`` : échelle des machines (1 : moyeu à 80 m, rotor de 90 m)."""
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_origin
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    rng, lon0, lat0 = np.random.default_rng(seed), 174.9, -40.4
    epsg = utm_epsg(lon0, lat0)
    fwd = Transformer.from_crs(4326, epsg, always_xy=True)
    x0, y0 = fwd.transform(lon0, lat0)
    k = max(size, 1.0)  # le terrain et l'écartement suivent la taille des machines
    N, half = int(900 * k / res), 450 * k
    tr = from_origin(x0 - half, y0 + half, res, res)
    tex = cv2.GaussianBlur(rng.normal(0, 60, (N, N)).astype(np.float32), (0, 0), 3)
    img = np.clip(np.array([70, 95, 85], np.float32) + tex[..., None], 0, 255)
    truth, base = [], Turbine(yaw=0, hub_h=80 * size, radius=45 * size, view=view, sun=(150, 45), nacelle=(11 * size, 3.8 * size, 4 * size))
    for i in range(n):
        x, y, yaw = x0 + 300 * k * (i % 3 - 1), y0 + 300 * k * (1 - i // 3), float(rng.uniform(0, 360))
        t = dataclasses.replace(base, yaw=yaw, phase=float(rng.uniform(0, 120)))
        c, r, h = int((x - x0 + half) / res), int((y0 + half - y) / res), int(280 * k / res / 2)
        sh, pre, al = _layers(t, 2 * h, res, (0, 0), dict(tower=190, bar=150, nacelle=170, hub=225, blade=235), (240, []), (-0.5, 0.87))
        s = np.s_[r - h:r + h, c - h:c + h]
        if i in odd:
            _, pre, al = _layers(dataclasses.replace(t, yaw=yaw + 180), 2 * h, res, (0, 0), dict(tower=190, bar=150, nacelle=170, hub=225, blade=235), (240, []))
        if i in hidden:
            pre, al = 0 * pre, 0 * al
        if i in bare:
            sh = 0 * sh
        img[s] = img[s] * (1 - 0.6 * sh[..., None]) * (1 - al[..., None]) + pre[..., None]
        lon, lat = fwd.transform(x, y, direction="INVERSE")
        truth.append((f"E{i}", lon, lat, (yaw - grid_to_true(fwd, lon, lat)) % 360))
    img = cv2.GaussianBlur(img, (0, 0), 0.6).transpose(2, 0, 1)
    if dtype == "uint16":
        img = img * 11 + 300
    img, dst = img.astype(dtype), f"EPSG:{epsg}"
    if crs != "utm":
        t2, w, h = calculate_default_transform(dst, crs, N, N, *rasterio.transform.array_bounds(N, N, tr))
        out = np.zeros((3, h, w), dtype)
        reproject(img, out, src_transform=tr, src_crs=dst, dst_transform=t2, dst_crs=crs, resampling=Resampling.cubic)
        img, tr, dst = out, t2, crs
    with rasterio.open(path, "w", driver="GTiff", width=img.shape[2], height=img.shape[1], count=3, dtype=dtype, crs=dst, transform=tr) as d:
        d.write(img)
    return truth


def selftest(engine=None):
    """Renvoie (réussi, détail). Quelques secondes ; aucun accès réseau."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "controle.tif"
        truth = make_scene(f)
        rows, rep = process_scene(f, [dict(id=i, lon=lo, lat=la) for i, lo, la, _ in truth], engine, SCENE)
    e = np.array([abs(diff(r["yaw_deg"], t[3])) if r["yaw_deg"] is not None else 180.0 for r, t in zip(rows, truth, strict=True)])
    shade = [abs(diff(r["shadow_yaw_deg"], t[3])) for r, t in zip(rows, truth, strict=True) if r["shadow_yaw_deg"] is not None]
    ok = bool(np.median(e) < 3 and (e < 10).sum() >= 8 and len(shade) >= 7 and np.median(shade) < 8)
    return ok, dict(version=rep.version, modeles=rep.models, machines=len(e), ecart_median_deg=round(float(np.median(e)), 2),
                    sous_10_deg=int((e < 10).sum()), ombres_lues=len(shade), secondes=rep.seconds)
