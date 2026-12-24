"""Chaîne de production : scène géoréférencée + positions -> azimut de chaque éolienne.

Une scène = une prise de vue (une heure, un angle de visée). Sorties : GeoJSON, CSV et
rapport d'exécution. Les azimuts sont donnés par rapport au **nord vrai**.
"""
from __future__ import annotations

import csv
import io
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
from .sun import parse_time, shadow_shift, sun

log = logging.getLogger("eolien")
UNSURE = "résultats à vérifier"
FIELDS = ["id", "lon", "lat", "status", "yaw_deg", "half_width_90_deg", "p_front", "confidence", "presence", "yaw_image_deg",
          "sense_from_context", "site_direction_deg", "site_support", "deviation_deg", "wind_from_deg", "wind_speed_ms",
          "hub_east_m", "hub_north_m",
          "shadow_yaw_deg", "shadow_confidence", "shadow_deviation_deg", "reasons"]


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
    acquired: str | None = None  # date et heure de prise de vue (UTC) : donne la position du soleil
    sun_azimuth: float | None = None  # ou directement, si le fournisseur la donne
    sun_elevation: float | None = None
    use_shadow: bool = True
    shadow_presence: float = 0.5
    shadow_conf: float = 0.7
    shadow_gap: float = 30.0  # au-delà, l'ombre contredit la lecture

    def check(self):
        """Refuse les réglages impossibles, avant tout calcul."""
        for name, lo, hi in (("off_nadir", 0, 60), ("view_azimuth", -180, 360), ("hub_height", 10, 250), ("wind_from", 0, 360), ("wind_speed", 0, 80),
                             ("sun_azimuth", -180, 360), ("sun_elevation", 0, 90)):
            v = getattr(self, name)
            if v is not None and not lo <= v <= hi:
                raise ValueError(f"{name} = {v} : valeur attendue entre {lo} et {hi}")
        if self.acquired is not None:
            parse_time(self.acquired)

    def sun_at(self, lon, lat):
        """(azimut, hauteur) du soleil, ou None si rien ne permet de le savoir."""
        if self.sun_azimuth is not None and self.sun_elevation is not None:
            return self.sun_azimuth, self.sun_elevation
        return sun(parse_time(self.acquired), lon, lat) if self.acquired else None


@dataclass
class Report:
    scene: str
    version: str = __version__
    models: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    gsd_m: float = 0.0
    warnings: list = field(default_factory=list)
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


def check_positions(positions, min_gap_m=10.0):
    """Motif de rejet de chaque position (chaîne vide si elle est bonne).

    Un doublon compterait deux fois dans la direction du parc : la machine voterait pour elle-même."""
    out, seen = [], []
    for p in positions:
        lon, lat = p["lon"], p["lat"]
        if not (math.isfinite(lon) and math.isfinite(lat) and abs(lon) <= 180 and abs(lat) <= 90):
            out.append("position invalide")
            continue
        kx = 111320 * math.cos(math.radians(lat))
        twin = next((i for i, x, y in seen if abs(lat - y) * 111320 < min_gap_m and math.hypot((lon - x) * kx, (lat - y) * 111320) < min_gap_m), None)
        out.append("" if twin is None else f"doublon de {twin}")
        if twin is None:
            seen.append((p["id"], lon, lat))
    return out


