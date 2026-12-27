"""Étiquettes d'apprentissage des photos du monde entier (40_world_archive.py), sans annotation.

  lire        lit chaque machine et son ombre avec les fonctions de la chaîne de production. Écrit <out>.csv et <out>.npz
  etiqueter   trois avis : la machine, son ombre, et le vent ERA5 (5,5 m/s au moins, stable) ou les voisines de la même image. Niveaux :
                 deux      machine et ombre concordent (moins de 20°)
                 ombre     ombre nette, d'accord avec le vent ou les voisines ; la machine est mal lue
                 machine   l'inverse
                 presente  les deux sont au bon endroit, azimut inconnu : pour les localisateurs seulement
                 absente   rien dans toute l'image, et la machine n'apparaît qu'à une date plus tardive
              Tout le reste est écarté.
  empaqueter  vignettes de 180 m à 0,4 m (<out>_machine) et vues redressées de 224 px (<out>_ombre), au format de 29_pack_real.py. La
              hauteur de chaque machine, médiane de ses dates, situe le moyeu ou son ombre quand l'un des deux n'est pas lu
  vides       balaye une image par lieu, et garde ce que les réseaux prennent à tort pour une machine ou pour une ombre, loin de toute
              éolienne connue ou confirmée ; plus un endroit au hasard. Mêmes paquets, sans machine : <out>_machine et <out>_ombre
"""
import argparse
import multiprocessing as mp
import os
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import shadow
from eolien.engine import NB, Engine, decode_yaw
from eolien.fusion import diff
from eolien.pipeline import FIELDS, Report, Settings, _place, _read, _Scene, expected_shift, grid_to_true, read_positions, view_shift
from eolien.sun import shadow_shift

SMALL = 60.0
SIDE, PIX = 450, 0.4  # vignette de la machine : pixels, mètres par pixel


def settings(r):
    """Réglages d'une image ; angle de visée vide : inconnu, c'est l'image qui le donne."""
    known = r["off_nadir"] == r["off_nadir"]
    return Settings(off_nadir=r["off_nadir"] if known else None, view_azimuth=r["view_azimuth"] if known else None, acquired=r["acquired"], use_metadata=False)


def read_scene(engine, folder, r, zoom=1.0):
    """Tout ce que la chaîne mesure sur chaque machine, avant fusion. Azimuts dans le repère de la grille ; ``nord`` : à retrancher."""
    import rasterio
    s, out = settings(r), []
    s = replace(s, hub_height=s.hub_height / zoom, half_m=s.half_m / zoom)
    rows = [dict.fromkeys(FIELDS) | dict(id=q["id"], lon=q["lon"], lat=q["lat"], reasons="") for q in read_positions(f"{folder}/{r['positions']}")]
    with rasterio.open(f"{folder}/{r['scene']}") as src:
        sc = _Scene(src, s)
        todo = _place(rows, sc, Report(r["scene"]))
        shift, warn = view_shift(sc, engine, [q[1:] for q in todo], None if s.off_nadir is None else expected_shift(s))
        P, at = _read(rows, sc, engine, s, shift, todo, zoom)[0], {}
        for i, x, y in todo:
            if i in P:
                north, sky = grid_to_true(sc.to_grid, rows[i]["lon"], rows[i]["lat"]), s.sun_at(rows[i]["lon"], rows[i]["lat"])
                at[i] = x, y, sky[0] + north, sky[1], north

        def make(i, h):
            x, y, az, el, _ = at[i]
            if not shadow.SUN_RANGE[0] <= el <= shadow.SUN_RANGE[1]:
                return None
            (e, n), half = shadow_shift(az, el, h), shadow.reach(el, h, zoom)
            im = sc.chip(x + e, y + n, half)
            if im is None:
                return None
            v = shadow.view(sc.g, sc.within(x, y, (x + e, y + n), half), az, el, h, zoom)
            return v, v.warp(im)

        seen, found = shadow.read(engine, make, dict.fromkeys(at, shadow.HEIGHT / zoom), slack=25.0 / zoom)
        lean = (np.nan, np.nan) if s.off_nadir is None else np.array(expected_shift(s)) / s.hub_height  # écart du moyeu par mètre de hauteur
        for i, p in P.items():
            o = found.get(i, dict(across=np.nan, height=np.nan, probs=np.full(NB, 1 / NB)))
            out.append(dict(file=Path(r["scene"]).stem + ".jpg", id=rows[i]["id"], lon=rows[i]["lon"], lat=rows[i]["lat"], az=at[i][2], el=at[i][3], nord=at[i][4],
                            ex=lean[0], ey=lean[1], sx=shift[0], sy=shift[1], averti=warn or "", pres=rows[i]["presence"], hx=rows[i]["hub_east_m"],
                            hy=rows[i]["hub_north_m"], opres=seen.get(i, np.nan), ombre=i in found, ot=o["across"], oh=o["height"], P=p, Q=o["probs"]))
        sc.v.close()
    return out


