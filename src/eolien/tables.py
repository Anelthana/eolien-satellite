"""Lecture des tableaux fournis par l'utilisateur, tels que les tableurs les écrivent vraiment.

Excel ajoute une marque invisible au début des fichiers « CSV UTF-8 », sépare les colonnes par des points-virgules et écrit 4,95 au lieu
de 4.95 sur un poste français. Lue naïvement, la marque se colle au nom de la première colonne, et les identifiants sont perdus."""
from __future__ import annotations

import csv
import io
from pathlib import Path

ALIASES = {"longitude": "lon", "lng": "lon", "latitude": "lat", "identifiant": "id"}


def read_table(path):
    """Renvoie (colonnes, [(numéro de ligne, {colonne: texte})]). Noms de colonnes en minuscules ; lignes vides ignorées."""
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # « CSV (séparateur : point-virgule) » d'Excel
        text = raw.decode("cp1252")
    head = text.split("\n", 1)[0]
    r = csv.reader(io.StringIO(text, newline=""), delimiter=next((d for d in ";\t" if d in head), ","))
    names = [ALIASES.get(k, k) for k in (c.strip().lower() for c in next(r, []))]
    twice = sorted({k for k in names if k and names.count(k) > 1})
    if twice:
        raise ValueError(f"{path} : colonne en double : {', '.join(twice)}")
    return names, [(r.line_num, dict(zip(names, (c.strip() for c in row), strict=False))) for row in r if any(c.strip() for c in row)]


def number(text, where=""):
    """Nombre écrit avec un point ou une virgule décimale."""
    try:
        return float(str(text).replace(",", ".") if "." not in str(text) else text)
    except ValueError:
        raise ValueError(f"{where} : nombre attendu, trouvé « {text} »") from None
