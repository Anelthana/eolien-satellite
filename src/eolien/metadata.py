"""Heure de prise de vue, soleil et angle de visée, lus dans les fichiers livrés avec l'image.

Formats reconnus : DIMAP V2 d'Airbus (SPOT 6-7, Pléiades, Pléiades Neo), XML et IMD de Vantor (ex-Maxar), JSON de Planet (SkySat),
fiches STAC. Le fichier est cherché à côté de l'image. L'azimut de visée n'a pas la même définition chez tous : il n'est qu'une
indication, que ``pipeline.view_shift`` confronte à l'image. Airbus donne le sens du balayage, pas la direction du satellite : voir ``_bearing``.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .sun import parse_time

KEYS = ("acquired", "sun_azimuth", "sun_elevation", "off_nadir", "view_azimuth")
LIMITS = {"sun_azimuth": (-180, 360), "sun_elevation": (0, 90), "off_nadir": (0, 60), "view_azimuth": (-180, 360)}
MAX_BYTES = 30_000_000
IMAGES = (".tif", ".tiff", ".jp2", ".ntf", ".nitf", ".img", ".vrt", ".pix")  # pas les aperçus .jpg livrés avec l'image
PLANET = re.compile(r"\d{8}_\d{6}_.+_metadata")  # fiche d'une prise de Planet : date, heure, satellite
TILE = re.compile(r"_r\d+c\d+(?=$|[-_])")  # morceau d'une livraison découpée : ..._R1C2.TIF
# nom du champ dans le fichier, par ordre de préférence
STAC = dict(acquired=["datetime", "acquired"], sun_azimuth=["view:sun_azimuth", "sun_azimuth"], sun_elevation=["view:sun_elevation", "sun_elevation"],
            off_nadir=["view:off_nadir", "view_angle"], view_azimuth=["view:azimuth", "satellite_azimuth"])
IMD = dict(acquired=["earliestAcqTime", "firstLineTime", "TLCTime"], sun_azimuth=["meanSunAz"], sun_elevation=["meanSunEl"],
           off_nadir=["meanOffNadirViewAngle"], view_azimuth=["meanSatAz"])
DIMAP = dict(acquired=["TIME"], sun_azimuth=["SUN_AZIMUTH"], sun_elevation=["SUN_ELEVATION"], off_nadir=["VIEWING_ANGLE"])


def _clean(d):
    """Ne garde que les valeurs plausibles."""
    out = {}
    for k in KEYS:
        v = d.get(k)
        if v is None:
            continue
        try:
            if k == "acquired":
                out[k] = parse_time(v).isoformat()
            else:
                v = abs(float(v)) if k == "off_nadir" else float(v)
                if math.isfinite(v) and LIMITS[k][0] <= v <= LIMITS[k][1]:
                    out[k] = v
        except ValueError:
            continue
    return out


def _tag(text, name):
    m = re.search(rf"<(?:\w+:)?{name}(?:\s[^>]*)?>\s*([^<]+?)\s*<", text)
    return m.group(1) if m else None


def _bearing(zone):
    """Direction du satellite vu du sol, d'après une fiche d'Airbus : sens du balayage (``AZIMUTH_ANGLE``, presque toujours 180°), corrigé des angles
    en travers et en long. Vérifié sur 44 prises SPOT 6-7 dont l'IGN publie aussi la direction : 2° d'écart médian, 4,4° au plus neuf fois sur dix."""
    try:
        scan, across, along = (float(_tag(zone, n)) for n in ("AZIMUTH_ANGLE", "INCIDENCE_ANGLE_ACROSS_TRACK", "INCIDENCE_ANGLE_ALONG_TRACK"))
    except (TypeError, ValueError):  # sans ces deux angles, on ne sait rien
        return None
    return (scan - math.degrees(math.atan2(math.tan(math.radians(across)), math.tan(math.radians(along))))) % 360


def _xml(text):
    if "<Dimap_Document" in text:
        # valeurs au centre de l'image ; la date de la bande source, à défaut
        blocks = re.findall(r"<Located_Geometric_Values>.*?</Located_Geometric_Values>", text, re.S)
        zone = next((b for b in blocks if (_tag(b, "LOCATION_TYPE") or "").lower() == "center"), blocks[0] if blocks else "")
        d = {k: next((v for n in names if (v := _tag(zone, n))), None) for k, names in DIMAP.items()}
        d["view_azimuth"] = _bearing(zone)
        day, hour = _tag(text, "IMAGING_DATE"), _tag(text, "IMAGING_TIME")
        if not d["acquired"] and day and hour:
            d["acquired"] = f"{day}T{hour}"
        return d
    return {k: next((v for n in names if (v := _tag(text, n.upper()))), None) for k, names in IMD.items()}


def _imd(text):
    def get(name):
        m = re.search(rf"\b{name}\s*=\s*\"?([^;\"\n]+)", text)
        return m.group(1).strip() if m else None
    return {k: next((v for n in names if (v := get(n))), None) for k, names in IMD.items()}


def _json(text):
    d = json.loads(text)
    d = d.get("properties", d) if isinstance(d, dict) else {}
    return {k: next((d[n] for n in names if d.get(n) is not None), None) for k, names in STAC.items()} if isinstance(d, dict) else {}


def parse(path):
    """Lit un fichier de métadonnées ; dictionnaire vide s'il n'est pas reconnu."""
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        return {}
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        d = {".xml": _xml, ".imd": _imd, ".json": _json}[path.suffix.lower()](text)
    except (KeyError, json.JSONDecodeError):
        return {}
    return _clean(d)


def sheets(scene):
    """Tous les fichiers du dossier de l'image qui ont l'air d'une fiche."""
    p = Path(scene)
    near = sorted(p.parent.iterdir()) if p.parent.is_dir() else []
    return [f for f in near if f.is_file() and f.suffix.lower() in (".xml", ".imd", ".json") and not f.name.lower().endswith(".aux.xml")]


