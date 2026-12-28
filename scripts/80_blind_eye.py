"""Contrôle à l'œil, à l'aveugle, des machines qu'une recherche a retenues (docs/protocole_france.md, docs/protocole_solutions.md).

    python scripts/80_blind_eye.py planches --cibles cibles.csv --work oeil     # planches de vignettes mélangées, et leur clé
    python scripts/80_blind_eye.py juger --work oeil --out results/france_oeil  # après lecture : regards.csv (vignette, direction, sur) -> .csv et .json
    python scripts/80_blind_eye.py planches --presence ...                      # machines disparues : images droites, sans rose ; regards.csv (vignette, etat)
    python scripts/80_blind_eye.py presence --work oeil --out ...               # etat : pales, sans_pales, mat, rien ou illisible

  cibles.csv : source (ign, wl, mv ou naip), parc, machine, role (suspecte, voisine ou ordinaire), groupe, photo (couche, ou adresse de l'image pour naip), lon, lat, lu (direction lue par l'outil).
Chaque vignette est tournée d'un angle tiré au sort et porte une rose de repères. Qui regarde ne sait ni quelle machine est suspecte, ni où est le nord, ni ce que l'outil a lu.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.fusion import diff

HALF, SIZE, COLS, ROWS = 60.0, 480, 3, 2  # demi-côté montré (m), côté d'une vignette (pixels), vignettes par planche


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def photo(source, layer, lon, lat, half):
    """Image (BGR) centrée sur la machine, nord en haut, de ``half`` mètres de demi-côté."""
    n = round(2 * half / 0.2)
    if source == "ign":
        f = sibling("74_france")
        return f.picture(layer, *f.mercator(lon, lat), half, n, "png" if "SAT" in layer else "jpeg")
    from pyproj import Transformer

    from eolien.pipeline import grid_to_true
    if source == "naip":
        return naip(layer, lon, lat, half, n)
    m = sibling("78_more_countries")
    y, (url, epsg, _) = m.yearly(), m.SOURCES[source]
    to = Transformer.from_crs(4326, epsg, always_xy=True)
    e, v = to.transform(lon, lat)
    a = m.picture(url, layer, epsg, e - half, v + half, 2 * half)
    north = grid_to_true(to, lon, lat)  # le quadrillage du pays n'est pas tout à fait orienté au nord
    a = cv2.warpAffine(a, cv2.getRotationMatrix2D((a.shape[1] / 2, a.shape[0] / 2), north, 1.0), a.shape[1::-1], borderMode=cv2.BORDER_REFLECT)
    del y
    return cv2.cvtColor(a, cv2.COLOR_RGB2BGR)


def naip(url, lon, lat, half, n):
    """La même vignette, prise dans une photo d'avion américaine : le quadrillage de l'image est redressé vers le nord."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window

    from eolien.pipeline import grid_to_true
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(f"/vsicurl/{url}?{sibling('85_united_states').token()}") as s:
        to = Transformer.from_crs(4326, s.crs, always_xy=True)
        x, y = to.transform(lon, lat)
        g, (c, r) = s.res[0], ~s.transform * (x, y)
        k = int(np.ceil(1.45 * half / g))
        i, j = int(r) - k, int(c) - k
        a = np.moveaxis(s.read((1, 2, 3), window=Window(j, i, 2 * k, 2 * k), boundless=True, fill_value=0), 0, -1)
        M = cv2.getRotationMatrix2D((float(c - j - 0.5), float(r - i - 0.5)), grid_to_true(to, lon, lat), g / (2 * half / n))
    M[:, 2] += n / 2 - 0.5 - np.array([c - j - 0.5, r - i - 0.5])
    return cv2.cvtColor(cv2.warpAffine(a, M, (n, n), flags=cv2.INTER_CUBIC), cv2.COLOR_RGB2BGR)


