"""La commande « eolien stopped », telle qu'elle sera livrée, dit-elle vrai ? (docs/protocole_solutions.md, essais 38 et 39)

    python scripts/113_judge_stopped.py lire --data vinddata.xlsx --passe historique.xlsx --work DOSSIER --part 0/4    # une photo par machine et par année -> CSV de « eolien run »
    eolien stopped DOSSIER/lu/*.csv --out DOSSIER/verdicts.csv                                                         # la commande jugée, sans rien d'autre
    python scripts/113_judge_stopped.py vignettes --work DOSSIER [--nettes DOSSIER_ESSAI_36/vues] ; puis oeil --work DOSSIER    # contrôle à l'aveugle ; montrer : docs/arretees_commande.jpg
    python scripts/113_judge_stopped.py juger                                                                         # sans image -> results/danemark_commande_bilan.json

Ajouter ``--essai 39`` partout pour la commande corrigée, sur les photos de 2019, 2023 et 2025 -> results/danemark_corrigee_*.

Photos Skråfoto (Klimadatastyrelsen) de 2017 et 2021, redressées au niveau du sol comme une orthophoto, à 50 cm. Registre : Energistyrelsen.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import threading
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import stopped
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READ, EYE, REPORT = (ROOT / "results" / f"danemark_commande_{f}" for f in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
REREAD, REEYE, REREPORT = (ROOT / "results" / f"danemark_corrigee_{f}" for f in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
TRIAL, YEARS, GSD, SIZE, MOST, LEAST, TRUE = 38, (2017, 2021), 0.5, 600, 60, 20, 45  # m par pixel ; pixels ; alertes regardées au plus ; au moins ; écart au vent vu à l'œil (degrés)

SHOWN = [(("570715000000017872", 2017), "de travers, sans doute à l'arrêt", "camion-grue au pied de la machine"), (("570715000000025907", 2021), "de travers, à vérifier", "une pale au sol ; deux voisines seulement"),
         (("570714700000003899", 2017), "de travers, à vérifier", "face au vent, mais lue à l'envers")]


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def seen_before():
    """Machines dont j'ai déjà regardé des photos."""
    d = pd.read_csv(ROOT / "results" / "danemark_disparues.csv", dtype={"gsrn": str})
    late = (pd.to_datetime(d.jour_apres) + pd.Timedelta(days=183)).dt.strftime("%Y-%m-%d")
    left = d.fin.notna() & (d.fin > d.jour_avant) & (d.fin <= late)
    alert = (d.moins_avant >= 0.5) & (d.plus_apres < 0.5)
    seen = set(d.gsrn[(alert & ~left) | ((d.moins_avant >= 0.5) & left & (d.fin <= d.jour_apres) & ~d.remplacee & ~alert)])
    if TRIAL == 39:  # et toutes celles regardées aux essais 34 et 38
        seen |= set(pd.read_csv(ROOT / "results" / "danemark_alertes_a_l_oeil.csv", dtype=str).gsrn) | set(pd.read_csv(ROOT / "results" / "danemark_commande_a_l_oeil.csv", dtype=str).id)
    return seen


def ground(P, item, x, y):
    """Photo redressée au sol, nord en haut : (image rouge-vert-bleu, angle de visée, direction de l'avion), ou None si le carré déborde de la photo."""
    import cv2
    import rasterio
    from rasterio.windows import Window
    to_pixel, C, (cols, rows) = P.camera(item["properties"])
    step = (np.arange(SIZE) - SIZE / 2 + 0.5) * GSD
    E, N = np.meshgrid(x + step, y - step)
    u, v = to_pixel(np.stack([E, N, np.full_like(E, P.GROUND)], -1))
    a, b, c, d = int(u.min()) - 8, int(v.min()) - 8, int(u.max()) + 8, int(v.max()) + 8
    slope = float(np.degrees(np.arctan2(np.hypot(x - C[0], y - C[1]), C[2] - P.GROUND)))
    if a < 0 or b < 0 or c > cols or d > rows or slope > P.SLOPE:
        return None
    w, h = (c - a) // 4, (d - b) // 4
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT="eolien-research/1.0", GDAL_HTTP_MAX_RETRY=3), rasterio.open("/vsicurl/" + item["assets"]["data"]["href"]) as s:
        raw = s.read((1, 2, 3), window=Window(a, b, c - a, d - b), out_shape=(3, h, w)).transpose(1, 2, 0)
    k, q = (c - a) / w, (d - b) / h
    im = cv2.remap(np.ascontiguousarray(raw), ((u - a + 0.5) / k - 0.5).astype("float32"), ((v - b + 0.5) / q - 0.5).astype("float32"), cv2.INTER_LINEAR)
    return im, slope, float(np.degrees(np.arctan2(C[0] - x, C[1] - y)) % 360)


