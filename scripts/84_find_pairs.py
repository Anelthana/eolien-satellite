"""Deux règles pour confirmer les machines de « eolien find », sur les mêmes images (docs/protocole_corrections.md, partie 2).

  relever  ce que la recherche a vu avant de choisir : --tirage images, une par lieu, hors des lieux déjà essayés par le script 42
  juger    les machines que chaque règle confirme, et la part retrouvée de celles que « run » lit avec leur position (--lectures) ; planches, sans
           dire quelle règle les annonce, de toutes celles qui sont loin d'une position connue ou que la nouvelle règle retire
  bilan    une fois les cas annotés (--jugements, colonnes no et verdict = vraie | fausse | illisible)
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import pickle
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien import search

ALIKE, FAR, FOUND = 0.22, 60.0, 30.0  # hauteurs semblables (logarithme) ; loin d'une position connue, et machine retrouvée, en mètres
SIDE, HALF_M, COLS, ROWS = 480, 80.0, 4, 3


def alike(a, b):
    return abs(math.log(a / b)) < ALIKE


def before(pairs):
    """Règle de la 1.6.0 : une paire faible doit avoir la hauteur des paires nettes de la scène, s'il y en a."""
    clear = [h for v, h in pairs.values() if v >= search.CLEAR]
    return {i for i, (v, h) in pairs.items() if v >= search.CLEAR or v >= search.FAINT and (not clear or alike(h, np.median(clear)))}


def after(pairs):
    """Règle proposée : si des paires s'accordent, celle dont la hauteur ne revient chez aucune autre n'est pas crue, même nette."""
    good = {i: pairs[i][1] for i in before(pairs)}
    return {i for i, h in good.items() if any(alike(h, k) for j, k in good.items() if j != i)} or set(good)


def seek(job):
    """Recherche sur quelques scènes, en gardant tout ce qui sert à choisir."""
    from eolien.engine import Engine
    from eolien.pipeline import Settings
    folder, rows = job
    engine, out, box, settle, scene = Engine(threads=1), [], {}, search.settle, search._Scene

    def spy(hubs, presence, like, shade, usual):
        box.update(hubs=np.array(hubs), presence=np.array(presence), like=np.array(like), shade=shade, usual=usual)
        return settle(hubs, presence, like, shade, usual)

    class Noted(scene):
        def __init__(self, src, s):
            super().__init__(src, s)
            box["crs"] = str(self.v.crs)
    search.settle, search._Scene = spy, Noted
    for r in rows:
        box.clear()
        _, rep = search.find(folder / r["scene"], engine, Settings(**{k: r[k] for k in ("off_nadir", "view_azimuth", "acquired")}))
        out.append(dict(scene=r["scene"], km2=rep["km2"], soleil=rep["shadow_checked"], **box))
    return out


def relever(a):
    folder = a.work / f"sc_{a.part}"
    lot = pd.read_csv(folder / "lot.csv")
    lot = lot[[(a.lectures / s.replace(".vrt", ".csv")).exists() for s in lot.scene]]
    lot["lieu"] = pd.read_csv(a.work / "images.csv").set_index("file").lieu_id.reindex(lot.scene.str.replace(".vrt", ".jpg")).to_numpy()
    seen = lot.sample(frac=1, random_state=3).drop_duplicates("lieu").head(150).lieu  # tirage de « 42_world_exam.py chercher --tirage 150 »
    lot = lot[~lot.lieu.isin(seen)].sample(frac=1, random_state=11).drop_duplicates("lieu").head(a.tirage)
    with mp.get_context("spawn").Pool(a.ouvriers) as p:
        out = sum(p.map(seek, [(folder, lot[k::4 * a.ouvriers].to_dict("records")) for k in range(4 * a.ouvriers)]), [])
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "releve.pkl").write_bytes(pickle.dumps(out))
    print(len(out), "images,", round(sum(q["km2"] for q in out), 1), "km²")


def confirmed(q, rule):
    """Machines d'une scène qu'une règle confirme : {indice: (longitude, latitude du pied, puis du moyeu, hauteur)}."""
    from pyproj import Transformer
    if not q["soleil"] or not len(q.get("hubs", ())):
        return {}
    kept, search.vouched = search.vouched, rule
    try:
        _, sure = search.settle(q["hubs"], q["presence"], q["like"], q["shade"], q["usual"])
    finally:
        search.vouched = kept
    tr = Transformer.from_crs(q["crs"], 4326, always_xy=True)
    return {int(i): (*tr.transform(*q["shade"][i][0]), *tr.transform(*q["hubs"][i]), q["shade"][i][1]) for i in sure}


def nearest(P, lon, lat):
    return float(np.hypot((P.lon - lon) * np.cos(np.radians(lat)), P.lat - lat).min() * 111320) if len(P) else math.inf


