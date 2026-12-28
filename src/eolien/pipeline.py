"""Chaîne de production : scène géoréférencée + positions -> azimut de chaque éolienne.

Une scène = une prise de vue (une heure, un angle de visée). Sorties : GeoJSON, CSV et
rapport d'exécution. Les azimuts sont donnés par rapport au **nord vrai**.
"""
from __future__ import annotations

import csv
import io
import itertools
import json
import logging
import math
import time
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import cv2
import numpy as np

from . import __version__, shadow
from .engine import Engine, decode_yaw, stretch
from .fusion import Interval, blend, diff, resolve, wind_prior
from .lean import measure
from .metadata import read_metadata, unsure
from .sun import parse_time, shadow_shift, sun, utc
from .tables import number, read_table, read_text, tidy

log = logging.getLogger("eolien")
UNSURE = "résultats à vérifier"
HIDDEN = "sol invisible : nuage, brume, neige ou eau"
BLANK = "image blanche à cet endroit : bord que le fichier ne déclare pas, ou sol trop clair"
MIN_SUPPORT, MIN_LEAD = 0.35, 0.1  # inclinaison commune : part des machines qui la suivent, avance sur la rivale
GROUND = 1.1  # sinus de l'angle de visée au sol / au satellite, entre 450 et 770 km d'altitude : la Terre est ronde
SMALL = 80.0  # moyeu, en mètres : une machine annoncée plus haute n'est pas relue en gros plan
LOWEST, FAINT = 20.0, 0.6  # en gros plan : moyeu minimal, en mètres ; confiance au-dessus de laquelle la machine peut démentir son ombre
SAME = 10.0  # deux moyeux lus à moins de tant de mètres sont une seule machine ; deux vraies machines sont toujours plus loin
FAR = 40.0  # moyeu lu plus loin de sa position : signalé ; 0,8 % des lectures acceptées de l'examen mondial
MAX_OFFSET = 25.0  # écart de calage ordinaire entre une image et des positions relevées ailleurs, en mètres
FINE = 0.2  # image plus fine (m par pixel) : les machines sont lues par plus petits paquets, sinon la mémoire explose
FIELDS = ["id", "lon", "lat", "status", "yaw_deg", "half_width_90_deg", "p_front", "confidence", "presence", "yaw_image_deg",
          "sense_from_context", "site_direction_deg", "site_support", "deviation_deg", "wind_from_deg", "wind_speed_ms",
          "hub_east_m", "hub_north_m", "hub_offset_m",
          "machine_yaw_deg", "machine_confidence", "shadow_yaw_deg", "shadow_confidence", "shadow_deviation_deg", "shadow_presence", "hub_height_m",
          "read_from", "close_up", "acquired", "reasons"]