def read(a):
    import cv2
    import rasterio
    from pyproj import Transformer

    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene, write
    D, P, (part, parts) = sibling("110_danish_alerts"), sibling("98_danish_photos"), map(int, a.part.split("/"))
    m = D.chosen(D.register(a.data, a.passe)[0], (YEARS[0], YEARS[-1]))
    m = m[~m.gsrn.isin(seen_before())].sample(frac=1, random_state=TRIAL).iloc[part::parts]
    m = m[:a.limit] if a.limit else m
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(m.x.to_numpy(), m.y.to_numpy())
    m = m.assign(lon=lon, lat=lat)
    for d in ("cat", "lu", "sol"):
        (a.work / d).mkdir(parents=True, exist_ok=True)
    engine, lock = Engine(threads=1), threading.Lock()

    def one(job):
        t, year = job
        out = a.work / "lu" / f"{t.gsrn}_{year}"
        if Path(f"{out}.report.json").exists():
            return "lue"
        try:
            found = P.photos(t.lon, t.lat, year, a.work / "cat")
            far = [np.hypot(*(np.array(i["properties"]["pers:perspective_center"][:2]) - (t.x, t.y))) for i in found]
            got = item = None
            for k in np.argsort(far)[:P.BEST]:
                item = found[k]
                if (got := ground(P, item, t.x, t.y)) is not None:
                    break
        except Exception as e:  # comptée, ne doit pas arrêter les autres
            return type(e).__name__
        if got is None:
            return "sans photo"
        im, slope, side = got
        tif = a.work / "sol" / f"{t.gsrn}_{year}.tif"
        half = SIZE * GSD / 2
        with rasterio.open(tif, "w", driver="GTiff", width=SIZE, height=SIZE, count=3, dtype="uint8", crs="EPSG:25832", transform=rasterio.transform.from_origin(t.x - half, t.y + half, GSD, GSD)) as s:
            s.write(im.transpose(2, 0, 1))
        with lock:
            rows, rep = process_scene(tif, [dict(id=t.gsrn, lon=t.lon, lat=t.lat)], engine, Settings(acquired=item["properties"]["datetime"], off_nadir=slope, view_azimuth=side))
        rep.scene = item["id"]
        write(rows, rep, out)
        cv2.imwrite(str(tif.with_suffix(".jpg")), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
        tif.unlink()
        return "lue"
    with cf.ThreadPoolExecutor(6) as ex:
        print(len(m), "machines", pd.Series(list(ex.map(one, [(t, y) for t in m.itertuples() for y in YEARS]))).value_counts().to_dict())


def sharp(a, r):
    """Vignette à 20 cm de la photo lue, prise dans ``--nettes`` ou téléchargée ; None si elle manque."""
    import cv2
    from pyproj import Transformer
    P, scene = sibling("98_danish_photos"), json.loads((a.work / "lu" / f"{r.id}_{r.annee}.report.json").read_text())["scene"]
    f = a.nettes / f"{r.id}_{scene}.jpg"
    if not f.exists():
        x, y = Transformer.from_crs(4326, 25832, always_xy=True).transform(r.lon, r.lat)
        im = P.chip(next(i for i in P.photos(r.lon, r.lat, r.annee, a.work / "cat") if i["id"] == scene), x, y, P.GROUND + 50)[0]
        if im is None:
            return None
        cv2.imwrite(str(f), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return cv2.imread(str(f))


def sheets(a):
    """Alertes et témoins mélangés, numérotés, sans rien qui les distingue. La clé reste à part, dans ``cle.csv``."""
    import cv2
    v = pd.read_csv(a.work / "verdicts.csv", dtype={"id": str})
    v["annee"] = v.acquired.str[:4].astype("Int64")
    v.to_csv(READ, index=False)
    alert, calm, check = (v[v.verdict == k] for k in (stopped.ALERT, stopped.FINE, stopped.CHECK))
    n = min(len(alert), MOST)
    both = pd.concat([alert.sample(n, random_state=82), calm.sample(n, random_state=82), check.sample(min(len(check), 24), random_state=82)]).sample(frac=1, random_state=82).reset_index(drop=True)
    with cf.ThreadPoolExecutor(8) as ex:  # la même photo, à sa finesse d'origine, pour mieux voir à l'œil
        fine = list(ex.map(lambda r: sharp(a, r), both.itertuples())) if a.nettes else [None] * len(both)
    tiles = []
    for k, r in enumerate(both.itertuples()):
        im = fine[k][95:545, 95:545] if fine[k] is not None else cv2.imread(str(a.work / "sol" / f"{r.id}_{r.annee}.jpg"))[210:390, 210:390]
        im = cv2.resize(im, (450, 450), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, str(k), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((450, 450, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(a.work / f"planche_{k // 12}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["id", "annee", "verdict", "wind_from_deg"]].to_csv(a.work / "cle.csv", index_label="n")
    print(len(both), "vignettes")


def eye(a):
    """``oeil.csv`` (n, direction du rotor vue à l'œil, vide si illisible) face à la clé."""
    e = pd.read_csv(a.work / "cle.csv", dtype={"id": str}).merge(pd.read_csv(a.work / "oeil.csv"), on="n", validate="1:1")
    e["de_travers"] = np.abs(diff(e.oeil.to_numpy(float), e.wind_from_deg.to_numpy())) >= TRUE
    lu = pd.concat([pd.read_csv(a.work / "lu" / f"{r.id}_{r.annee}.csv", dtype={"id": str})[["id", "p_front"]].assign(annee=r.annee) for r in e.itertuples()])
    e.merge(lu, on=["id", "annee"], validate="1:1").to_csv(EYE, index=False)


def judge():
    v, e = pd.read_csv(READ, dtype={"id": str}), pd.read_csv(EYE, dtype={"id": str})
    a, c, k = (e[e.verdict == x] for x in (stopped.ALERT, stopped.FINE, stopped.CHECK))
    out = dict(lectures=len(v), verdicts=v.verdict.value_counts().to_dict(), non_jugees=v.reason[v.verdict == stopped.UNJUDGED].value_counts().to_dict(), machines_signalees=int(v.id[v.verdict == stopped.ALERT].nunique()),
               jours=int(v.acquired[v.verdict == stopped.ALERT].str[:10].nunique()), alertes_regardees=len(a), alertes_vraies=int(a.de_travers.sum()), alertes_illisibles=int(a.oeil.isna().sum()),
               temoins=len(c), temoins_de_travers=int(c.de_travers.sum()), a_verifier_regardees=len(k), a_verifier_vraies=int(k.de_travers.sum()))
    first = 82 if TRIAL == 38 else 84
    out |= {f"critere_{first}": bool(len(a) >= LEAST and a.de_travers.mean() >= 0.9), f"critere_{first + 1}": bool(c.de_travers.mean() <= 0.05)}
    if TRIAL == 39:  # sans critère : la production du mois, puis ce qu'aurait donné la commande de l'essai 38
        made = pd.read_csv(ROOT / "results" / "danemark_alertes_lectures.csv", dtype={"gsrn": str})[["gsrn", "annee", "production"]].dropna()
        m = v.merge(made, left_on=["id", "annee"], right_on=["gsrn", "annee"])
        both = m[m.verdict == stopped.ALERT], m[m.verdict == stopped.FINE]
        out["production"] = {n: dict(connues=len(d), perte_de_20_pourcent=int((d.production < 0.8).sum())) for n, d in zip(("alertes", "pas_d_alerte"), both, strict=True)}
        back = k.merge(v[v.reason.fillna("").str.contains("envers") & (v.off_neighbours_deg.abs() >= stopped.NEXT)][["id", "annee"]], on=["id", "annee"])
        out["sans_la_correction"] = dict(alertes=len(a) + len(back), vraies=int(a.de_travers.sum() + back.de_travers.sum()))
    if TRIAL == 38:  # après coup : ce que la correction aurait gardé
        w = a.merge(v[["id", "annee", "off_wind_deg", "off_neighbours_deg"]], on=["id", "annee"])
        kept = w[(w[["off_wind_deg", "off_neighbours_deg"]].abs().max(axis=1) < stopped.FACING) | (w.p_front >= stopped.SURE)]
        out["apres_coup"] = dict(gardees=len(kept), vraies=int(kept.de_travers.sum()), fausses_au_sens_le_moins_sur=round(float(w.p_front[~w.de_travers].max()), 4))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


def picture(a):
    """Trois réponses de la commande, sur les photos de l'essai 38 -> docs/arretees_commande.jpg. Bleu : d'où vient le vent. Orange : direction lue."""
    from PIL import Image, ImageDraw, ImageFont
    v = pd.read_csv(READ, dtype={"id": str}).set_index(["id", "annee"])
    font, out = ImageFont.truetype("DejaVuSans-Bold.ttf", 16), Image.new("RGB", (3 * 420 + 20, 510), "white")
    for n, (key, verdict, more) in enumerate(SHOWN):
        t = v.loc[key]
        scene = json.loads((a.work / "lu" / f"{key[0]}_{key[1]}.report.json").read_text())["scene"]
        im = Image.open(a.nettes / f"{key[0]}_{scene}.jpg").crop((110, 110, 530, 530))
        d = ImageDraw.Draw(im)
        for angle, colour, at in ((t.wind_from_deg, (40, 110, 255), (55, 365)), (t.yaw_deg, (255, 130, 0), (130, 365))):
            u = np.array([np.sin(np.radians(angle)), -np.cos(np.radians(angle))])
            p, b, w = np.array(at) - 30 * u, np.array(at) + 30 * u, np.array([-u[1], u[0]])
            d.ellipse([at[0] - 36, at[1] - 36, at[0] + 36, at[1] + 36], fill="white")
            d.line([*p, *(b - 10 * u)], fill=colour, width=6)
            d.polygon([tuple(b), tuple(b - 17 * u + 10 * w), tuple(b - 17 * u - 10 * w)], fill=colour)
        out.paste(im, (n * 430, 0))
        day = t.acquired[:10].split("-")
        ImageDraw.Draw(out).multiline_text((n * 430 + 4, 426), f"{'/'.join(day[::-1])}, lue à {abs(t.off_wind_deg):.0f}° du vent\n« {verdict} »\n{more}", fill="black", font=font, spacing=5)
    out.save(ROOT / "docs" / "arretees_commande.jpg", quality=85)


def second():
    """Essai 39 : autres photos, autres fichiers, quinze alertes au moins."""
    global TRIAL, YEARS, LEAST, READ, EYE, REPORT
    TRIAL, YEARS, LEAST, READ, EYE, REPORT = 39, (2019, 2023, 2025), 15, REREAD, REEYE, REREPORT


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("lire", "vignettes", "oeil", "juger", "montrer"))
    for k in ("--data", "--passe", "--work", "--nettes"):
        ap.add_argument(k, type=Path)
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--limit", type=int, help="nombre de machines, pour un essai")
    ap.add_argument("--essai", type=int, choices=(38, 39), default=38)
    a = ap.parse_args()
    if a.essai == 39:
        second()
    judge() if a.cmd == "juger" else dict(lire=read, vignettes=sheets, oeil=eye, montrer=picture)[a.cmd](a)


if __name__ == "__main__":
    main()