def rose(im, name):
    """Couronne de repères tous les 10°, chiffrée tous les 30° : 0 en haut, sens des aiguilles d'une montre."""
    c, r = SIZE / 2, SIZE / 2 - 26
    for a in range(0, 360, 10):
        s, k = np.sin(np.radians(a)), np.cos(np.radians(a))
        inner = r - (12 if a % 30 == 0 else 6)
        p, q = ((round(c + v * s), round(c - v * k)) for v in (inner, r))
        cv2.line(im, p, q, (0, 0, 0), 4)
        cv2.line(im, p, q, (0, 255, 255), 2)
        if a % 30 == 0:
            at = round(c + (r + 13) * s - 13), round(c - (r + 13) * k + 6)
            cv2.putText(im, str(a), at, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 4)
            cv2.putText(im, str(a), at, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
    return label(im, name)


def label(im, name):
    cv2.putText(im, name, (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 5)
    cv2.putText(im, name, (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return im


def planches(a):
    d = pd.read_csv(a.cibles, dtype=dict(parc=str)).sample(frac=1, random_state=a.graine).reset_index(drop=True)
    d["tourne"] = 0.0 if a.presence else np.random.default_rng(a.graine).uniform(0, 360, len(d)).round(1)
    a.work.mkdir(parents=True, exist_ok=True)
    kept, sheet = [], []

    def flush():
        while len(sheet) % (COLS * ROWS):
            sheet.append(np.zeros((SIZE, SIZE, 3), np.uint8))
        for k in range(0, len(sheet), COLS * ROWS):
            q = sheet[k:k + COLS * ROWS]
            cv2.imwrite(str(a.work / f"planche_{k // (COLS * ROWS) + 1:02d}.jpg"), np.vstack([np.hstack(q[i * COLS:(i + 1) * COLS]) for i in range(ROWS)]), [cv2.IMWRITE_JPEG_QUALITY, 92])
    for r in d.itertuples():
        im = photo(r.source, r.photo, r.lon, r.lat, HALF * 1.5)
        if im is None:
            print("photo vide :", r.parc, r.machine, r.photo)
            continue
        c, s = im.shape[0] / 2, SIZE / (2 * HALF) / (im.shape[0] / (3 * HALF))
        M = cv2.getRotationMatrix2D((c, c), -r.tourne, s)
        M[:, 2] += SIZE / 2 - c
        name = f"V{len(kept) + 1:03d}"
        sheet.append((label if a.presence else rose)(cv2.warpAffine(im, M, (SIZE, SIZE), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT), name))
        kept.append(r._asdict() | dict(vignette=name))
    flush()
    pd.DataFrame(kept).drop(columns="Index").to_csv(a.work / "cle.csv", index=False)
    print(len(kept), "vignettes")


def directions(d):
    """L'œil contre l'outil, puis l'écart de chaque machine à la médiane de ses voisines, photo par photo, d'après l'œil seul."""
    seen, rows = d[d.direction.notna() & (d.sur > 0)], []
    for (group, photo), g in seen.groupby(["groupe", "photo"]):
        for r in g.itertuples():
            others = g[(g.machine != r.machine)]
            if len(others) >= 2:
                v = diff(r.oeil, others.oeil.to_numpy())
                rows.append(dict(groupe=group, parc=r.parc, machine=r.machine, role=r.role, photo=photo, ecart_oeil=round(float(np.median(v)), 1)))
    e = pd.DataFrame(rows)
    return dict(vignettes=len(d), lisibles=len(seen), outil_contre_oeil=dict(mediane=round(float(seen.outil_moins_oeil.abs().median()), 1), plus_de_30=int((seen.outil_moins_oeil.abs() > 30).sum())),
                machines=[dict(groupe=g, parc=p, machine=int(m), role=r, photos=len(q), ecart_median=round(float(q.ecart_oeil.median()), 1), meme_cote=round(float((np.sign(q.ecart_oeil) == np.sign(q.ecart_oeil.median())).mean()), 2))
                          for (g, p, m, r), q in e.groupby(["groupe", "parc", "machine", "role"])])


def juger(a):
    d = pd.read_csv(a.work / "cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(a.work / "regards.csv"), on="vignette", how="left")
    d["oeil"] = ((d.direction - d.tourne) % 360).round(1)
    d["outil_moins_oeil"] = diff(d.lu, d.oeil).round(1)
    out = directions(d)
    d.drop(columns=["tourne"]).to_csv(f"{a.out}.csv", index=False)
    Path(f"{a.out}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


def states(d):
    """Ce que l'œil voit à la place des machines, compté par rôle."""
    return {role: dict(vignettes=len(g), etats=g.etat.fillna("illisible").value_counts().to_dict()) for role, g in d.groupby("role")}


def presence(a):
    d = pd.read_csv(a.work / "cle.csv", dtype=dict(parc=str)).merge(pd.read_csv(a.work / "regards.csv"), on="vignette", how="left")
    d.drop(columns=["tourne"]).to_csv(f"{a.out}.csv", index=False)
    out = states(d)
    Path(f"{a.out}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["planches", "juger", "presence"])
    ap.add_argument("--cibles", type=Path)
    ap.add_argument("--work", type=Path, default=Path("oeil"))
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--presence", action="store_true", help="planches : images droites et sans rose, pour dire seulement ce qu'on voit")
    A = ap.parse_args()
    dict(planches=planches, juger=juger, presence=presence)[A.etape](A)