@dataclass
class Settings:
    bands: tuple = (1, 2, 3)  # rouge, vert, bleu ; une seule bande acceptée (panchromatique)
    half_m: float = 95.0  # demi-côté lu autour du moyeu attendu
    min_presence: float = 0.5  # présence jugée sûre
    low_presence: float = 0.2  # en dessous : pas d'éolienne ; entre les deux, il faut un angle très net
    clear_conf: float = 0.9
    min_conf: float = 0.7  # machine et ombre réunies
    min_conf_alone: float = 0.8  # machine seule, quand le soleil est inconnu ou l'ombre illisible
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
    wind_speed: float | None = None  # m/s
    use_context: bool = True
    acquired: str | None = None  # date et heure de prise de vue (UTC) : donne la position du soleil
    sun_azimuth: float | None = None  # ou directement, si le fournisseur la donne
    sun_elevation: float | None = None
    use_shadow: bool = True
    shadow_presence: float = 0.5
    shadow_gap: float = 30.0  # machine et ombre en désaccord au-delà : ``clear_conf`` exigé au lieu de ``min_conf``
    close_up: float = 1.0  # seconde lecture des machines refusées, cadrée d'autant plus serré, pour les petites ; 1 : jamais
    use_metadata: bool = True  # complète les réglages absents avec les fichiers livrés à côté de l'image

    def check(self):
        """Refuse les réglages impossibles, avant tout calcul."""
        for name, lo, hi in (("off_nadir", 0, 60), ("view_azimuth", -180, 360), ("hub_height", 10, 250), ("wind_from", 0, 360), ("wind_speed", 0, 80), ("close_up", 1, 10),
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


def complete(s, scene, lon, lat):
    """Complète les réglages absents avec les métadonnées de l'image. Renvoie (réglages, fichier lu, avertissements).

    Ce que l'utilisateur fournit l'emporte toujours. Heure et soleil annoncés doivent concorder : une heure locale prise pour
    de l'UTC déplacerait l'ombre attendue."""
    found, name = read_metadata(scene) if s.use_metadata else ({}, None)
    view, sky = ("off_nadir", "view_azimuth"), ("acquired", "sun_azimuth", "sun_elevation")
    new = {k: found[k] for g in (view, sky) if all(getattr(s, k) is None for k in g) for k in g if k in found}
    s, warn = replace(s, **new), []
    if s.use_metadata and name is None and s.sun_at(lon, lat) is None and (left := unsure(scene)):
        warn.append(f"fiche laissée de côté : {', '.join(left[:3])} ; elle décrit une autre image, ou plusieurs se contredisent. Gardez la bonne seule, au nom de l'image, ou donnez l'heure de prise (--acquired)")
    if s.acquired and s.sun_azimuth is not None and s.sun_elevation is not None:
        az, el = sun(parse_time(s.acquired), lon, lat)
        if el < 0 or abs(el - s.sun_elevation) > 3 or abs(diff(az, s.sun_azimuth)) * math.cos(math.radians(el)) > 3:
            warn.append(f"heure de prise et position du soleil incompatibles (calculé : azimut {az:.0f}°, hauteur {el:.0f}°) : position annoncée retenue")
    return s, name if new else None, warn


@dataclass
class Report:
    scene: str
    version: str = __version__
    models: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    metadata: str | None = None  # fichier du fournisseur qui a complété les réglages
    mast_lean_m: tuple | None = None  # décalage pied -> moyeu (est, nord) commun à la scène
    counts: dict = field(default_factory=dict)
    gsd_m: float = 0.0
    warnings: list = field(default_factory=list)
    seconds: float = 0.0
    turbines_per_second: float = 0.0


def read_positions(path):
    """CSV (colonnes id, lon, lat) ou GeoJSON de points, en WGS 84. ``hub_height`` (mètres) facultatif."""
    path = Path(path)
    if path.suffix.lower() in (".geojson", ".json"):
        rows = _points(path)
    else:
        names, rows = read_table(path)
        if not {"lon", "lat"} <= set(names):
            raise ValueError(f"{path} : colonnes lon et lat attendues, trouvé {names}")
    given = Counter(str(r["id"]) for _, r in rows if r.get("id") not in (None, ""))
    out, bare, free = [], len(rows) - sum(given.values()), (str(k) for k in itertools.count() if str(k) not in given)
    if bare:
        log.warning("%s : %s, les machines sont numérotées à partir de 0", path, "pas de colonne « id »" if bare == len(rows) else f"{bare} identifiants vides")
    if twice := [k for k, n in given.items() if n > 1]:
        log.warning("%s : %d identifiant(s) donnés à plusieurs machines (dont « %s ») : « eolien offsets » ne saura pas les distinguer", path, len(twice), twice[0])
    for line, r in rows:
        at, name = f"{path}, ligne {line}", r.get("id")
        p = dict(id=next(free) if name in (None, "") else str(name), lon=number(r.get("lon", ""), at), lat=number(r.get("lat", ""), at))
        h = number(r.get("hub_height") or 0, at)
        if h and not 10 <= h <= 250:
            raise ValueError(f"{path} : hub_height = {h} pour {p['id']}, valeur attendue entre 10 et 250")
        out.append(p | dict(hub_height=h) if h else p)
    return out


def _points(path):
    """Points d'un GeoJSON : [(rang, {id, lon, lat, hub_height})]. L'identifiant est celui des propriétés : l'autre n'est souvent qu'un numéro de ligne."""
    try:
        d = json.loads(read_text(path))
        some, rows = d["features"] if d.get("type") != "Feature" else [d], []
    except (json.JSONDecodeError, KeyError, AttributeError):
        raise ValueError(f"{path} : ce n'est pas un GeoJSON de points") from None
    for i, f in enumerate(some, 1):
        q, g = {tidy(k): v for k, v in (f.get("properties") or {}).items()}, f.get("geometry") or {}
        at = g.get("coordinates") or []
        if g.get("type") == "MultiPoint" and len(at) == 1:
            at = at[0]
        elif g.get("type") != "Point" or len(at) < 2:
            raise ValueError(f"{path}, objet {i} : un point est attendu, trouvé {g.get('type') or 'aucune position'}")
        rows.append((i, dict(id=q.get("id", f.get("id")), lon=at[0], lat=at[1], hub_height=q.get("hub_height"))))
    return rows


def utm_epsg(lon, lat):
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) % 60 + 1


def grid_to_true(to_grid, lon, lat):
    """Azimut (grille) du nord vrai : à soustraire d'un azimut lu sur la grille."""
    x0, y0 = to_grid.transform(lon, lat)
    x1, y1 = to_grid.transform(lon, lat + 1e-3)
    return math.degrees(math.atan2(x1 - x0, y1 - y0))


def expected_shift(s: Settings):
    """Décalage (est, nord) attendu du moyeu, en mètres : il penche à l'opposé du satellite.

    L'angle annoncé est mesuré au satellite ; vu du sol, il est un peu plus grand."""
    if s.off_nadir is None or s.view_azimuth is None:
        return 0.0, 0.0
    d = s.hub_height * math.tan(math.asin(min(GROUND * math.sin(math.radians(s.off_nadir)), 0.96)))
    a = math.radians(s.view_azimuth + 180)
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