def read_group(job):
    folder, records, models, zoom = job
    engine = Engine(models, threads=1)
    return sum((read_scene(engine, folder, r, zoom) for r in records), [])


def lire(a):
    t, records = time.time(), pd.read_csv(a.lot).to_dict("records")
    jobs = [(str(Path(a.lot).parent), records[k:k + 4], a.models, a.zoom) for k in range(0, len(records), 4)]
    with mp.get_context("spawn").Pool(a.workers) as p:
        R = sum(p.imap(read_group, jobs), [])
    np.savez_compressed(f"{a.out}.npz", **{k: np.stack([r.pop(k) for r in R]).astype("f4") for k in "PQ"})
    pd.DataFrame(R).to_csv(f"{a.out}.csv", index=False)
    print(len(R), "vues lues en", round(time.time() - t), "s")


def load(name, work):
    """Lectures décodées, avec la fiche de l'image et le vent, ramené au repère de la grille."""
    D, z = pd.read_csv(f"{name}.csv"), np.load(f"{name}.npz")
    D["yaw"], D["conf"] = decode_yaw(z["P"].astype(float))
    D["oyaw"], D["oconf"] = decode_yaw(z["Q"].astype(float))
    D.loc[~D.ombre, "oconf"] = 0
    keep = ["file", "split", "country_code", "timestamp", "lieu_id", "cloud_cover", "off_nadir_angle_dbl"]
    D = D.merge(pd.read_csv(work / "images.csv")[keep], on="file", how="left").merge(pd.read_csv(work / "vent.csv"), on="file", how="left")
    return D.assign(ventg=(D.vent + D.nord) % 360, ecart=np.abs(diff(D.yaw, D.oyaw)))


def mean(deg, w=None):
    z = np.average(np.exp(1j * np.radians(np.asarray(deg, float))), weights=w)
    return float(np.degrees(np.angle(z)) % 360), float(abs(z))


def label(D):
    two = ((D.pres > 0.5) & D.ombre & (D.conf > 0.35) & (D.oconf > 0.35) & (D.ecart < 20)).values
    D = D.assign(deux=two)
    by = D[two].groupby("id").oh
    D["H"], D["nH"] = D.id.map(by.median()), D.id.map(by.size()).fillna(0)  # hauteur de moyeu, toutes dates réunies
    lab, level = np.full(len(D), np.nan), np.array(["rejet"] * len(D), object)
    y, oy, c, oc = (D[k].values for k in ("yaw", "oyaw", "conf", "oconf"))
    for g in D.groupby("file", sort=False).indices.values():
        first = D.iloc[g[0]]
        wind = (first.ventg, 35) if first.v >= 5.5 and first.vire < 25 else None
        for i in g:
            if two[i]:
                lab[i], level[i] = mean([y[i], oy[i]], [c[i], oc[i]])[0], "deux"
                continue
            ref, near = wind, [k for k in g if two[k] and k != i]
            if len(near) >= 2:
                m, r = mean(y[near])
                ref = (m, 25) if r > 0.95 else ref
            if ref is None:
                continue
            shade = D.ombre.values[i] and oc[i] > 0.55 and abs(diff(oy[i], ref[0])) < ref[1]
            direct = D.pres.values[i] > 0.8 and c[i] > 0.6 and abs(diff(y[i], ref[0])) < ref[1]
            if shade != direct:  # l'une a raison, l'autre se trompe : c'est là que l'on apprend le plus
                lab[i], level[i] = (oy[i], "ombre") if shade else (y[i], "machine")
    D["label"], D["niveau"] = lab, level
    first, im = D.id.map(D[D.niveau != "rejet"].groupby("id").timestamp.min()), D.groupby("file")
    empty = (D.pres < 0.15) & (D.opres < 0.1) & (im.pres.transform("max") < 0.3) & (im.opres.transform("max") < 0.2)
    D.loc[empty & (D.timestamp < first) & (D.cloud_cover < 5), "niveau"] = "absente"
    return D