class _Scene:
    """Scène ouverte et reprojetée en UTM : vignettes 8 bits BGR centrées où l'on veut."""

    def __init__(self, src, s):
        from pyproj import Transformer
        from rasterio.enums import Resampling
        from rasterio.vrt import WarpedVRT
        if src.crs is None:
            raise ValueError(f"{src.name} : image sans géoréférencement")
        crs = f"EPSG:{utm_epsg(*src.lnglat())}"
        self.to_grid = Transformer.from_crs(4326, crs, always_xy=True)
        self.v = WarpedVRT(src, crs=crs, resampling=Resampling.cubic)
        self.g, self.inv = abs(self.v.res[0]), ~self.v.transform
        bands = [b for b in s.bands if b <= src.count] or [1]
        self.bands, self.lohi = bands if len(bands) == 3 else bands[:1], None
        if src.dtypes[0] != "uint8":  # même étirement pour toute la scène
            k = max(1, int(max(src.width, src.height) / 2000))
            o = src.read(self.bands, out_shape=(len(self.bands), max(1, src.height // k), max(1, src.width // k))).astype(float)
            m = o[:, (o > 0).all(0)]
            self.lohi = np.percentile(m, [0.5, 99.5], axis=1) if m.size else None

    def pixel(self, x, y):
        return self.inv.a * x + self.inv.b * y + self.inv.c, self.inv.d * x + self.inv.e * y + self.inv.f

    def inside(self, x, y):
        c, r = self.pixel(x, y)
        return 0 <= c < self.v.width and 0 <= r < self.v.height

    def chip(self, x, y, half_m):
        """Vignette de demi-côté ``half_m`` autour de (x, y) ; None s'il n'y a pas de données au centre."""
        from rasterio.windows import Window
        half, (c, r) = int(math.ceil(half_m / self.g)), self.pixel(x, y)
        w = Window(round(c) - half, round(r) - half, 2 * half, 2 * half)
        full = w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= self.v.width and w.row_off + w.height <= self.v.height
        im = self.v.read(self.bands, window=w, boundless=False) if full else _padded(self.v, self.bands, w)
        m = im[:, half - half // 3:half + half // 3, half - half // 3:half + half // 3]
        if (m.max(0) == 0).mean() > 0.2:
            return None
        im = stretch(im.transpose(1, 2, 0), self.lohi)
        return np.repeat(im, 3, 2) if im.shape[2] == 1 else im[..., ::-1]

    def metres(self, p, n):
        """Pixel ``p`` d'une vignette de ``n`` pixels -> (est, nord) en mètres depuis son centre."""
        return float((p[0] - n / 2 + 0.5) * self.g), float(-(p[1] - n / 2 + 0.5) * self.g)


def check_view(sc, engine, XY, shift, n_max=12):
    """L'angle de visée fourni est-il celui de l'image ? Renvoie (décalage à utiliser, avertissement).

    Les fournisseurs donnent tantôt l'azimut du satellite vu du sol, tantôt l'inverse. On mesure sur
    quelques machines de quel côté le moyeu s'écarte du pied, et l'image tranche."""
    e = np.array(shift)
    d = float(np.hypot(*e))
    if d < 12 or len(XY) < 3:
        return shift, None
    pick = [XY[i] for i in np.unique(np.linspace(0, len(XY) - 1, n_max).astype(int))]
    chips = [c for c in (sc.chip(x, y, 66 + d) for x, y in pick) if c is not None]
    if len(chips) < 3:
        return shift, None
    n, best, off = chips[0].shape[0], np.zeros(len(chips)), np.zeros((len(chips), 2))
    for c in (np.zeros(2), e, -e):
        at = [(n / 2 - 0.5 + c[0] / sc.g, n / 2 - 0.5 - c[1] / sc.g)] * len(chips)
        xy, _, p = engine.locate(chips, sc.g, at, top=1)
        for i in np.where(p > best)[0]:
            best[i], off[i] = p[i], sc.metres(xy[i, 0], n)
    off = off[best >= 0.5]
    if len(off) < 3:
        return shift, None
    side = off @ e / d  # écart mesuré, compté du côté annoncé
    if (side < -0.35 * d).mean() >= 0.7:
        return (-shift[0], -shift[1]), "azimut de visée inversé de 180° : les moyeux penchent du côté opposé ; sens de l'image retenu"
    if (np.hypot(*(off - e).T) > max(12.0, 0.6 * d)).mean() >= 0.7:
        m = np.median(off, 0)
        far, agree = float(np.hypot(*m)), np.median(np.hypot(*(off - m).T)) < 10
        if agree and far >= 0.4 * d and m @ e >= 0.9 * far * d:  # bonne direction : c'est la hauteur qui est fausse
            return tuple(m.tolist()), f"moyeux {far / d:.1f} fois plus loin du pied que prévu : hauteur de moyeu à préciser ; décalage mesuré retenu"
        return (tuple(m.tolist()) if agree else shift), (
            f"angle de visée incohérent avec l'image : moyeux décalés de {far:.0f} m vers {math.degrees(math.atan2(*m)) % 360:.0f}°, "
            f"attendu {d:.0f} m vers {math.degrees(math.atan2(*e)) % 360:.0f}° ; {UNSURE}")
    return shift, None


def process_scene(scene, positions, engine: Engine | None = None, s: Settings | None = None, chunk=64):
    """Traite une scène. Renvoie (liste de résultats, Report)."""
    import rasterio

    t0, s, engine = time.time(), s or Settings(), engine or Engine()
    s.check()
    interval = Interval(engine.meta["conf_edges"], engine.meta["half_width_90"])
    rep = Report(str(scene), models=engine.version(), settings=asdict(s))
    rows = [dict.fromkeys(FIELDS) | dict(id=p["id"], lon=p["lon"], lat=p["lat"], reasons="") for p in positions]
    for r, bad in zip(rows, check_positions(positions), strict=True):
        if bad:
            r.update(status="invalid", reasons=bad)
    if s.off_nadir is None or s.view_azimuth is None:
        rep.warnings.append("angle de visée inconnu : au-delà de 25° d'obliquité, beaucoup de moyeux seront manqués")
    if s.wind_from is not None and s.wind_speed < 3:
        rep.warnings.append("vent inférieur à 3 m/s ou vitesse absente : direction du vent ignorée")
    with rasterio.open(scene) as src:
        sc = _Scene(src, s)
        rep.gsd_m = round(sc.g, 3)
        todo = _place(rows, sc, rep)
        shift, warn = check_view(sc, engine, [q[1:] for q in todo], expected_shift(s))
        if warn:
            rep.warnings.append(warn)
        shadows = s.use_shadow and "shadow_yaw" in engine.s and s.sun_at(0, 0) is not None
        if s.use_shadow and not shadows:
            rep.warnings.append("position du soleil inconnue (date et heure absentes) : pas de contrôle par l'ombre")
        probs: list[np.ndarray] = []
        keep: list[int] = []
        for a in range(0, len(todo), chunk):
            part = todo[a:a + chunk]
            read = _read(rows, sc, engine, s, shift, part)
            if shadows:
                _read_shadow(rows, sc, engine, s, [q for q in part if q[0] in read])
            for i, p in read.items():
                if rows[i]["presence"] >= s.low_presence or rows[i]["shadow_yaw_deg"] is not None:
                    probs.append(p)
                    keep.append(i)
                else:
                    rows[i]["status"], rows[i]["reasons"] = "no_turbine", "aucune éolienne visible"
        if keep:
            doubt = [w for w, on in (("résolution insuffisante", sc.g > s.max_gsd), ("angle de visée incohérent", UNSURE in (warn or ""))) if on]
            _finish(rows, keep, np.array(probs), interval, s, sc.to_grid, doubt)
        sc.v.close()
    for r in rows:
        rep.counts[r["status"]] = rep.counts.get(r["status"], 0) + 1
    rep.seconds = round(time.time() - t0, 3)
    rep.turbines_per_second = round(len(rows) / max(rep.seconds, 1e-9), 1)
    for w in rep.warnings:
        log.warning("%s : %s", scene, w)
    log.info("%s : %s en %.1f s", scene, rep.counts, rep.seconds)
    return rows, rep


def _place(rows: list[dict], sc, rep):
    """Situe les machines dans la scène : liste de (ligne, x, y) à lire."""
    todo = []
    for i, r in enumerate(rows):
        if r["status"] == "invalid":
            continue
        x, y = sc.to_grid.transform(r["lon"], r["lat"])
        if sc.inside(x, y):
            todo.append((i, x, y))
        else:
            r["status"], r["reasons"] = "outside", "hors de la scène"
    if rows and not todo:
        swapped = any(abs(r["lon"]) <= 90 and sc.inside(*sc.to_grid.transform(r["lat"], r["lon"])) for r in rows if r["status"] == "outside")
        rep.warnings.append("aucune position dans la scène" + (" : longitude et latitude semblent inversées" if swapped else ""))
    return todo


def _read(rows, sc, engine, s, shift, todo):
    """Lit un paquet de machines : présence et moyeu dans ``rows`` ; renvoie {ligne: probabilités d'azimut}."""
    idx, ims = [], []
    for i, x, y in todo:
        im = sc.chip(x + shift[0], y + shift[1], s.half_m)  # centrée sur le moyeu attendu
        if im is None:
            rows[i]["status"], rows[i]["reasons"] = "outside", "pas de données à cet endroit"
        else:
            idx.append(i)
            ims.append(im)
    if not ims:
        return {}
    q, out = engine.predict(ims, sc.g), {}
    for i, h, pres, p in zip(idx, q["hub"], q["presence"], q["probs"], strict=True):
        r, (de, dn) = rows[i], sc.metres(h, ims[0].shape[0])
        r["presence"], r["hub_east_m"], r["hub_north_m"] = float(pres), shift[0] + de, shift[1] + dn
        out[i] = p
    return out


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


def shadow_plausible(found, expected):
    """L'ombre trouvée (est, nord, depuis le pied) est-elle dans l'axe du soleil et à une distance crédible ?

    La pente et une hauteur de moyeu mal connue changent la distance, jamais la direction : le pied du
    mât est au sol. L'écart en travers ne vient que de la position fournie."""
    q, e = np.asarray(found, float), np.asarray(expected, float)
    d = np.hypot(*e)
    u = e / d
    along, across = float(q @ u), abs(float(q[0] * u[1] - q[1] * u[0]))
    return 0.4 * d <= along <= 2.2 * d and across <= 20


def _read_shadow(rows, sc, engine, s, todo):
    """Second avis, indépendant : l'azimut lu dans l'ombre au sol. Ne remplit rien si l'ombre est illisible."""
    idx, ims, want = [], [], []
    for i, x, y in todo:
        pos = s.sun_at(rows[i]["lon"], rows[i]["lat"])
        if pos is None or not 15 <= pos[1] <= 80:  # trop bas : ombre démesurée ; trop haut : cachée sous la machine
            continue
        north = grid_to_true(sc.to_grid, rows[i]["lon"], rows[i]["lat"])
        e = shadow_shift(pos[0] + north, pos[1], s.hub_height)
        im = sc.chip(x + e[0], y + e[1], s.half_m)
        if im is not None:
            idx.append(i)
            ims.append(im)
            want.append(e)
    if not ims:
        return
    q = engine.predict(ims, sc.g, kind="shadow_")
    for i, e, h, pres, yaw, conf in zip(idx, want, q["hub"], q["presence"], q["yaw"], q["conf"], strict=True):
        de, dn = sc.metres(h, ims[0].shape[0])
        if pres >= s.shadow_presence and conf >= s.shadow_conf and shadow_plausible((e[0] + de, e[1] + dn), e):
            north = grid_to_true(sc.to_grid, rows[i]["lon"], rows[i]["lat"])
            rows[i].update(shadow_yaw_deg=float((yaw - north) % 360), shadow_confidence=float(conf))


def _finish(rows, keep, P, interval, s, to_grid, doubt):
    """Contexte, nord vrai, intervalles et contrôle qualité. ``doubt`` : motifs qui valent pour toute la scène."""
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
            why = list(doubt)
            if conf[k] < s.min_conf:
                why.append("angle peu lisible")
            if sense < s.min_sense:
                why.append("avant/arrière incertain")
            if r["presence"] < s.low_presence:
                why.append("machine peu visible, ombre nette")
            elif r["presence"] < s.min_presence and conf[k] < s.clear_conf:
                why.append("présence incertaine")
            shade = None if r["shadow_yaw_deg"] is None else float(diff(true, r["shadow_yaw_deg"]))
            r["shadow_deviation_deg"] = shade
            if shade is not None and abs(shade) > s.shadow_gap:
                why.append("contredit son ombre")
            if contradicts_site(dev, sup, conf[k], s) and (shade is None or abs(shade) > s.shadow_gap):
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


def _replace(path, text):
    """Écriture atomique : un arrêt brutal ne laisse jamais un fichier à moitié écrit."""
    tmp = Path(f"{path}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def write(rows, rep, out):
    """Écrit ``<out>.geojson``, ``<out>.csv`` et, en dernier, ``<out>.report.json`` (sa présence prouve que la scène est finie)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def clean(v):  # JSON n'a pas de NaN : une valeur absente vaut null
        return (round(v, 6) if math.isfinite(v) else None) if isinstance(v, float) else v

    rows = [{k: clean(v) for k, v in r.items()} for r in rows]
    feats = [dict(type="Feature", id=r["id"], geometry=None if r["lon"] is None or r["lat"] is None else dict(type="Point", coordinates=[r["lon"], r["lat"]]),
                  properties={k: v for k, v in r.items() if k not in ("lon", "lat")}) for r in rows]
    _replace(f"{out}.geojson", json.dumps(dict(type="FeatureCollection", features=feats), ensure_ascii=False, allow_nan=False))
    h = io.StringIO(newline="")
    w = csv.DictWriter(h, FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    _replace(f"{out}.csv", h.getvalue())
    _replace(f"{out}.report.json", json.dumps(asdict(rep), ensure_ascii=False, indent=1))