def candidates(scene):
    """Fichiers de métadonnées plausibles, du plus sûr au moins sûr. Une liste par niveau de sûreté.

    Une fiche qui porte un autre nom que l'image n'est retenue que si cette image est seule dans son dossier : sinon, elle peut décrire
    une autre prise, et l'heure, le soleil et la visée seraient faux."""
    p, near = Path(scene), sheets(scene)
    if not near:
        return []
    stem = p.stem.lower()
    same = [f for f in near if f.stem.lower() in (stem, stem + "_metadata", stem + ".stac")]
    # Planet : 20240410_103700_ssc4_u0001_visual.tif est décrit par 20240410_103700_ssc4_u0001_metadata.json
    same += [f for f in near if f not in same and PLANET.fullmatch(f.stem.lower()) and stem.startswith(f.stem.lower().removesuffix("metadata"))]
    # Airbus : IMG_xxx_R1C1.TIF est décrit par DIM_xxx.XML ; Vantor : xxx_R1C1-yyy.TIF par xxx-yyy.IMD
    dim = [f for f in near if f.name.upper().startswith("DIM_") and stem.upper().startswith("IMG_") and stem[4:].startswith(f.stem.lower()[4:])]
    whole = TILE.sub("", stem)
    dim += [f for f in near if whole != stem and f.stem.lower() == whole]
    alone = all(TILE.sub("", f.stem.lower()) == whole for f in p.parent.iterdir() if f.suffix.lower() in IMAGES)
    return [q for q in (same, dim, [f for f in near if f.name.upper().startswith("DIM_") or f.suffix.lower() == ".imd"] if alone else []) if q]


def distant(scene):
    return "://" in str(scene) or str(scene).startswith("/vsi")


def unsure(scene):
    """Fiches du fournisseur présentes à côté de l'image et laissées de côté : elles se contredisent, ou rien ne dit qu'elles décrivent celle-ci."""
    if distant(scene):
        return []
    tried = [f for level in candidates(scene) for f in level]
    return [f.name for f in sheets(scene) if (f in tried or f.name.upper().startswith("DIM_") or f.suffix.lower() == ".imd") and parse(f)]


def read_metadata(scene):
    """Renvoie (valeurs trouvées, nom du fichier). Plusieurs fichiers possibles : le plus complet, s'ils donnent la même heure à une minute près ; sinon rien."""
    if distant(scene):
        return {}, None
    for level in candidates(scene):
        got = [(d, f.name) for f in level if (d := parse(f))]
        if got:
            when = [parse_time(d["acquired"]) for d, _ in got if "acquired" in d]
            return max(got, key=lambda q: len(q[0])) if not when or (max(when) - min(when)).total_seconds() <= 60 else ({}, None)
    return {}, None