def etiqueter(a):
    D = label(load(a.lectures, a.work))
    D.to_csv(f"{a.out}.csv", index=False)
    k = D.label.notna() & (D.v >= 5.5)
    e = pd.Series(np.abs(diff(D.label[k], D.ventg[k])), index=D.index[k]).groupby(D.niveau[k])
    print(D.niveau.value_counts().to_dict(), "| écart médian au vent", e.median().round(1).to_dict(), "| à plus de 45°", e.apply(lambda x: round((x > 45).mean(), 3)).to_dict())


def cut(job):
    """Vignette de la machine et vue redressée de l'ombre, pour chaque machine d'une image."""
    import cv2
    import rasterio
    folder, records, zoom = job
    cv2.setNumThreads(1)
    out, pix = [], PIX / zoom
    with rasterio.open(folder / f"sc_{records[0]['split']}" / (Path(records[0]["file"]).stem + ".vrt")) as src:
        sc = _Scene(src, Settings())
        for r in records:
            x, y = sc.to_grid.transform(r["lon"], r["lat"])
            im, view = sc.chip(x + r["sx"], y + r["sy"], SIDE * pix / 2 + 2), None
            if im is not None:
                im = cv2.resize(im, None, fx=sc.g / pix, fy=sc.g / pix, interpolation=cv2.INTER_AREA if sc.g < pix else cv2.INTER_CUBIC)
                o = (im.shape[0] - SIDE) // 2
                im = im[o:o + SIDE, o:o + SIDE]
            (e, n), half = shadow_shift(r["az"], max(r["el"], 15), r["hv"]), shadow.reach(max(r["el"], 15), r["hv"], zoom)
            ground = sc.chip(x + e, y + n, half) if shadow.SUN_RANGE[0] <= r["el"] <= shadow.SUN_RANGE[1] else None
            if ground is not None:
                view = shadow.view(sc.g, sc.within(x, y, (x + e, y + n), half), r["az"], r["el"], r["hv"], zoom).warp(ground)
            out.append((im, view))
        sc.v.close()
    return out


