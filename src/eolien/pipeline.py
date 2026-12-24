"""Chaîne de production : scène géoréférencée + positions -> azimut de chaque éolienne.

Une scène = une prise de vue (une heure, un angle de visée). Sorties : GeoJSON, CSV et
rapport d'exécution. Les azimuts sont donnés par rapport au **nord vrai**.
"""
from __future__ import annotations

import csv
import json
import logging
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from . import __version__
from .engine import Engine, decode_yaw, stretch
from .fusion import Interval, diff, resolve, wind_prior

log = logging.getLogger("eolien")
FIELDS = ["id", "lon", "lat", "status", "yaw_deg", "half_width_90_deg", "p_front", "confidence", "presence", "yaw_image_deg",
          "sense_from_context", "site_direction_deg", "site_support", "deviation_deg", "wind_from_deg", "wind_speed_ms",
          "hub_east_m", "hub_north_m", "reasons"]


@dataclass
class Settings:
    bands: tuple = (1, 2, 3)  # rouge, vert, bleu ; une seule bande acceptée (panchromatique)
    half_m: float = 95.0  # demi-côté lu autour du moyeu attendu
    min_presence: float = 0.5  # présence jugée sûre
    low_presence: float = 0.2  # en dessous : pas d'éolienne ; entre les deux, il faut un angle très net
    clear_conf: float = 0.9
    min_conf: float = 0.6
    min_sense: float = 0.9
    max_gsd: float = 1.6  # au-delà, le modèle n'est plus fiable
    site_radius_km: float = 8.0
    deviation_alert: float = 15.0
    odd_deviation: float = 45.0  # lecture peu nette qui contredit un parc unanime : à vérifier
    odd_support: float = 0.8
    off_nadir: float | None = None  # degrés ; avec view_azimuth, aide à trouver le moyeu
    view_azimuth: float | None = None  # azimut du satellite vu du sol
    hub_height: float = 95.0
    wind_from: float | None = None
    wind_speed: float = 0.0
    use_context: bool = True


@dataclass
class Report:
    scene: str
    version: str = __version__
    models: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    gsd_m: float = 0.0
    seconds: float = 0.0
    turbines_per_second: float = 0.0


def read_positions(path):
    """CSV (colonnes id, lon, lat) ou GeoJSON de points, en WGS 84."""
    path = Path(path)
    if path.suffix.lower() in (".geojson", ".json"):
        out = []
        for i, f in enumerate(json.loads(path.read_text())["features"]):
            lon, lat = f["geometry"]["coordinates"][:2]
            out.append(dict(id=str(f.get("id", f.get("properties", {}).get("id", i))), lon=float(lon), lat=float(lat)))
        return out
    with open(path, newline="") as h:
        rows = list(csv.DictReader(h))
    if rows and not {"lon", "lat"} <= set(rows[0]):
        raise ValueError(f"{path} : colonnes lon et lat attendues, trouvé {list(rows[0])}")
    return [dict(id=str(r.get("id") or i), lon=float(r["lon"]), lat=float(r["lat"])) for i, r in enumerate(rows)]


def utm_epsg(lon, lat):
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) % 60 + 1


def grid_to_true(to_grid, lon, lat):
    """Azimut (grille) du nord vrai : à soustraire d'un azimut lu sur la grille."""
    x0, y0 = to_grid.transform(lon, lat)
    x1, y1 = to_grid.transform(lon, lat + 1e-3)
    return math.degrees(math.atan2(x1 - x0, y1 - y0))


def expected_shift(s: Settings):
    """Décalage (est, nord) attendu du moyeu, en mètres : il penche à l'opposé du satellite."""
    if s.off_nadir is None or s.view_azimuth is None:
        return 0.0, 0.0
    d, a = s.hub_height * math.tan(math.radians(s.off_nadir)), math.radians(s.view_azimuth + 180)
    return d * math.sin(a), d * math.cos(a)


def group_sites(lon, lat, radius_km):
    """Regroupe les machines par voisinage (composantes connexes à ``radius_km``)."""
    lon, lat = np.asarray(lon), np.asarray(lat)
    n, lab, cur = len(lon), np.full(len(lon), -1), 0
    kx = 111.32 * np.cos(np.radians(lat.mean())) if n else 1
    for i in range(n):
        if lab[i] >= 0:
            continue
        stack, lab[i] = [i], cur
        while stack:
            j = stack.pop()
            near = np.where((lab < 0) & (np.hypot((lon - lon[j]) * kx, (lat - lat[j]) * 111.32) <= radius_km))[0]
            lab[near] = cur
            stack.extend(near.tolist())
        cur += 1
    return lab


