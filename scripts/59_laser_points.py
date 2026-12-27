"""Cinquième essai laser (docs/protocole_laser.md) : la photo et la machine dans le même nuage de points, en Espagne, en Flandre et au Luxembourg.

Ces relevés publics portent l'heure GPS de chaque point, et la couleur d'une photo prise pendant le même vol. Ils sont lus par morceaux dans le miroir
ouvert de Flai (https://github.com/flai-ai/open-lidar-data), sans compte. Dans l'ordre :

python scripts/53_open_satellite.py machines --work points   # positions des éoliennes (Overture Maps) -> turbines.parquet
python scripts/59_laser_points.py inventaire --work points   # machines couvertes et rôle de chacune -> data/laser_points_machines.csv
python scripts/59_laser_points.py points --work points       # part « examen » : points autour de la machine et photo -> pts/, ph/, couples.csv

Puis 49_laser_us_exam.py, avec --nom laser_points (Japon : 59_laser_japan.py, --nom laser_japon) : mesurer --jeu 8, heure --vol --debut 6 (Japon : -2),
lire, une fois par essai, comparer, et enfin :

python scripts/59_laser_points.py reunir --work points       # ajoute à results/laser_points.csv la source, les jours de vol et les anciennes marges
python scripts/59_laser_points.py aveugle --work points      # gros désaccords, à regarder sans savoir quelle direction vient de l'outil
python scripts/59_laser_points.py bilan                      # chiffres publiés, sans image -> results/laser_points_bilan.json

Vraies orientations de la part « apprentissage », dans un autre dossier : points --role apprentissage, mesurer, heure, comparer et reunir avec --nom laser_apprentissage, puis :

python scripts/59_laser_points.py orientations --work train --nom laser_apprentissage   # -> data/laser_points_orientations.csv
"""

import argparse
import datetime as dt
import hashlib
import importlib
import json
import re
import signal
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import numpy as np
import pandas as pd
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
SEAU = "https://open-lidar-data.s3.eu-central-1.amazonaws.com/"
# dossier, projection, nom des dalles, unité du nom et côté (m), le nom donne-t-il le bord nord (sinon le bord sud)
SOURCES = dict(espagne=("ES/CNIG/Lidar_2022-2025", 25830, r"_(?:ARA|EXT)_(\d{3})-(\d{4})_", 1000, 1000, True),
               canaries=("ES/CNIG/Lidar_2022-2025_epsg4083", 4083, r"_CANAR_(\d{3})-(\d{4})_", 1000, 1000, True),
               flandre=("BE/EODaS/LiDAR_DHMV_II-2013-2015", 31370, r"_(\d+)_(\d+)\.copc", 1, 500, False),
               luxembourg=("LU/Gouvernement_LUX/Lidar_2019", 2169, r"_(\d+)_(\d+)_EPSG", 1, 500, True))
MACHINES, JUGEMENTS = Path("data/laser_points_machines.csv"), Path("data/laser_points_jugements.csv")
ORIENTATIONS = Path("data/laser_points_orientations.csv")
NEAR, COTE, PIXEL = 100, 260, 0.5  # rayon gardé autour d'une machine, côté de la photo, taille du pixel (m)


def role(lon, lat):
    """Case de 0,1° d'une machine et rôle de toute cette case, fixé une fois pour toutes : apprentissage (la moitié), examen, ou réserve jamais ouverte."""
    case = f"{np.floor(lat * 10):.0f}_{np.floor(lon * 10):.0f}"
    return case, ("examen", "reserve", "apprentissage", "apprentissage")[hashlib.sha256(case.encode()).digest()[0] % 4]


def us():
    return importlib.import_module("48_laser_us_data")


def liste(prefixe):
    K, tok = [], {}
    while True:
        r = us().get(SEAU, params={"list-type": 2, "prefix": prefixe, **tok}).text
        K += re.findall(r"<Key>([^<]+)</Key>", r)
        m = re.search(r"<NextContinuationToken>([^<]+)", r)
        if not m:
            return K
        tok = {"continuation-token": m[1]}