def geometry(D, zoom=1.0):
    """Position du moyeu et de son ombre, chacune lue ou, à défaut, déduite de l'autre par la hauteur et les angles du soleil et de visée.

    Renvoie (est, nord) du moyeu, écart en travers des rayons et hauteur de son ombre, et deux drapeaux : moyeu lu, ombre exploitable."""
    H = D.H.where(D.nH >= 2, D.oh.where(D.ombre))
    h, t, slope = H.fillna(80 / zoom), np.radians(D.az), np.tan(np.radians(D.el))
    right = np.stack([-np.cos(t), np.sin(t)], 1)  # droite de la vue redressée, en (est, nord)
    along = ((D.oh - H) / slope).fillna(0)
    # calage de l'image : d'après l'ombre, puis d'après la machine
    gx, gy = D.ot.fillna(0) * right[:, 0] - along * np.sin(t), D.ot.fillna(0) * right[:, 1] - along * np.cos(t)
    for k, foot, hub in (("ex", gx, D.hx), ("ey", gy, D.hy)):  # visée inconnue : celle des machines sûres de la même image
        D[k] = D[k].fillna(((hub - foot) / h).where(D.deux).groupby(D.file).transform("median")).fillna(0)
    px, py = gx + h * D.ex, gy + h * D.ey
    mx, my = D.hx - h * D.ex, D.hy - h * D.ey
    gap = np.hypot(px - D.hx, py - D.hy)
    D.loc[(D.niveau == "rejet") & (D.pres > 0.8) & (D.opres > 0.8) & D.ombre & (gap < 10 / zoom), "niveau"] = "presente"
    direct = (D.pres > 0.5) & (gap < 12 / zoom) | D.niveau.isin(["deux", "machine", "presente"])
    shade = D.ombre & (D.niveau != "machine")
    side = np.where(shade, D.ot, mx * right[:, 0] + my * right[:, 1])
    high = np.where(shade, D.oh, h - (mx * np.sin(t) + my * np.cos(t)) * slope)
    good = shade | (D.niveau == "machine") & (D.nH >= 2) & (np.abs(side) < 30 / zoom) & (high > 20 / zoom) & (high < 170 / zoom)
    return D.assign(X=np.where(direct, D.hx, px), Y=np.where(direct, D.hy, py), cote=side, haut=high, bon=good, ecart_moyeu=gap)


def empaqueter(a):
    rng = np.random.default_rng(0)
    D, z = geometry(pd.read_csv(f"{a.lectures}.csv"), a.zoom if a.petites else 1.0), a.zoom
    if a.petites:
        D = D[D.H.fillna(0) < SMALL].copy()
    q = D[D.deux & (D.nH >= 3)]
    print("moyeu déduit de l'ombre - moyeu lu (m), quartiles :", q.ecart_moyeu.quantile([0.25, 0.5, 0.75]).round(1).tolist())
    D = D[D.niveau != "rejet"].sort_values(["file", "id"]).reset_index(drop=True)
    none, u = (D.niveau == "absente").values, rng.random(len(D))
    # vue de l'ombre centrée à 95 m, parfois plus bas ou plus haut, comme les cherche ``shadow.read``
    mid_h, low, top = (shadow.HEIGHT / z * k for k in shadow.LOOKS)
    D["hv"] = np.where(~none & (D.haut < 95 / z) & ((u < 0.35) | (D.haut < 50 / z)) | none & (u < 0.3), low,
                       np.where(~none & (D.haut > 90 / z) & ((u > 0.9) | (D.haut > 145 / z)) | none & (u > 0.9), top, mid_h))
    A, B = (np.lib.format.open_memmap(f"{a.out}_{k}.npy", mode="w+", dtype=np.uint8, shape=(len(D), n, n, 3)) for k, n in (("machine", SIDE), ("ombre", shadow.SIZE)))
    ok, i = np.zeros((2, len(D)), bool), 0
    with mp.get_context("spawn").Pool(a.workers) as p:
        for pairs in p.imap(cut, [(a.work, g.to_dict("records"), z) for _, g in D.groupby("file")], chunksize=8):
            for im, view in pairs:
                if im is not None and im.shape[:2] == (SIDE, SIDE):
                    A[i], ok[0, i] = im, True
                if view is not None:
                    B[i], ok[1, i] = view, True
                i += 1
    A.flush()
    B.flush()
    base, mid, g = 1 / np.sqrt(D.groupby("file").id.transform("size")), (shadow.SIZE - 1) / 2, np.array([shadow.scale(h, z) for h in D.hv])
    wm, ws = (base * D.niveau.map(dict(deux=1.0, ombre=o, machine=m, presente=0.8, absente=1.0)) for o, m in ((2.0, 1.2), (1.2, 2.0)))  # l'erreur corrigée pèse double
    M = pd.DataFrame(dict(file=D.file, parc=D.lieu_id, annee=D.timestamp.str[:4], gsd=PIX, niveau=np.where(none, "absent", D.niveau), label=D.label,
                          x=SIDE / 2 - 0.5 + (D.X - D.sx) * z / PIX, y=SIDE / 2 - 0.5 - (D.Y - D.sy) * z / PIX, w=wm * ok[0]))
    S = pd.DataFrame(dict(file=D.file, scn=D.file, niveau=D.niveau, label=(D.label - D.az - 180) % 360, hauteur_vue=D.hv, x=mid + D.cote / g, y=mid - (D.haut - D.hv) / g,
                          w=ws * ok[1] * (D.bon | none)))
    for q in (M, S):
        q.loc[none, ["label", "x", "y"]] = np.nan
    S["w_hub"] = np.where(none | (D.niveau != "machine") | (D.nH >= 3), S.w, 0)
    M.loc[(M.x < 20) | (M.x > SIDE - 20) | (M.y < 20) | (M.y > SIDE - 20), "w"] = 0
    S.loc[(S.x < 16) | (S.x > shadow.SIZE - 16) | (S.y < 16) | (S.y > shadow.SIZE - 16), ["w", "w_hub"]] = 0
    for k, q in (("machine", M), ("ombre", S)):
        q.to_csv(f"{a.out}_{k}.csv", index=False, float_format="%.4f")
    print(len(D), D.niveau.value_counts().to_dict(), "| utiles : machine", int((M.w > 0).sum()), "ombre", int((S.w > 0).sum()))


