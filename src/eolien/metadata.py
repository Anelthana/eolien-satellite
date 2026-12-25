"""Heure de prise de vue, soleil et angle de visée, lus dans les fichiers livrés avec l'image.

Formats reconnus : DIMAP V2 d'Airbus (SPOT 6-7, Pléiades, Pléiades Neo), XML et IMD de Vantor (ex-Maxar), JSON de Planet (SkySat),
fiches STAC. Le fichier est cherché à côté de l'image. L'azimut de visée n'a pas la même définition chez tous : il n'est qu'une
indication, que ``pipeline.view_shift`` confronte à l'image.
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
# nom du champ dans le fichier, par ordre de préférence
STAC = dict(acquired=["datetime", "acquired"], sun_azimuth=["view:sun_azimuth", "sun_azimuth"], sun_elevation=["view:sun_elevation", "sun_elevation"],
            off_nadir=["view:off_nadir", "view_angle"], view_azimuth=["view:azimuth", "satellite_azimuth"])
IMD = dict(acquired=["earliestAcqTime", "firstLineTime", "TLCTime"], sun_azimuth=["meanSunAz"], sun_elevation=["meanSunEl"],
           off_nadir=["meanOffNadirViewAngle"], view_azimuth=["meanSatAz"])
DIMAP = dict(acquired=["TIME"], sun_azimuth=["SUN_AZIMUTH"], sun_elevation=["SUN_ELEVATION"], off_nadir=["VIEWING_ANGLE"], view_azimuth=["AZIMUTH_ANGLE"])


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


def _xml(text):
    if "<Dimap_Document" in text:
        # valeurs au centre de l'image ; la date de la bande source, à défaut
        blocks = re.findall(r"<Located_Geometric_Values>.*?</Located_Geometric_Values>", text, re.S)
        zone = next((b for b in blocks if (_tag(b, "LOCATION_TYPE") or "").lower() == "center"), blocks[0] if blocks else "")
        d = {k: next((v for n in names if (v := _tag(zone, n))), None) for k, names in DIMAP.items()}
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


def candidates(scene):
    """Fichiers de métadonnées plausibles, du plus sûr au moins sûr. Une liste par niveau de sûreté."""
    p = Path(scene)
    if not p.parent.is_dir():
        return []
    near = [f for f in sorted(p.parent.iterdir()) if f.is_file() and f.suffix.lower() in (".xml", ".imd", ".json") and not f.name.lower().endswith(".aux.xml")]
    stem = p.stem.lower()
    same = [f for f in near if f.stem.lower() == stem or f.stem.lower() in (stem + "_metadata", stem + ".stac")]
    # DIMAP : IMG_xxx_R1C1.TIF est décrit par DIM_xxx.XML
    dim = [f for f in near if f.name.upper().startswith("DIM_") and stem.upper().startswith("IMG_") and stem[4:].startswith(f.stem.lower()[4:])]
    return [q for q in (same, dim, [f for f in near if f.name.upper().startswith("DIM_") or f.suffix.lower() == ".imd"]) if q]


def read_metadata(scene):
    """Renvoie (valeurs trouvées, nom du fichier). Plusieurs fichiers possibles qui se contredisent : rien n'est retenu."""
    if "://" in str(scene) or str(scene).startswith("/vsi"):
        return {}, None
    for level in candidates(scene):
        got = [(d, f.name) for f in level if (d := parse(f))]
        if got:
            times = {d.get("acquired") for d, _ in got}
            return got[0] if len(times) == 1 else ({}, None)
    return {}, None
