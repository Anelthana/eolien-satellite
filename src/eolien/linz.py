"""Accès aux orthophotos ouvertes LINZ (Nouvelle-Zélande, CC-BY-4.0) sur S3.

Les dalles suivent le découpage Topo50 : une feuille mesure 24 km x 36 km, et
une dalle ``BN34_5000_0405`` est la case (ligne 4, colonne 5) de cette feuille
au 1:5000. On calcule donc le nom de la dalle au lieu de lister la collection.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "https://nz-imagery.s3.ap-southeast-2.amazonaws.com/"
ORIGIN_X, ORIGIN_Y = 988000.0, 6234000.0
SHEET_W, SHEET_H = 24000.0, 36000.0
# Lignes de feuilles, du nord au sud ; I et O n'existent pas dans Topo50.
_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
SHEET_ROWS = (
    ["A" + c for c in _LETTERS[_LETTERS.index("S"):]]
    + ["B" + c for c in _LETTERS]
    + ["C" + c for c in _LETTERS[: _LETTERS.index("K") + 1]]
)


def tile_name(x: float, y: float, scale: int) -> str:
    """Nom de la dalle contenant le point NZTM (EPSG:2193) ``(x, y)``."""
    col = int((x - ORIGIN_X) // SHEET_W)
    row = int((ORIGIN_Y - y) // SHEET_H)
    dx = (x - ORIGIN_X) - col * SHEET_W
    dy = (ORIGIN_Y - y) - row * SHEET_H
    # 1:10000 -> 5 cases, 1:5000 -> 10, 1:1000 -> 50, 1:500 -> 100
    n = {10000: 5, 5000: 10, 2000: 25, 1000: 50, 500: 100}[scale]
    c = int(dx // (SHEET_W / n)) + 1
    r = int(dy // (SHEET_H / n)) + 1
    width = 3 if n >= 100 else 2
    return f"{SHEET_ROWS[row]}{col:02d}_{scale}_{r:0{width}d}{c:0{width}d}"


def get_json(path: str, timeout: float = 30):
    """Lit un JSON du dépôt ; renvoie ``None`` s'il n'existe pas."""
    try:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return None
        raise