def shaded(sc, engine, p, lean, sky):
    """Une vraie machine a une ombre. Rend vrai si ce moyeu possible en a une, ou si elle tomberait hors de l'image : on ne peut alors rien dire."""
    from eolien.search import covered
    for h in (95, 60):
        (e, n), foot, half = shadow_shift(*sky, h), p - lean * h, shadow.reach(sky[1], h)
        im = sc.chip(foot[0] + e, foot[1] + n, half)
        if im is None or not covered(sc, foot + [e, n], 30.0):
            return True
        v = shadow.view(sc.g, sc.within(*foot, (foot[0] + e, foot[1] + n), half), *sky, h)
        if engine.locate([v.warp(im)], shadow.GSD, kind="shadow_")[2][0] > 0.3:
            return True
    return False


def mine(job):
    """Fausses machines et fausses ombres d'une image : [(vignette ou None, vue redressée ou None, présence)]."""
    import cv2
    import rasterio

    from eolien import search
    folder, records, models, most = job
    cv2.setNumThreads(1)
    engine, out = Engine(models, threads=1), []
    for r in records:
        rng, s = np.random.default_rng(abs(hash(r["scene"])) % 2**32), settings(r)
        with rasterio.open(f"{folder}/{r['scene']}") as src:
            sc = _Scene(src, s)
            sc.load()
            lean, size = np.array(expected_shift(s)) / s.hub_height, np.array([sc.v.width, -sc.v.height]) * sc.g
            corner = np.array([sc.v.transform.c, sc.v.transform.f])
            sky = search.sun_over(sc, s, *(corner + size / 2))
            feet = [np.array(sc.to_grid.transform(p["lon"], p["lat"])) for p in read_positions(f"{folder}/{r['positions']}")]
            xy, w = search.sweep(sc, engine)
            hubs, seen, _ = search.refine(sc, engine, xy[search.spread(xy, w, 25.0)])
            hubs, seen = (v[search.spread(hubs, seen)] for v in (hubs, seen))
            spots, k = search.sweep_shadows(sc, engine, *sky) if sky else (np.zeros((0, 2)), np.zeros(0))
            spots, k = (v[search.spread(spots, k)] for v in (spots, k))
            feet += [q[0] for q in search.shadows(sc, engine, s, hubs).values()] if sky else []
            F = np.array(feet).reshape(-1, 2)

            def clear(p, move):
                """Loin de tout moyeu, ou de toute ombre, des machines connues : ``move`` par mètre de hauteur."""
                return all(np.hypot(*(p - F - h * move).T).min(initial=1e9) > 100 for h in (40, 80, 120))  # noqa: B023
            chance = [corner + size * rng.random(2) for _ in range(8)]
            n = len(out)
            for p, v in [*sorted(zip(hubs, seen, strict=True), key=lambda q: -q[1]), *[(q, 0.0) for q in chance if clear(q, lean)][:1]] if sky else []:
                if v and len(out) - n >= most:  # les plus trompeurs d'abord ; sinon une seule image remplirait la mémoire
                    continue
                im = sc.chip(*p, SIDE * PIX / 2 + 2) if clear(p, lean) and search.covered(sc, p, 60.0) and not shaded(sc, engine, p, lean, sky) else None
                if im is not None:
                    im = cv2.resize(im, None, fx=sc.g / PIX, fy=sc.g / PIX, interpolation=cv2.INTER_AREA if sc.g < PIX else cv2.INTER_CUBIC)
                    o = (im.shape[0] - SIDE) // 2
                    out.append((im[o:o + SIDE, o:o + SIDE], None, float(v), r["scene"]))
            if sky:
                (az, el), t = sky, np.radians(sky[0])
                away = -np.array([np.sin(t), np.cos(t)]) / np.tan(np.radians(el))
                n = len(out)
                for p, v in [*sorted(zip(spots, k, strict=True), key=lambda q: -q[1]), *[(q, 0.0) for q in chance if clear(q, away)][:1]]:
                    if v and len(out) - n >= most:
                        continue
                    half, foot = shadow.reach(el, shadow.HEIGHT), p - shadow.HEIGHT * away
                    im = sc.chip(*p, half) if clear(p, away) and search.covered(sc, p, 60.0) else None
                    if im is not None and v < 0.8:  # au-delà, presque toujours la vraie ombre d'une machine qui manque aux listes
                        out.append((None, shadow.view(sc.g, sc.within(*foot, p, half), az, el, shadow.HEIGHT).warp(im), float(v), r["scene"]))
            sc.v.close()
    return out


