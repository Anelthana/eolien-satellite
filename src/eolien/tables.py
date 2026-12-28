"""Lecture des tableaux fournis par l'utilisateur, tels que les tableurs les écrivent vraiment.

Excel ajoute une marque invisible au début des fichiers « CSV UTF-8 », sépare les colonnes par des points-virgules et écrit 4,95 au lieu
de 4.95 sur un poste français. Lue naïvement, la marque se colle au nom de la première colonne, et les identifiants sont perdus."""
from __future__ import annotations

import csv
import io
from pathlib import Path

ALIASES = {"longitude": "lon", "lng": "lon", "latitude": "lat", "identifiant": "id", "position": "positions", "scène": "scene"}


def read_text(path):
    """Texte d'un fichier, quel que soit l'encodage choisi par le tableur."""
    raw = Path(path).read_bytes()
    if raw[:2] == b"PK" or raw[:4] == b"\xd0\xcf\x11\xe0":
        raise ValueError(f"{path} : classeur ou archive, pas un fichier texte ; dans le tableur, enregistrez-le en CSV")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):  # « Texte Unicode » d'Excel
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # « CSV (séparateur : point-virgule) » d'Excel
        return raw.decode("cp1252", errors="replace")


def tidy(name):
    """Nom de colonne tel que l'outil l'attend : « Hub-Height » vaut « hub_height »."""
    name = str(name).strip().lower().replace("-", "_").replace(" ", "_")
    return ALIASES.get(name, name)


def read_table(path):
    """Renvoie (colonnes, [(numéro de ligne, {colonne: texte})]). Noms de colonnes en minuscules ; lignes vides ignorées.

    Un guillemet jamais refermé avale les lignes qui suivent, et une virgule décimale dans un fichier séparé par des virgules décale les
    colonnes : des machines disparaissent ou changent de place. Ces deux cas sont refusés."""
    text = read_text(path)
    head = text.split("\n", 1)[0]
    r = csv.reader(io.StringIO(text, newline=""), delimiter=next((d for d in ";\t" if d in head), ","), strict=True)
    out: list[tuple[int, dict[str, str]]] = []
    try:
        names = [tidy(c) for c in next(r, [])]
        twice = sorted({k for k in names if k and names.count(k) > 1})
        if twice:
            raise ValueError(f"{path} : colonne en double : {', '.join(twice)}")
        for row in r:
            cells = [c.strip() for c in row]
            if any(cells[len(names):]):
                raise ValueError(f"{path}, ligne {r.line_num} : {len(cells)} valeurs pour {len(names)} colonnes ; virgules décimales dans un fichier séparé par des virgules ?")
            if any(cells):
                out.append((r.line_num, dict(zip(names, cells + [""] * (len(names) - len(cells)), strict=False))))
    except csv.Error:
        raise ValueError(f"{path} : guillemet mal placé ou jamais refermé, après la ligne {out[-1][0] if out else 1}") from None
    return names, out


def number(text, where=""):
    """Nombre écrit avec un point ou une virgule décimale."""
    try:
        return float(str(text).replace(",", ".") if "." not in str(text) else text)
    except ValueError:
        raise ValueError(f"{where} : nombre attendu, trouvé « {text} »") from None