def juger(a):
    seen, known = pickle.loads((a.out / "releve.pkl").read_bytes()), pd.read_csv(a.work / "osm.csv")  # noqa: S301  écrit par « relever »
    M, R = [], []
    for q in seen:
        old, new = confirmed(q, before), confirmed(q, after)
        assert not set(new) - set(old), "la nouvelle règle ajoute une machine"
        got = [dict(scene=q["scene"], lon=v[0], lat=v[1], lon_moyeu=v[2], lat_moyeu=v[3], hauteur=round(v[4]), gardee=i in new) for i, v in sorted(old.items())]
        M += [m | dict(distance_connue=round(min(nearest(known, m["lon"], m["lat"]), 99999))) for m in got]
        T, P = pd.read_csv(a.lectures / q["scene"].replace(".vrt", ".csv")), pd.DataFrame(got, columns=["lon", "lat", "gardee"])
        for r in T[T.status == "ok"].itertuples():
            R.append(dict(scene=q["scene"], lon=r.lon, lat=r.lat, retrouvee_avant=nearest(P, r.lon, r.lat) < FOUND, retrouvee_apres=nearest(P[P.gardee.astype(bool)], r.lon, r.lat) < FOUND))
    M, R = pd.DataFrame(M), pd.DataFrame(R)
    case = M.index[(M.distance_connue > FAR) | ~M.gardee].to_series().sample(frac=1, random_state=4).index
    M.loc[case, "no"] = range(len(case))
    M["no"] = M.no.astype("Int64")
    M.round(dict(lon=7, lat=7, lon_moyeu=7, lat_moyeu=7)).to_csv(a.out / "annonces.csv", index=False)
    R.to_csv(a.out / "positions.csv", index=False)
    (a.out / "surface.json").write_text(json.dumps(dict(images=len(seen), km2=round(sum(q["km2"] for q in seen), 1))))
    print(len(M), "machines confirmées,", int(M.gardee.sum()), "avec la nouvelle règle ;", len(case), "à juger")
    sheets(M.loc[case], a)


def sheets(C, a):
    """Cercle de 12 m au pied annoncé, croix au moyeu lu, nord en haut."""
    import rasterio

    from eolien.pipeline import Settings, _Scene
    tiles, k = [], SIDE / (2 * HALF_M)
    for r in C.itertuples():
        with rasterio.open(a.work / f"sc_{a.part}" / r.scene) as src:
            sc = _Scene(src, Settings())
            x, y = sc.to_grid.transform(r.lon, r.lat)
            hx, hy = sc.to_grid.transform(r.lon_moyeu, r.lat_moyeu)
            im = sc.chip(x, y, HALF_M)
            sc.v.close()
        v = np.zeros((SIDE, SIDE, 3), np.uint8) if im is None else cv2.resize(im, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC)
        cv2.circle(v, (SIDE // 2, SIDE // 2), round(12 * k), (0, 255, 255), 1, cv2.LINE_AA)
        cv2.drawMarker(v, (round(SIDE / 2 + (hx - x) * k), round(SIDE / 2 - (hy - y) * k)), (255, 0, 255), cv2.MARKER_TILTED_CROSS, 12, 1, cv2.LINE_AA)
        for ink, wide in (((0, 0, 0), 4), ((0, 255, 255), 2)):
            cv2.putText(v, str(r.no), (6, 24), 0, 0.7, ink, wide, cv2.LINE_AA)
        tiles.append(v)
    n = COLS * ROWS
    tiles += [np.zeros((SIDE, SIDE, 3), np.uint8)] * (-len(tiles) % n)
    for i in range(0, len(tiles), n):
        cv2.imwrite(str(a.out / f"planche_{i // n:02d}.jpg"), np.vstack([np.hstack(tiles[i + j:i + j + COLS]) for j in range(0, n, COLS)]), [1, 90])


def bilan(a):
    M, R = pd.read_csv(a.annonces), pd.read_csv(a.positions)
    if a.jugements:
        M = M.drop(columns="verdict", errors="ignore").merge(pd.read_csv(a.jugements)[["no", "verdict"]], on="no", how="left", validate="many_to_one")
        M.to_csv(a.out / "annonces_jugees.csv", index=False)
    assert M.verdict[M.no.notna()].notna().all(), "des cas ne sont pas annotés"
    area, res = json.loads(a.surface.read_text()), {}
    for name, m, found in (("avant", M, R.retrouvee_avant), ("apres", M[M.gardee], R.retrouvee_apres)):
        wrong = int((m.verdict == "fausse").sum())
        res[name] = dict(confirmees=len(m), fausses=wrong, illisibles=int((m.verdict == "illisible").sum()), fausses_pour_10_km2=round(10 * wrong / area["km2"], 2),
                         retrouvees=int(found.sum()), part_retrouvee=round(float(found.mean()), 4))
    out = M[~M.gardee]
    res |= dict(images=area["images"], km2=area["km2"], positions_lues=len(R), retirees={k: int((out.verdict == k).sum()) for k in ("vraie", "fausse", "illisible")})
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "bilan.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["relever", "juger", "bilan"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"), help="dossier de travail de 40_world_archive.py")
    ap.add_argument("--part", default="test")
    ap.add_argument("--lectures", type=Path, help="sorties de « eolien run » sur les mêmes scènes")
    ap.add_argument("--tirage", type=int, default=330)
    ap.add_argument("--jugements", type=Path, help="annotations : no, verdict ; inutile si --annonces les contient déjà")
    ap.add_argument("--annonces", type=Path, default=Path("results/find_annonces.csv"))
    ap.add_argument("--positions", type=Path, default=Path("results/find_positions.csv"))
    ap.add_argument("--surface", type=Path, default=Path("results/find_surface.json"))
    ap.add_argument("--ouvriers", type=int, default=os.cpu_count())
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    dict(relever=relever, juger=juger, bilan=bilan)[a.etape](a)