def vides(a):
    L = pd.read_csv(a.lot)
    L = L.assign(lieu=L.scene.str.extract(r"(\d+)_\d+_rgb")[0].fillna(L.scene)).sample(frac=1, random_state=0).groupby("lieu").head(1).drop(columns="lieu").to_dict("records")
    with mp.get_context("spawn").Pool(a.workers) as p:
        R = sum(p.imap_unordered(mine, [(str(Path(a.lot).parent), L[k:k + 4], a.models, a.par_image) for k in range(0, len(L), 4)]), [])
    for k, name in ((0, "machine"), (1, "ombre")):
        q = [x for x in R if x[k] is not None]
        np.save(f"{a.out}_{name}.npy", np.stack([x[k] for x in q]))
        n, none = len(q), [np.nan] * len(q)
        d = dict(file=[x[3] for x in q], niveau="absent", presence=[round(x[2], 3) for x in q], label=none, x=none, y=none, w=[1.0 if x[2] else 0.5 for x in q])
        pd.DataFrame(d | (dict(parc="", annee="", gsd=PIX) if k == 0 else dict(hauteur_vue=shadow.HEIGHT, w=0.0, w_hub=d["w"]))).to_csv(f"{a.out}_{name}.csv", index=False)
        print(name, n, "lieux vides dont", sum(x[2] > 0 for x in q), "pris pour une éolienne")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "etiqueter", "empaqueter", "vides"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"), help="dossier de travail de 40_world_archive.py")
    ap.add_argument("--lot", help="manifeste des scènes, pour « lire » et « vides »")
    ap.add_argument("--models", default="src/eolien/weights")
    ap.add_argument("--lectures", help="sortie de l'étape précédente, sans extension")
    ap.add_argument("--zoom", type=float, default=1.0, help="« lire » et « empaqueter » : gros plan, pour les petites machines ; vignettes agrandies d'autant")
    ap.add_argument("--petites", action="store_true", help="« empaqueter » : seulement les moyeux à moins de 60 m, lus en gros plan")
    ap.add_argument("--par-image", type=int, default=20, help="« vides » : contre-exemples gardés par image, de chaque sorte")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    dict(lire=lire, etiqueter=etiqueter, empaqueter=empaqueter, vides=vides)[a.etape](a)