def dalles(s):
    """Fichiers d'une source, rangés par coin sud-ouest de dalle. Plusieurs vols peuvent couvrir la même."""
    dossier, _, nom, unite, cote, nord = SOURCES[s]
    D = {}
    for k in liste(f"data/{dossier}/copc/"):
        if m := re.search(nom, k):
            D.setdefault((int(m[1]) * unite, int(m[2]) * unite - cote * nord), []).append(k)
    return D


def autour(x, y, cote, d):
    return {((x + i) // cote * cote, (y + j) // cote * cote) for i in (-d, 0, d) for j in (-d, 0, d)}


def inventaire(a):
    T, L = pd.read_parquet(a.work / "turbines.parquet"), []
    with ThreadPoolExecutor(4) as ex:
        for s, D in zip(SOURCES, ex.map(dalles, SOURCES)):
            _, epsg, _, _, cote, _ = SOURCES[s]
            x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(T.lon.to_numpy(), T.lat.to_numpy())
            t = T.assign(x=x, y=y)[np.isfinite(x) & np.isfinite(y)]
            t = t[[all(q in D for q in autour(u, v, cote, COTE / 2)) for u, v in zip(t.x, t.y)]]
            L.append(t.assign(source=s, fichiers=[" ".join(sorted(k.rsplit("/", 1)[1] for q in autour(u, v, cote, COTE / 2) for k in D[q])) for u, v in zip(t.x, t.y)]))
    M = pd.concat(L, ignore_index=True)
    M["case"], M["role"] = zip(*[role(u, v) for u, v in zip(M.lon, M.lat)])
    M.to_csv(a.work / "machines.csv", index=False)
    M.round(dict(lon=6, lat=6))[["id", "source", "lon", "lat", "case", "role"]].to_csv(MACHINES, index=False)
    print(M.groupby(["source", "role"]).agg(machines=("id", "size"), cases=("case", "nunique")).to_string())


def lire_dalles(w, epsg, dossier):
    """Points du carré de la photo : est, nord et altitude, heure GPS, couleurs."""
    import laspy

    def bloquee(*_):
        raise TimeoutError("lecture bloquée")

    signal.signal(signal.SIGALRM, bloquee)  # laspy attend sans fin quand une connexion se perd
    L, d = [], COTE / 2
    for f in w.fichiers.split():
        for essai in range(4):
            signal.alarm(120)
            try:
                with laspy.CopcReader.open(f if f.startswith("https:") else f"{SEAU}data/{dossier}/copc/{quote(f)}") as r:
                    a, b = np.maximum([w.x - d, w.y - d], r.header.mins[:2]), np.minimum([w.x + d, w.y + d], r.header.maxs[:2])
                    p = r.query(laspy.copc.Bounds(mins=a, maxs=b)) if (a < b).all() else []  # quatre dalles d'Aragon sont dans le fuseau 31, pas dans le 30
                break
            except Exception:  # coupure du réseau : on recommence
                if essai == 3:
                    raise
            finally:
                signal.alarm(0)
        if len(p):
            couleurs = [p.red, p.green, p.blue] if "red" in p.point_format.dimension_names else 3 * [np.zeros(len(p))]
            L.append(np.c_[p.x - w.x, p.y - w.y, p.z, p.gps_time, *couleurs].astype(float))
    return np.concatenate(L) if L else np.empty((0, 7))


def au_sol(P, machines):
    """Points qui ne sont pas sur une machine. Au Luxembourg, les points des pales portent la couleur de la pale à sa vraie place : la photo donnerait la réponse."""
    from scipy.ndimage import minimum_filter

    n = COTE // 10
    c, r = np.clip((P[:, 0] + COTE / 2) // 10, 0, n - 1).astype(int), np.clip((P[:, 1] + COTE / 2) // 10, 0, n - 1).astype(int)
    sol = pd.Series(P[:, 2]).groupby(r * n + c).quantile(0.05).reindex(range(n * n), fill_value=np.inf).to_numpy().reshape(n, n)
    haut = P[:, 2] - minimum_filter(sol, 3, mode="nearest")[r, c] > 12
    pres = (np.hypot(P[:, None, 0] - machines[:, 0], P[:, None, 1] - machines[:, 1]) < NEAR).any(1)  # loin de toute machine, un arbre reste un arbre
    return P[~(haut & pres)]


def photo(P):
    """Couleur moyenne des points de chaque case de 50 cm ; une case vide prend celle de la case remplie la plus proche."""
    from scipy.ndimage import distance_transform_edt

    n = round(COTE / PIXEL)
    c, r = np.clip((P[:, 0] + COTE / 2) / PIXEL, 0, n - 1).astype(int), np.clip((COTE / 2 - P[:, 1]) / PIXEL, 0, n - 1).astype(int)
    N, C = np.bincount(r * n + c, minlength=n * n), P[:, 4:] / (257 if P[:, 4:].max() > 255 else 1)
    im = np.stack([np.bincount(r * n + c, C[:, k], n * n) / np.maximum(N, 1) for k in range(3)]).reshape(3, n, n)
    i, j = distance_transform_edt((N == 0).reshape(n, n), return_distances=False, return_indices=True)
    return im[:, i, j].round().clip(0, 255).astype(np.uint8), float((N > 0).mean())


def une(job):
    w = job[1]
    return couples(*job, lire_dalles(w, SOURCES[w.source][1], SOURCES[w.source][0]))


def couples(work, w, voisines, P):
    """Mêmes points que pour les essais précédents : plus de 15 m du sol, plus près de la machine que de toute autre, dans un repère au nord vrai."""
    import rasterio
    from rasterio.transform import from_origin

    epsg, i, h = SOURCES[w.source][1], f"{w.source.replace('/', '-')}_{w.id[:13]}", np.hypot(P[:, 0], P[:, 1])
    if (h < 15).sum() < 5:
        return []
    im, rempli = photo(au_sol(P, np.r_[[[0, 0]], voisines]))
    xn, yn = Transformer.from_crs(4326, epsg, always_xy=True).transform(w.lon, w.lat + 1e-3)
    t = np.arctan2(xn - w.x, yn - w.y)  # le nord de la grille n'est pas le nord vrai
    turn, sol = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]]), np.percentile(P[h < 15][:, 2], 5)
    Q = np.c_[P[:, :2] @ turn, P[:, 2:4]][(P[:, 2] - sol > 15) & (h < NEAR)]
    for v in voisines @ turn:
        Q = Q[np.hypot(Q[:, 0], Q[:, 1]) < np.hypot(*(Q[:, :2] - v).T)]
    j, C, rng = np.floor((Q[:, 3] + 1e9 - 18) / 86400), [], np.random.default_rng(0)
    for d in np.unique(j):  # un couple par jour de vol
        q, jour = Q[j == d], str((dt.datetime(1980, 1, 6) + dt.timedelta(days=float(d))).date())
        if len(q) < 25 or q[0, 3] < 1e7:  # trop peu de points, ou heure GPS sans la date
            continue
        q = q if len(q) <= 20000 else q[rng.choice(len(q), 20000, replace=False)]
        np.save(work / "pts" / f"{i}_{jour}.npy", np.r_[[[sol, 0, 0, us().gps0(jour)]], q])
        with rasterio.open(work / "ph" / f"{i}_{jour}.tif", "w", driver="GTiff", width=im.shape[2], height=im.shape[1], count=3, dtype="uint8", crs=f"EPSG:{epsg}",
                           transform=from_origin(w.x - COTE / 2, w.y + COTE / 2, PIXEL, PIXEL)) as s:
            s.write(im)
        C.append(dict(id=f"{i}_{jour}", machine=w.id, source=w.source, case=w.case, lon=w.lon, lat=w.lat, x=w.x, y=w.y, jour=jour, rempli=round(rempli, 2), tags=""))
    return [c | dict(jours=len(C)) for c in C]