def process_scene(scene, positions, engine: Engine | None = None, s: Settings | None = None, chunk=64):
    """Traite une scène. Renvoie (liste de résultats, Report)."""
    import rasterio
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT
    from rasterio.windows import Window

    t0, s, engine = time.time(), s or Settings(), engine or Engine()
    interval = Interval(engine.meta["conf_edges"], engine.meta["half_width_90"])
    rep = Report(str(scene), models=engine.version(), settings=asdict(s))
    rows = [dict.fromkeys(FIELDS) | dict(id=p["id"], lon=p["lon"], lat=p["lat"], reasons="") for p in positions]
    probs, keep = [], []
    ex, ey = expected_shift(s)
    if s.off_nadir is None or s.view_azimuth is None:
        log.warning("%s : angle de visée inconnu ; au-delà de 25° d'obliquité, beaucoup de moyeux seront manqués", scene)
    with rasterio.open(scene) as src:
        if src.crs is None:
            raise ValueError(f"{scene} : image sans géoréférencement")
        lon0, lat0 = src.lnglat()
        crs = f"EPSG:{utm_epsg(lon0, lat0)}"
        to_grid = Transformer.from_crs(4326, crs, always_xy=True)
        with WarpedVRT(src, crs=crs, resampling=Resampling.cubic) as v:
            g = abs(v.res[0])
            rep.gsd_m = round(g, 3)
            bands = [b for b in s.bands if b <= src.count] or [1]
            if len(bands) < 3:
                bands = bands[:1]
            lohi = None
            if src.dtypes[0] != "uint8":  # même étirement pour toute la scène
                k = max(1, int(max(src.width, src.height) / 2000))
                o = src.read(bands, out_shape=(len(bands), src.height // k, src.width // k)).astype(float)
                m = o[:, (o > 0).all(0)]
                lohi = np.percentile(m, [0.5, 99.5], axis=1) if m.size else None
            too_coarse = g > s.max_gsd
            half = int(math.ceil(s.half_m / g))
            inv = ~v.transform

            def flush(buf):
                if not buf:
                    return
                idx, ims = [b[0] for b in buf], [b[1] for b in buf]
                q = engine.predict(ims, g)
                for i, h, q, p in zip(idx, q["hub"], q["presence"], q["probs"]):
                    r = rows[i]
                    r["presence"] = float(q)
                    r["hub_east_m"], r["hub_north_m"] = float(ex + (h[0] - half + 0.5) * g), float(ey - (h[1] - half + 0.5) * g)
                    if q < s.low_presence:
                        r["status"], r["reasons"] = "no_turbine", "aucune éolienne visible"
                    else:
                        probs.append(p)
                        keep.append(i)
                buf.clear()

            buf = []
            for i, r in enumerate(rows):
                x, y = to_grid.transform(r["lon"], r["lat"])
                col, row = inv.a * x + inv.b * y + inv.c, inv.d * x + inv.e * y + inv.f
                if not (0 <= col < v.width and 0 <= row < v.height):
                    r["status"], r["reasons"] = "outside", "hors de la scène"
                    continue
                w = Window(round(col + ex / g) - half, round(row - ey / g) - half, 2 * half, 2 * half)  # centrée sur le moyeu attendu
                im = v.read(bands, window=w, boundless=False) if (w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= v.width
                                                                  and w.row_off + w.height <= v.height) else _padded(v, bands, w)
                c = im[:, half - half // 3:half + half // 3, half - half // 3:half + half // 3]
                if (c.max(0) == 0).mean() > 0.2:
                    r["status"], r["reasons"] = "outside", "pas de données à cet endroit"
                    continue
                im = im.transpose(1, 2, 0)
                im = stretch(im, lohi)
                buf.append((i, np.repeat(im, 3, 2) if im.shape[2] == 1 else im[..., ::-1]))
                if len(buf) == chunk:
                    flush(buf)
            flush(buf)
    if keep:
        _finish(rows, keep, np.array(probs), interval, s, to_grid, too_coarse)
    for r in rows:
        rep.counts[r["status"]] = rep.counts.get(r["status"], 0) + 1
    rep.seconds = round(time.time() - t0, 3)
    rep.turbines_per_second = round(len(rows) / max(rep.seconds, 1e-9), 1)
    log.info("%s : %s en %.1f s", scene, rep.counts, rep.seconds)
    return rows, rep


def _padded(v, bands, w):
    """Lecture d'une fenêtre qui déborde de l'image : complète avec des zéros."""
    from rasterio.windows import Window
    out = np.zeros((len(bands), int(w.height), int(w.width)), v.dtypes[0])
    c0, r0 = max(0, int(w.col_off)), max(0, int(w.row_off))
    c1, r1 = min(v.width, int(w.col_off + w.width)), min(v.height, int(w.row_off + w.height))
    if c1 > c0 and r1 > r0:
        out[:, r0 - int(w.row_off):r1 - int(w.row_off), c0 - int(w.col_off):c1 - int(w.col_off)] = v.read(
            bands, window=Window(c0, r0, c1 - c0, r1 - r0))
    return out


def _finish(rows, keep, P, interval, s, to_grid, too_coarse):
    """Contexte, nord vrai, intervalles et contrôle qualité."""
    yaw, conf = decode_yaw(P)
    north = np.array([grid_to_true(to_grid, rows[i]["lon"], rows[i]["lat"]) for i in keep])
    wind = None
    if s.wind_from is not None:
        wind = wind_prior(s.wind_from + north.mean(), s.wind_speed)
    lab = group_sites([rows[i]["lon"] for i in keep], [rows[i]["lat"] for i in keep], s.site_radius_km)
    for g in np.unique(lab):
        j = np.where(lab == g)[0]
        c = resolve(P[j], yaw[j], wind)
        for a, k in enumerate(j):
            r, turned = rows[keep[k]], bool(c["turned"][a]) and s.use_context
            grid = c["yaw"][a] if turned else yaw[k]
            true, img = (grid - north[k]) % 360, (yaw[k] - north[k]) % 360
            site, sup = (c["consensus"][a] - north[k]) % 360, float(c["support"][a])
            known = np.isfinite(site) and sup >= 0.6
            dev = float(diff(true, site)) if known else None
            sense = float(c["p_sense"][a] if s.use_context else c["share"][a])
            why = []
            if conf[k] < s.min_conf:
                why.append("angle peu lisible")
            if sense < s.min_sense:
                why.append("avant/arrière incertain")
            if r["presence"] < s.min_presence and conf[k] < s.clear_conf:
                why.append("présence incertaine")
            if too_coarse:
                why.append("résolution insuffisante")
            if contradicts_site(dev, sup, conf[k], s):
                why.append("contredit le parc")
            r.update(status="review" if why else "ok", yaw_deg=float(true), yaw_image_deg=float(img), confidence=float(conf[k]),
                     half_width_90_deg=float(interval(conf[k])), p_front=sense, sense_from_context=turned,
                     site_direction_deg=float(site) if known else None, site_support=sup, deviation_deg=dev,
                     wind_from_deg=s.wind_from, wind_speed_ms=s.wind_speed if s.wind_from is not None else None)
            if dev is not None and abs(dev) > max(s.deviation_alert, r["half_width_90_deg"]) and not why:
                why.append("écart au parc")  # information métier, ne dégrade pas le statut
            r["reasons"] = " ; ".join(why)


def contradicts_site(dev, support, conf, s):
    """Lecture peu nette, très différente d'un parc unanime : à faire vérifier, sans toucher à l'angle.

    Une lecture nette reste acceptée : des machines arrêtées pointent parfois vraiment ailleurs."""
    return bool(dev is not None and abs(dev) > s.odd_deviation and support >= s.odd_support and conf < s.clear_conf)


def write(rows, rep, out):
    """Écrit ``<out>.geojson``, ``<out>.csv`` et ``<out>.report.json``."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def clean(v):
        return round(v, 7 if abs(v) > 1e3 else 6) if isinstance(v, float) else v

    rows = [{k: clean(v) for k, v in r.items()} for r in rows]
    feats = [dict(type="Feature", id=r["id"], geometry=dict(type="Point", coordinates=[r["lon"], r["lat"]]),
                  properties={k: v for k, v in r.items() if k not in ("lon", "lat")}) for r in rows]
    Path(f"{out}.geojson").write_text(json.dumps(dict(type="FeatureCollection", features=feats), ensure_ascii=False))
    with open(f"{out}.csv", "w", newline="") as h:
        w = csv.DictWriter(h, FIELDS)
        w.writeheader()
        w.writerows(rows)
    Path(f"{out}.report.json").write_text(json.dumps(asdict(rep), ensure_ascii=False, indent=1))