def true_colours(src):
    """L'image telle quelle, ou, si ses pixels sont des numéros de couleur (palette), la même en rouge, vert et bleu."""
    from xml.sax.saxutils import escape

    import rasterio
    from rasterio.enums import ColorInterp
    if src.colorinterp[0] != ColorInterp.palette:
        return src
    band = """<VRTRasterBand dataType="Byte" band="{0}"><ColorInterp>{1}</ColorInterp><ComplexSource><SourceFilename relativeToVRT="0">{2}</SourceFilename><SourceBand>1</SourceBand>
              <ColorTableComponent>{0}</ColorTableComponent></ComplexSource></VRTRasterBand>"""
    return rasterio.open(f"""<VRTDataset rasterXSize="{src.width}" rasterYSize="{src.height}"><SRS>{escape(src.crs.to_wkt())}</SRS>
        <GeoTransform>{", ".join(map(repr, src.transform.to_gdal()))}</GeoTransform>{"".join(band.format(k, c, escape(src.name)) for k, c in ((1, "Red"), (2, "Green"), (3, "Blue")))}</VRTDataset>""")


class _Scene:
    """Scène ouverte et reprojetée en UTM : vignettes 8 bits BGR centrées où l'on veut."""

    def __init__(self, src, s):
        from pyproj import Transformer
        from rasterio.enums import Resampling
        from rasterio.vrt import WarpedVRT
        if src.crs is None:
            raise ValueError(f"{src.name} : image sans géoréférencement")
        src = true_colours(src)
        if tuple(s.bands) != Settings.bands and max(s.bands) > src.count:
            raise ValueError(f"{src.name} : bande {max(s.bands)} demandée, l'image en a {src.count}")
        crs = f"EPSG:{utm_epsg(*src.lnglat())}"
        self.to_grid = Transformer.from_crs(4326, crs, always_xy=True)
        self.v = WarpedVRT(src, crs=crs, resampling=Resampling.cubic)
        self.g, self.inv, self.whole = abs(self.v.res[0]), ~self.v.transform, None
        bands = [b for b in s.bands if b <= src.count] or [1]
        self.bands, self.lohi = bands if len(bands) == 3 else bands[:1], None
        self.empty = src.nodata is not None and src.nodata != 0  # valeur « pas de données » autre que zéro
        if src.dtypes[0] != "uint8":  # même étirement pour toute la scène
            k = max(1, int(max(src.width, src.height) / 2000))
            size = len(self.bands), max(1, src.height // k), max(1, src.width // k)
            o = src.read(self.bands, out_shape=size).astype(float)
            m = o[:, (o > 0).all(0) & (src.read_masks(self.bands, out_shape=size) > 0).all(0)]
            self.lohi = np.percentile(m, [0.5, 99.5], axis=1) if m.size else None

    def pixel(self, x, y):
        return self.inv.a * x + self.inv.b * y + self.inv.c, self.inv.d * x + self.inv.e * y + self.inv.f

    def inside(self, x, y):
        c, r = self.pixel(x, y)
        return 0 <= c < self.v.width and 0 <= r < self.v.height

    def read(self, window=None):
        """Valeurs d'origine, zéro là où l'image n'a pas de données.

        Une zone vide de moins de 10 m reste telle quelle : c'est une pale blanche saturée, qui vaut 255 comme un bord d'image blanc."""
        im = self.v.read(self.bands, window=window)
        if im.dtype.kind == "f":
            im = np.nan_to_num(im, nan=0.0)
        if self.empty:
            hole = (self.v.read_masks(self.bands, window=window) == 0).all(0).astype(np.uint8)
            if hole.any():
                k = max(3, round(10 / self.g))
                im[:, cv2.morphologyEx(hole, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)) > 0] = 0
        return im

    def window(self, col, row, side):
        """Carré de ``side`` pixels, (bandes, side, side), valeurs d'origine ; des zéros hors de la scène."""
        from rasterio.windows import Window
        c, r = (np.clip([k, k + side], 0, n) for k, n in ((col, self.v.width), (row, self.v.height)))
        out = np.zeros((len(self.bands), side, side), self.v.dtypes[0])
        if c[1] > c[0] and r[1] > r[0]:
            part = self.whole[:, r[0]:r[1], c[0]:c[1]] if self.whole is not None else self.read(Window(c[0], r[0], c[1] - c[0], r[1] - r[0]))
            out[:, r[0] - row:r[1] - row, c[0] - col:c[1] - col] = part
        return out

    def load(self, area=math.inf, limit=3e8):
        """Lit toute la scène d'un coup si l'on doit de toute façon en lire ``area`` m² ou plus, et si elle tient dans ``limit`` octets."""
        n = self.v.width * self.v.height
        if n * self.g**2 <= area and n * len(self.bands) * np.dtype(self.v.dtypes[0]).itemsize <= limit:
            self.whole = self.read()

    def render(self, im):
        """Valeurs d'origine -> image 8 bits BVR."""
        im = stretch(im.transpose(1, 2, 0), self.lohi)
        return np.repeat(im, 3, 2) if im.shape[2] == 1 else im[..., ::-1]

    def chip(self, x, y, half_m):
        """Vignette de demi-côté ``half_m`` autour de (x, y) ; None s'il n'y a pas de données au centre."""
        half, (c, r) = int(math.ceil(half_m / self.g)), self.pixel(x, y)
        im = self.window(round(c) - half, round(r) - half, 2 * half)
        m = im[:, half - half // 3:half + half // 3, half - half // 3:half + half // 3]
        return None if (m.max(0) == 0).mean() > 0.2 else self.render(im)

    def within(self, x, y, centre, half_m):
        """Pixel (colonne, ligne) d'un point du terrain dans la vignette ``chip(*centre, half_m)``."""
        half, (c, r), (u, v) = int(math.ceil(half_m / self.g)), self.pixel(*centre), self.pixel(x, y)
        return u - round(c) + half - 0.5, v - round(r) + half - 0.5

    def metres(self, p, n):
        """Pixel ``p`` d'une vignette de ``n`` pixels -> (est, nord) en mètres depuis son centre."""
        return float((p[0] - n / 2 + 0.5) * self.g), float(-(p[1] - n / 2 + 0.5) * self.g)


def view_shift(sc, engine, XY, given=None, n_max=12):
    """Décalage commun pied -> moyeu (est, nord), en mètres. Renvoie (décalage, avertissement).

    L'angle annoncé (``given``) n'est qu'une indication : les fournisseurs donnent tantôt l'azimut du satellite vu du sol,
    tantôt l'inverse. On cherche les moyeux de quelques machines tout autour de leur pied, et l'image tranche."""
    e = np.zeros(2) if given is None else np.array(given, float)
    d = float(np.hypot(*e))
    if given is not None and d < 12:
        return tuple(e), None
    unknown = None if given is not None else "angle de visée inconnu, et l'inclinaison des mâts n'a pas pu être mesurée : au-delà de 25° d'obliquité, des moyeux seront manqués"
    pick = [XY[i] for i in np.unique(np.linspace(0, len(XY) - 1, n_max).astype(int))] if len(XY) else []
    chips = [c for c in (sc.chip(x, y, 130) for x, y in pick) if c is not None]
    if not chips or given is not None and len(chips) < 3:  # une ou deux machines ne suffisent pas à démentir l'angle annoncé
        return tuple(e), unknown
    m, votes, top, rival = measure(engine, chips, sc.g)
    if top - rival < MIN_LEAD or not (votes >= 1.5 and top >= MIN_SUPPORT or len(chips) < 3 and top >= 0.5):
        return tuple(e), unknown
    m = np.asarray(m, float)
    if given is None:
        return tuple(m.tolist()), None
    # l'inclinaison mesurée s'explique-t-elle par une autre hauteur de moyeu, à un écart de calage près ?
    k = float(np.clip(m @ e / d**2, 0.3, 1.8))
    off, far = float(np.hypot(*(m - k * e))), float(np.hypot(*m))
    if off > MAX_OFFSET:
        if np.hypot(*(m + e)) <= max(12.0, 0.6 * d):
            return tuple(m.tolist()), "azimut de visée inversé de 180° : les moyeux penchent du côté opposé ; sens de l'image retenu"
        return tuple(m.tolist()), (
            f"angle de visée incohérent avec l'image : moyeux décalés de {far:.0f} m vers {math.degrees(math.atan2(*m)) % 360:.0f}°, "
            f"attendu {d:.0f} m vers {math.degrees(math.atan2(*e)) % 360:.0f}° ; {UNSURE}")
    if off > 12:
        return tuple(m.tolist()), f"positions et image décalées d'environ {off:.0f} m ; décalage mesuré retenu"
    if d > 20 and abs(far / d - 1) > 0.3:  # bonne direction : c'est la hauteur qui est fausse
        return tuple(m.tolist()), f"moyeux {far / d:.1f} fois plus loin du pied que prévu : hauteur de moyeu à préciser ; décalage mesuré retenu"
    return tuple(m.tolist()), None


def process_scene(scene, positions, engine: Engine | None = None, s: Settings | None = None, chunk=64):
    """Traite une scène. Renvoie (liste de résultats, Report)."""
    import rasterio

    t0, s, engine = time.time(), s or Settings(), engine or Engine()
    s.check()
    interval, small = _intervals(engine.meta)
    rep = Report(str(scene), models=engine.version(), settings=asdict(s))
    rows = [dict.fromkeys(FIELDS) | dict(id=p["id"], lon=p["lon"], lat=p["lat"], reasons="") for p in positions]
    for r, bad in zip(rows, check_positions(positions), strict=True):
        if bad:
            r.update(status="invalid", reasons=bad)
    twice = sorted(k for k, n in Counter(p["id"] for p in positions).items() if n > 1)
    if twice:
        rep.warnings.append(f"identifiants portés par plusieurs positions : {', '.join(twice[:5])}{'...' if len(twice) > 5 else ''} ; résultats impossibles à distinguer")
    if s.wind_from is not None and (s.wind_speed or 0) < 3:
        rep.warnings.append("vent inférieur à 3 m/s ou vitesse absente : direction du vent ignorée")
    with rasterio.open(scene) as src:
        sc = _Scene(src, s)
        rep.gsd_m = round(sc.g, 3)
        s, rep.metadata, warned = complete(s, scene, *src.lnglat())
        s.check()
        rep.settings = asdict(s)
        rep.warnings += warned
        todo = _place(rows, sc, rep)
        sc.load(2e5 * len(todo))  # vignettes de la machine et de son ombre, cinq de 200 m de côté environ
        shift, warn = view_shift(sc, engine, [q[1:] for q in todo], None if s.off_nadir is None or s.view_azimuth is None else expected_shift(s))
        rep.mast_lean_m = tuple(round(v, 1) for v in shift)
        if warn:
            rep.warnings.append(warn)
        chunk = min(chunk, max(4, int(chunk * (sc.g / FINE) ** 2)))
        shadows = s.use_shadow and "shadow_yaw" in engine.s and s.sun_at(0, 0) is not None
        if s.use_shadow:
            rep.warnings += filter(None, [unusable_sun(s.sun_at(*src.lnglat()) if shadows else None)])
        heights = {i: p["hub_height"] for i, p in enumerate(positions) if p.get("hub_height")}
        probs: dict[int, np.ndarray] = {}
        for a in range(0, len(todo), chunk):
            probs |= _look(rows, sc, engine, s, shift, todo[a:a + chunk], heights if shadows else None)
        if probs:
            doubt = ["résolution insuffisante"] if sc.g > s.max_gsd else []
            blind = _no_shadows([rows[i] for i in probs], s)
            if blind:
                rep.warnings.append("machines nettes mais ombres introuvables : heure de prise à vérifier (UTC ?), ou sol qui les cache (neige, forêt) ; lecture sur les machines seules")
        first = {i: dict(rows[i]) for i in probs}
        if probs:
            _finish(rows, list(probs), np.array(list(probs.values())), interval, s, sc.to_grid, doubt, blind, UNSURE in (warn or ""))
        if s.close_up > 1:
            if shadows and sc.g * s.close_up <= s.max_gsd:
                _second_look(rows, first, probs, sc, engine, s, todo, shift, warn, heights, small, chunk)
            else:
                rep.warnings.append("gros plan demandé, mais sans effet : " + (f"image trop grossière ({sc.g:.2f} m par pixel, {s.max_gsd / s.close_up:.2f} au plus)" if shadows else "il ne sert qu'avec l'ombre, donc avec l'heure de prise"))
        rep.warnings += _far(rows, shift) + _twins(rows, todo) + _unproven(rows, shift, len(todo), s)
        sc.v.close()
    rep.warnings += _veiled(rows)
    for r in rows:
        r["acquired"] = utc(s.acquired)
        rep.counts[r["status"]] = rep.counts.get(r["status"], 0) + 1
    rep.seconds = round(time.time() - t0, 3)
    rep.turbines_per_second = round(len(rows) / max(rep.seconds, 1e-9), 1)
    for w in rep.warnings:
        log.warning("%s : %s", scene, w)
    log.info("%s : %s en %.1f s", scene, rep.counts, rep.seconds)
    return rows, rep


def unusable_sun(pos):
    """Avertissement si l'ombre ne peut pas être lue avec ce soleil (azimut, hauteur, ou None s'il est inconnu) ; sinon None."""
    if pos is None:
        return ("position du soleil inconnue (date et heure absentes) : l'ombre n'est pas lue, moins de lectures acceptées ; "
                "les petites machines (pales de moins de 18 m environ) peuvent être acceptées à l'envers")
    if pos[1] <= 0:
        return "heure de prise impossible : le soleil est couché à cet endroit ; vérifiez la date et l'heure (UTC). L'ombre n'est pas lue, les machines ne sont pas contrôlées par elle"
    if not shadow.SUN_RANGE[0] <= pos[1] <= shadow.SUN_RANGE[1]:
        return f"soleil à {pos[1]:.0f}° de hauteur, hors de {shadow.SUN_RANGE[0]}-{shadow.SUN_RANGE[1]}° : l'ombre n'est pas lue, moins de lectures acceptées"
    return None


def _intervals(meta):
    """Largeurs d'intervalle, d'abord pour la lecture ordinaire, puis pour le gros plan. Clé : une seule lecture porte-t-elle le résultat ?"""
    alone, both, small = (Interval(m["conf_edges"], m["half_width_90"]) for m in (meta, meta.get("with_shadow", meta), meta.get("close_up", meta)))
    return {True: alone, False: both}, {True: small, False: small}


def _far(rows, shift):
    """Écart entre le moyeu lu et celui que la position annonce. Très grand, la machine lue est peut-être une autre : signalé, sans changer le statut."""
    n = 0
    for r in rows:
        if r["hub_east_m"] is None or r["yaw_deg"] is None:
            continue
        r["hub_offset_m"] = d = math.hypot(r["hub_east_m"] - shift[0], r["hub_north_m"] - shift[1])
        if d > FAR:
            r["reasons"], n = " ; ".join(filter(None, [r["reasons"], f"machine lue à {d:.0f} m de sa position"])), n + 1
    return [f"machines lues à plus de {FAR:.0f} m de leur position : {n} ; position périmée ou mal relevée ? La machine lue est peut-être une autre"] if n else []


def _unproven(rows, shift, n, s):
    """Une ou deux machines ne permettent pas de contrôler l'angle de visée annoncé. S'il est faux, elles sont cherchées au mauvais endroit : c'est dit quand l'une manque."""
    lost = [r["id"] for r in rows if r["status"] == "no_turbine"]
    if not lost or n > 2 or s.off_nadir is None or s.view_azimuth is None or math.hypot(*shift) < MAX_OFFSET:
        return []
    return [f"aucune machine vue pour {', '.join(lost)}, cherchée à {math.hypot(*shift):.0f} m du pied d'après l'angle de visée annoncé, invérifiable avec si peu de machines : essayez l'azimut opposé (--view-azimuth {(s.view_azimuth + 180) % 360:.0f}), ou --no-metadata"]


def _owners(rows, spots):
    """{position: celle à qui revient son moyeu}. Si deux positions mènent au même moyeu, la plus proche le garde ; la première, tant que la distance n'est pas calculée.
    Sans moyeu connu, la position en tient lieu. ``spots`` : (ligne, x, y)."""
    kept, out = [], {}
    for _, i, x, y in sorted((rows[i]["hub_offset_m"] or 0.0, i, x + (rows[i]["hub_east_m"] or 0.0), y + (rows[i]["hub_north_m"] or 0.0)) for i, x, y in spots):
        out[i] = next((k for k, u, v in kept if math.hypot(x - u, y - v) < SAME), i)
        if out[i] == i:
            kept.append((i, x, y))
    return out


def _twins(rows, todo):
    """Une machine ne compte qu'une fois : la position qui n'est pas la plus proche du moyeu part en vérification. Renvoie les avertissements."""
    owner = _owners(rows, [q for q in todo if rows[q[0]]["status"] in ("ok", "review") and rows[q[0]]["yaw_deg"] is not None])
    double = [i for i, k in owner.items() if k != i]
    for i in double:
        rows[i].update(status="review", reasons=" ; ".join(filter(None, [f"même machine que {rows[owner[i]]['id']}", rows[i]["reasons"]])))
    n = len(double)
    return [f"positions qui mènent à une machine déjà attribuée à une autre : {n} ; doublon dans la liste, ou machine démontée ?"] if n else []


def hidden(im, gsd, half_m=45.0):
    """Le sol est-il caché, au milieu de cette vignette 8 bits ? Un nuage est clair, gris, et sans aucun détail de quelques mètres.

    Neige fraîche, brume épaisse et eau claire répondent oui aussi : on n'y conclut pas davantage à l'absence d'une machine.
    Règle fixée à la main ; ``docs/exploitation.md`` donne ce qu'elle vaut sur de vraies images."""
    n, h = im.shape[0], max(8, round(half_m / gsd))
    f = im[max(0, n // 2 - h):n // 2 + h, max(0, n // 2 - h):n // 2 + h].astype(np.float32)
    y, b = f.mean(2), cv2.GaussianBlur(f, (0, 0), 2 / gsd)
    detail = np.abs(cv2.GaussianBlur(y, (0, 0), 1 / gsd) - cv2.GaussianBlur(y, (0, 0), 4 / gsd))
    return bool(np.median(y) > 90 and np.median(b.max(2) - b.min(2)) < 25 and np.percentile(detail, 90) < 6)


def blank(im, gsd):
    """Du blanc pur et uni, sur 10 m et plus, couvre-t-il un cinquième du milieu de cette vignette ? Même mesure que l'absence de données dans ``_Scene.chip``.

    C'est un bord d'image que le fichier ne déclare pas, ou un sol saturé : une machine blanche ne s'y verrait pas."""
    n, k = im.shape[0], max(3, round(10 / gsd))
    white = (im[n // 2 - n // 6:n // 2 + n // 6, n // 2 - n // 6:n // 2 + n // 6].min(2) >= 250).astype(np.uint8)
    return bool(cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)).mean() > 0.2)


def _veiled(rows):
    """Combien de positions au sol caché, et par quoi."""
    n = {why: sum(r["reasons"] == why for r in rows) for why in (HIDDEN, BLANK)}
    return [f"{why}, sur {k} position{'s' * (k > 1)} : une machine peut s'y trouver" for why, k in n.items() if k]


def veil(im, gsd):
    """Ce qui empêche de dire que cet endroit est vide, ou None."""
    return HIDDEN if hidden(im, gsd) else BLANK if blank(im, gsd) else None


def _look(rows, sc, engine, s, shift, part, heights, zoom=1.0):
    """Lit un paquet de machines, et leur ombre si ``heights`` est donné. Renvoie {ligne: probabilités d'azimut} pour celles que l'on voit."""
    read, veiled = _read(rows, sc, engine, s, shift, part, zoom)
    shade = _read_shadow(rows, sc, engine, s, [q for q in part if q[0] in read], heights, zoom) if heights is not None else {}
    out = {}
    for i, p in read.items():
        if rows[i]["presence"] >= s.low_presence or i in shade:
            out[i] = _merge(rows[i], p, shade.get(i))
        elif i in veiled:
            rows[i]["status"], rows[i]["reasons"] = "review", veiled[i]
        else:
            rows[i]["status"], rows[i]["reasons"] = "no_turbine", "aucune éolienne visible"
    return out


def _second_look(rows, first, probs, sc, engine, s, todo, shift, warn, heights, interval, chunk):
    """Relit en gros plan les machines refusées : trop petites, les réseaux les voyaient mal. Aucune lecture acceptée n'est modifiée.

    Une machine n'est repêchée que si elle passe toutes les règles d'acceptation, plus celles de ``_rescued``.
    ``first``, ``probs`` : premières lectures, avant contexte ; celles qui sont acceptées servent encore de voisines."""
    small = s.hub_height / s.close_up
    again = [q for q in todo if rows[q[0]]["status"] in ("review", "no_turbine") and rows[q[0]]["reasons"] != HIDDEN and heights.get(q[0], 0) <= SMALL]
    if not again:
        return
    near = replace(s, hub_height=small)
    if s.off_nadir is not None and s.view_azimuth is not None:  # moyeu plus bas : il penche moins loin du pied
        shift, warn = view_shift(sc, engine, [q[1:] for q in todo], expected_shift(near))
    new = {i: dict(first.get(i, rows[i])) for i in range(len(rows))}
    for q in again:
        new[q[0]] = dict.fromkeys(FIELDS) | {k: rows[q[0]][k] for k in ("id", "lon", "lat")} | dict(reasons="")
    seen = {i: p for i, p in probs.items() if rows[i]["status"] == "ok"}
    for a in range(0, len(again), chunk):
        seen |= _look(new, sc, engine, near, shift, again[a:a + chunk], heights, s.close_up)
    if seen:
        _finish(new, list(seen), np.array(list(seen.values())), interval, near, sc.to_grid, [], False, UNSURE in (warn or ""))
    for i, _, _ in again:
        if _rescued(new[i], s):
            rows[i].update(new[i], close_up=True)


def _rescued(r, s):
    """Une seconde chance se mérite : ombre trouvée, à une hauteur d'éolienne, et résultat très net. Machine et ombre peuvent différer,
    mais seulement si la machine est peu lisible, comme le sont les petits mâts en treillis dont l'ombre, elle, est nette."""
    return (r["status"] == "ok" and r["shadow_yaw_deg"] is not None and r["hub_height_m"] >= LOWEST and r["confidence"] >= s.clear_conf
            and not (_apart(r, s) and r["machine_confidence"] >= FAINT))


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


def _read(rows, sc, engine, s, shift, todo, zoom=1.0):
    """Lit un paquet de machines : présence et moyeu dans ``rows``. Renvoie ({ligne: probabilités d'azimut}, {ligne: ce qui cache le sol})."""
    idx, ims = [], []
    for i, x, y in todo:
        im = sc.chip(x + shift[0], y + shift[1], s.half_m)  # centrée sur le moyeu attendu
        if im is None:
            rows[i]["status"], rows[i]["reasons"] = "outside", "pas de données à cet endroit"
        else:
            idx.append(i)
            ims.append(im)
    if not ims:
        return {}, {}
    q, out = engine.predict(ims, sc.g * zoom), {}
    for i, h, pres, p in zip(idx, q["hub"], q["presence"], q["probs"], strict=True):
        r, (de, dn) = rows[i], sc.metres(h, ims[0].shape[0])
        r["presence"], r["hub_east_m"], r["hub_north_m"] = float(pres), shift[0] + de, shift[1] + dn
        out[i] = p
    return out, {i: why for i, im in zip(idx, ims, strict=True) if rows[i]["presence"] < s.low_presence and (why := veil(im, sc.g))}


def _read_shadow(rows, sc, engine, s, todo, heights, zoom=1.0):
    """Lit l'ombre des machines de ``todo``. Renvoie {ligne: probabilités d'azimut} pour celles dont l'ombre est trouvée."""
    at = {}
    for i, x, y in todo:
        north, pos = grid_to_true(sc.to_grid, rows[i]["lon"], rows[i]["lat"]), s.sun_at(rows[i]["lon"], rows[i]["lat"])
        if pos is not None and shadow.SUN_RANGE[0] <= pos[1] <= shadow.SUN_RANGE[1]:
            at[i] = x, y, pos[0] + north, pos[1], north

    def make(i, h):
        x, y, az, el, _ = at[i]
        (e, n), half = shadow_shift(az, el, h), shadow.reach(el, h, zoom)
        im = sc.chip(x + e, y + n, half)
        if im is None:
            return None
        v = shadow.view(sc.g, sc.within(x, y, (x + e, y + n), half), az, el, h, zoom)
        return v, v.warp(im)

    # les autres hauteurs ne sont essayées que là où l'on voit une machine : inutile de fouiller les lieux vides
    presence, found = shadow.read(engine, make, {i: heights.get(i) or s.hub_height for i in at}, s.shadow_presence,
                                  {i for i in at if rows[i]["presence"] >= s.low_presence})
    for i, p in presence.items():
        rows[i]["shadow_presence"] = p
    for i, q in found.items():
        rows[i].update(shadow_yaw_deg=(q["yaw"] - at[i][4]) % 360, shadow_confidence=q["conf"], hub_height_m=q["height"])
    return {i: q["probs"] for i, q in found.items()}


def _merge(r, p, q):
    """Réunit les deux lectures d'une machine, chacune à hauteur de sa netteté et de sa présence. ``q`` vaut None sans ombre."""
    yaw, conf = decode_yaw(p[None])
    r.update(machine_yaw_deg=float(yaw[0]), machine_confidence=float(conf[0]), read_from="machine", close_up=False)
    if q is None:
        return p
    seen = r["presence"] >= 0.5
    r["read_from"] = "machine+ombre" if seen else "ombre"
    return blend(p[None], q[None], [credit(conf[0]) * r["presence"]], [credit(r["shadow_confidence"]) * r["shadow_presence"]])[0]


def credit(conf):
    """Crédit d'une lecture selon sa netteté ; jamais entier, pour qu'une lecture très sûre d'elle puisse être démentie."""
    return min(math.sqrt(max(conf, 0.0)), 0.98)


def _no_shadows(rows, s):
    """L'ombre manque-t-elle à presque toute la scène ? C'est alors l'heure ou le sol qui est en cause, pas les machines.

    Trois machines nettes au moins : une fausse machine isolée, elle, doit rester suspecte."""
    sharp = [r for r in rows if r["shadow_presence"] is not None and r["presence"] >= 0.9 and r["machine_confidence"] >= s.min_conf_alone]
    return len(sharp) >= 3 and sum(r["shadow_yaw_deg"] is not None for r in sharp) <= len(sharp) / 3


def _finish(rows, keep, P, interval, s, to_grid, doubt, blind=False, tilted=False):
    """Contexte, nord vrai, intervalles et contrôle qualité. ``doubt`` : motifs qui valent pour toute la scène ; ``tilted`` : les mâts
    ne penchent pas comme annoncé, chaque machine doit alors être confirmée par son ombre.

    ``interval`` : largeurs d'intervalle quand une seule lecture porte le résultat (vrai), ou quand machine et ombre concordent (faux)."""
    yaw, conf = decode_yaw(P)
    north = np.array([grid_to_true(to_grid, rows[i]["lon"], rows[i]["lat"]) for i in keep])
    wind = None
    if s.wind_from is not None:
        wind = wind_prior(s.wind_from + north.mean(), s.wind_speed or 0.0)
    lab = group_sites([rows[i]["lon"] for i in keep], [rows[i]["lat"] for i in keep], s.site_radius_km)
    owner = _owners(rows, [(i, *to_grid.transform(rows[i]["lon"], rows[i]["lat"])) for i in keep])
    who = np.array([owner[i] for i in keep])
    for g in np.unique(lab):
        j = np.where(lab == g)[0]
        c = resolve(P[j], yaw[j], wind, who=who[j])
        for a, k in enumerate(j):
            r, turned = rows[keep[k]], bool(c["turned"][a]) and s.use_context
            grid = c["yaw"][a] if turned else yaw[k]
            true, img = (grid - north[k]) % 360, (yaw[k] - north[k]) % 360
            site, sup = (c["consensus"][a] - north[k]) % 360, float(c["support"][a])
            known = np.isfinite(site) and sup >= 0.6
            dev = float(diff(true, site)) if known else None
            r.update(yaw_deg=float(true), yaw_image_deg=float(img), confidence=float(conf[k]), machine_yaw_deg=(r["machine_yaw_deg"] - north[k]) % 360,
                     p_front=float(c["p_sense"][a] if s.use_context else c["share"][a]),
                     sense_from_context=turned, site_direction_deg=float(site) if known else None, site_support=sup, deviation_deg=dev,
                     shadow_deviation_deg=None if r["shadow_yaw_deg"] is None else float(diff(true, r["shadow_yaw_deg"])),
                     wind_from_deg=s.wind_from, wind_speed_ms=s.wind_speed)
            r["half_width_90_deg"] = float(interval[r["read_from"] != "machine+ombre" or _apart(r, s)](conf[k]))
            why = doubt + _doubts(r, s, blind)
            if tilted and (r["read_from"] != "machine+ombre" or _apart(r, s)):
                why.append("angle de visée incohérent")
            r["status"] = "review" if why else "ok"
            if dev is not None and abs(dev) > max(s.deviation_alert, r["half_width_90_deg"]) and not why:
                why.append("écart au parc")  # information métier, ne dégrade pas le statut
            r["reasons"] = " ; ".join(why)


def _apart(r, s):
    """Machine et ombre donnent-elles deux orientations différentes ? L'une des deux est alors fausse, pas imprécise."""
    return r["shadow_yaw_deg"] is not None and abs(diff(r["machine_yaw_deg"], r["shadow_yaw_deg"])) > s.shadow_gap


def _doubts(r, s, blind=False):
    """Motifs qui envoient une lecture en vérification. Une ombre cherchée et introuvable en est un : tout mât au soleil en a une.
    ``blind`` : aucune ombre n'est lisible dans la scène, leur absence ne prouve rien."""
    why, conf, shade = [], r["confidence"], r["shadow_deviation_deg"]
    if conf < (s.min_conf_alone if shade is None else s.min_conf):
        why.append("angle peu lisible")
    if r["p_front"] < s.min_sense:
        why.append("avant/arrière incertain")
    if shade is None and r["shadow_presence"] is not None and not blind:
        why.append("aucune ombre de mât à l'endroit attendu")
    elif r["presence"] < s.low_presence:
        why.append("machine peu visible, ombre nette")
    elif shade is None and r["presence"] < s.min_presence and conf < s.clear_conf:
        why.append("présence incertaine")
    if _apart(r, s) and r["presence"] >= s.low_presence and conf < s.clear_conf:  # il faut que l'une l'emporte nettement
        why.append("contredit son ombre")
    if contradicts_site(r["deviation_deg"], r["site_support"], conf, s):
        why.append("contredit le parc")
    return why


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