def points(a):
    from scipy.spatial import cKDTree

    for d in ("pts", "ph"):
        (a.work / d).mkdir(exist_ok=True)
    M, T, J = pd.read_csv(a.work / "machines.csv"), pd.read_parquet(a.work / "turbines.parquet"), []
    for s, m in M[M.role == a.role].groupby("source"):
        E = np.c_[Transformer.from_crs(4326, SOURCES[s][1], always_xy=True).transform(T.lon.to_numpy(), T.lat.to_numpy())]
        E = E[np.isfinite(E).all(1)]
        near = cKDTree(E).query_ball_point(m[["x", "y"]].to_numpy(), 2 * NEAR)
        for r, k in zip(m.to_dict("records"), near):
            v = E[k] - [r["x"], r["y"]]
            J.append((a.work, SimpleNamespace(**r), v[np.hypot(*v.T) > 8]))
    with ProcessPoolExecutor(a.processus) as ex:
        C = pd.DataFrame([r for q in ex.map(une, J) for r in q]).sort_values("id")
    C.to_csv(a.work / "couples.csv", index=False)
    C[["id", "lon", "lat", "tags"]].to_csv(a.work / "eoliennes.csv", index=False)
    print(len(J), "machines ;", C.groupby("source").agg(couples=("id", "size"), machines=("machine", "nunique"), cases=("case", "nunique"), rempli=("rempli", "median")).to_string())


def reunir(a):
    """Complète results/<nom>.csv, pour que tout le bilan se refasse sans image. ``jours_proches`` : jours de vol dont un passage laser tombe à 10 minutes de la photo."""
    E = importlib.import_module("49_laser_us_exam")
    f, c = E.RESULTS / f"{a.nom}.csv", pd.read_csv(a.work / "couples.csv").drop_duplicates("id").set_index("id")
    p, h = pd.read_csv(E.RESULTS / f"{a.nom}_passages.csv"), pd.read_csv(a.work / "heures.csv").set_index("id")
    d = pd.read_csv(f, usecols=lambda k: k not in ("machine", "source", "carre", "jours", "jours_proches") and not k.startswith(("ancienne", "nettete")))
    p = p[p.id.isin(h.index)]
    proche = (((p.utc - p.id.map(h.utc)).abs() * 60).groupby(p.id).min().round() <= 10).groupby(c.machine).sum()
    c["source"] = c.source if "source" in c else "japon"
    c["carre"] = c.source + "_" + (c.x // 2000).astype(int).astype(str) + "_" + (c.y // 2000).astype(int).astype(str)
    d = d.join(c[["machine", "source", "carre", "jours"]], on="id").assign(jours_proches=lambda t: t.machine.map(proche))
    for e in [k for k in E.ESSAIS if f"lu_{k}" in d]:
        r = pd.read_csv(a.work / f"lu_{e}.csv").set_index("id")[["ancienne", "nettete"]]
        d = d.join(r.rename(columns=lambda k, e=e: f"{k}_{e}"), on="id")
    d.to_csv(f, index=False)


def principal(d):
    """Ensemble principal du protocole : photo et laser à 10 minutes au plus, un seul jour de vol possible, passages d'accord à 10° près."""
    return (d.minutes <= 10) & (d.jours_proches == 1) & (d.etalement <= 10)


def orientations(a):
    """Vérité laser prête à l'emploi. ``meme_instant`` : règle de l'ensemble principal, la photo montre la machine comme le laser l'a mesurée. ``vol_utc`` : heure
    à donner à l'outil (celle du passage de l'avion, à défaut celle de l'ombre). ``ecart_passages`` : plus grand écart entre la direction retenue et un passage
    laser à 10 minutes au plus de la photo ; grand, la machine tournait pendant le vol."""
    E = importlib.import_module("49_laser_us_exam")
    d = pd.read_csv(E.RESULTS / f"{a.nom}.csv")
    p = E.valables(pd.read_csv(E.RESULTS / f"{a.nom}_passages.csv")).merge(d[["id", "photo_utc", "laser"]], on="id")
    p = p[((p.utc - p.photo_utc).abs() * 60).round() <= 10]
    d["ecart_passages"] = d.id.map(E.turn(p.azimut, p.laser).abs().groupby(p.id).max().round(1))
    d["meme_instant"], d["vol_utc"] = principal(d).astype(int), d.id.map(pd.read_csv(a.work / "heures.csv").set_index("id").utc_vol)
    d[["id", "machine", "source", "lon", "lat", "jour", "photo_utc", "vol_utc", "minutes", "laser", "etalement", "ecart_passages", "rayon", "moyeu", "meme_instant"]].sort_values("id").to_csv(ORIENTATIONS, index=False)
    print(d.groupby("source").meme_instant.agg(["size", "sum"]).to_string())


def aveugle(a):
    """Désaccords de plus de 30° de l'ensemble principal : la photo, et les deux directions sans dire laquelle vient de l'outil -> aveugle/ ; la clé n'est lue qu'au bilan."""
    import rasterio
    from PIL import Image, ImageDraw

    E = importlib.import_module("49_laser_us_exam")
    (a.work / "aveugle").mkdir(exist_ok=True)
    d, K = pd.read_csv(E.RESULTS / f"{a.nom}.csv"), []
    for e in ("complet", "seule"):
        K.append(d[principal(d) & (d[f"statut_{e}"] == "ok") & (d[f"ecart_{e}"].abs() > 30)].assign(essai=e, lu=lambda t, e=e: t[f"lu_{e}"])[["id", "essai", "lu", "laser"]])
    K = pd.concat(K).assign(lu=lambda t: t.lu.round(-1)).drop_duplicates(["id", "lu"]).sample(frac=1, random_state=0).reset_index(drop=True)
    for q in K.itertuples():
        with rasterio.open(a.work / "ph" / f"{q.id}.tif") as f:
            im = Image.fromarray(np.moveaxis(f.read()[:3], 0, 2)).crop((100, 100, 420, 420)).resize((640, 640), Image.Resampling.BICUBIC)
        P = Image.new("RGB", (1290, 640), "white")
        P.paste(im, (0, 0))
        g = ImageDraw.Draw(im)
        melange = hashlib.sha256(f"{q.id}{q.essai}".encode()).digest()[0] % 2
        for k, c in zip((q.lu, q.laser) if melange else (q.laser, q.lu), ("red", "cyan")):
            u = np.array([np.sin(np.radians(k)), -np.cos(np.radians(k))])
            b, v = 320 + 170 * u, np.array([-u[1], u[0]])
            g.line([*(320 + 60 * u), *b], fill=c, width=3)
            g.polygon([tuple(b + 18 * u), tuple(b + 8 * v), tuple(b - 8 * v)], fill=c)
        P.paste(im, (650, 0))
        ImageDraw.Draw(P).text((8, 8), str(q.Index), fill="yellow")
        P.save(a.work / "aveugle" / f"{q.Index:03d}.png")
        K.loc[q.Index, "rouge"] = "outil" if melange else "laser"
    K.to_csv(a.work / "aveugle" / "cle.csv", index_label="n")
    print(len(K), "images")


def bilan(a):
    E = importlib.import_module("49_laser_us_exam")
    d = pd.concat([pd.read_csv(f) for n in ("laser_points", "laser_japon") if (f := E.RESULTS / f"{n}.csv").exists()], ignore_index=True)
    main, rng, essais = principal(d), np.random.default_rng(0), [e for e in E.ESSAIS if f"statut_{e}" in d]

    def mesures(A):
        """A : une ligne par couple, colonnes acceptée, écart, marge et ancienne marge."""
        x, m, avant = A[A[:, 0] == 1, 1:].T
        net = m < 10  # lectures nettes : la plus petite des nouvelles marges

        def part(v):
            return v.mean() if len(v) else np.nan

        return dict(acceptees=len(x) / max(len(A), 1), mediane=np.median(x), p90=np.quantile(x, 0.9), plus_de_30=part(x > 30), inversions=part(x > 90), sous_marge=part(x <= m),
                    sous_marge_nettes=part(x[net] <= m[net]), sous_marge_autres=part(x[~net] <= m[~net]), sous_ancienne=part(x <= avant), sous_ancienne_nettes=part(x[net] <= avant[net]),
                    sous_ancienne_autres=part(x[~net] <= avant[~net]), marge=part(m), ancienne=part(avant)) if len(x) else dict(acceptees=0.0)

    def net4(v):
        return None if np.isnan(v) else round(float(v), 4)

    def resume(g, e):
        A = np.c_[g[f"statut_{e}"] == "ok", g[f"ecart_{e}"].abs(), g[f"marge90_{e}"], g[f"ancienne_{e}"]].astype(float)
        x, m, _ = A[A[:, 0] == 1, 1:].T
        P = list(g.groupby("carre").indices.values())
        r = dict(couples=len(g), machines=int(g.machine.nunique()), carres=len(P), acceptees=len(x), nettes=int((m < 10).sum()), plus_de_30=int((x > 30).sum()), inversions=int((x > 90).sum()))
        T = pd.DataFrame([mesures(A[np.concatenate([P[k] for k in rng.integers(len(P), size=len(P))])]) for _ in range(a.tirages)])
        r["mesures"] = {k: net4(v) for k, v in mesures(A).items()}
        r["intervalle_95"] = {k: [net4(v) for v in T[k].quantile([0.025, 0.975])] for k in T}
        return r

    q = pd.concat([pd.read_csv(f) for n in ("laser_points", "laser_japon") if (f := E.RESULTS / f"{n}_passages.csv").exists()])
    q = E.valables(q)
    q = q.merge(q, on="id").query("utc_y > utc_x and utc_y - utc_x <= 1 / 6")
    ecart = E.turn(q.azimut_x, q.azimut_y).abs()
    B = dict(couples=len(d), principal=int(main.sum()), passages_en_desaccord=int((d.etalement > 10).sum()), jour_ambigu=int(((d.minutes <= 10) & (d.jours_proches > 1)).sum()),
             laser_contre_laser=dict(couples=len(q), mediane=round(float(ecart.median()), 2), p90=round(float(ecart.quantile(0.9)), 2), plus_de_10=int((ecart > 10).sum())))
    for e in essais:
        B[e] = dict(principal=resume(d[main], e), hors_principal=resume(d[~main], e), par_source={k: resume(g, e) for k, g in d[main].groupby("source")},
                    par_rayon={str(k): resume(g, e) for k, g in d[main].groupby(pd.cut(d.rayon, E.RAYONS, right=False), observed=True)})
        refus, petites = d[main & (d[f"statut_{e}"] != "ok")][f"ecart_{e}"].abs(), d[main & (d.rayon < 18) & (d[f"statut_{e}"] == "ok")][f"ecart_{e}"].abs()
        B[e]["refus"] = dict(couples=len(refus), justes_a_10=int((refus <= 10).sum()), plus_de_30=int((refus > 30).sum()))
        B[e]["pales_de_moins_de_18_m"] = dict(couples=int((main & (d.rayon < 18)).sum()), acceptees=len(petites), mediane=round(float(petites.median()), 2))
    J = pd.read_csv(JUGEMENTS).set_index("id").juste
    for e in ("complet", "seule"):  # gros désaccords regardés à l'aveugle : qui avait raison ?
        B[e]["controle_a_l_oeil"] = d[main & (d[f"statut_{e}"] == "ok") & (d[f"ecart_{e}"].abs() > 30)].id.map(J).value_counts().to_dict()
    avec, sans = ({e: B[e]["principal"]["mesures"] for e in essais}[k] for k in ("complet", "seule"))
    B["criteres"] = {"1 mediane": avec["mediane"] <= 3 and sans["mediane"] <= 3, "2 plus de 30°": avec["plus_de_30"] <= 0.03 and sans["plus_de_30"] <= 0.04,
                     "3 sous la marge": min(avec["sous_marge"], sans["sous_marge"]) >= 0.87, "4 par classe": min(avec["sous_marge_nettes"], avec["sous_marge_autres"]) >= 0.83,
                     "5 acceptees": avec["acceptees"] >= 0.75}
    (E.RESULTS / "laser_points_bilan.json").write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in B.items() if k not in E.ESSAIS}, ensure_ascii=False))
    for e in essais:
        print(e, B[e].get("controle_a_l_oeil", ""), pd.DataFrame({k: {**{m: r[m] for m in ("couples", "acceptees", "plus_de_30", "inversions")}, **{m: r["mesures"][m] for m in ("mediane", "p90", "sous_marge", "sous_ancienne")}}
                               for k, r in [("principal", B[e]["principal"]), *B[e]["par_source"].items(), *B[e]["par_rayon"].items()]}).T.round(2).to_string(), sep="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["inventaire", "points", "reunir", "aveugle", "bilan", "orientations"])
    ap.add_argument("--work", type=Path, default=Path("points"))
    ap.add_argument("--nom", default="laser_points", help="début du nom des fichiers de results/ (laser_japon : photos japonaises)")
    ap.add_argument("--tirages", type=int, default=500, help="tirages au sort de carrés de 2 km, pour les intervalles")
    ap.add_argument("--role", choices=["examen", "apprentissage", "reserve"], default="examen", help="la réserve ne s'ouvre qu'une fois, pour juger une version future")
    ap.add_argument("--processus", type=int, default=8)
    a = ap.parse_args()
    globals()[a.etape](a)
