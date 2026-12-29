"""Taïwan : l'image désigne les éoliennes de travers, d'autres vols les confirment (docs/protocole_solutions.md, essai 53).

    pip install pandas scipy opencv-python-headless requests
    python scripts/128_taiwan_askew.py choisir --work DOSSIER                                 # positions d'OpenStreetMap -> data/taiwan_eoliennes.csv
    python scripts/128_taiwan_askew.py lire --work DOSSIER --part 0/4 --minutes 1.8           # photos annuelles ; se relance -> DOSSIER/annuel_0.csv
    python scripts/128_taiwan_askew.py designer --work DOSSIER                                # -> results/taiwan_lectures.csv.gz, results/taiwan_designees.csv
    python scripts/128_taiwan_askew.py lire --reserve --work DOSSIER --part 0/4               # fonds au 1/5000, seulement après avoir publié la liste -> DOSSIER/reserve_0.csv
    python scripts/128_taiwan_askew.py confirmer --work DOSSIER                               # -> results/taiwan_reserve.csv.gz
    python scripts/128_taiwan_askew.py juger                                                  # sans image -> results/taiwan_bilan.json

Photos : 內政部國土測繪中心 (NLSC), service WMTS ouvert sans inscription. Positions : © OpenStreetMap, ODbL.
"""
import argparse
import concurrent.futures as cf
import functools
import json
import math
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "data" / "taiwan_eoliennes.csv"
READ, PICKED, RESERVE, REPORT = (ROOT / "results" / f"taiwan_{f}" for f in ("lectures.csv.gz", "designees.csv", "reserve.csv.gz", "bilan.json"))
YEARLY = [f"PHOTO{y}" for y in range(2014, 2026)] + ["PHOTO2"]
MAPS = [f"TOPO05KPHOTO_{y:03d}" for y in range(97, 116)]
SEEN = (24.591751, 120.715477)  # la seule machine regardée avant d'écrire la règle, pour savoir si les photos se lisent
ZOOM, HALF = 19, 64  # 27 cm par point ; demi-côté de la vignette (m)
NEAR, PEERS = 3000, 3  # voisines à moins de (m) ; combien il en faut
CONF, SUN = 0.8, 6  # lecture nette ; écart d'ombre permis entre voisines (degrés) : même vol, à une dizaine de minutes près
AGREE, STOPPED = 20, 45  # voisines d'accord ; au-delà, arrêt ou mauvaise lecture
DATES, SIDE, ASKEW, STRONG = 5, 0.8, 7, 8  # vols ; part du même côté ; écart médian ; écart d'une machine à nommer


def grid(lat, lon, z=ZOOM):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def scale(lat, z=ZOOM):
    return 156543.034 * math.cos(math.radians(lat)) / 2 ** z


@functools.cache
def session(_):
    import requests
    s = requests.Session()  # une connexion gardée ouverte par fil : deux fois plus rapide
    s.headers["User-Agent"] = "eolien-research/1.0"
    return s


def tile(layer, x, y):
    import cv2
    u = f"https://wmts.nlsc.gov.tw/wmts/{layer}/default/GoogleMapsCompatible/{ZOOM}/{y}/{x}"
    for k in range(3):
        try:
            r = session(threading.get_ident()).get(u, timeout=25)
            r.raise_for_status()
            b = r.content
            return cv2.imdecode(np.frombuffer(b, np.uint8), 1) if b else None
        except OSError:
            time.sleep(1 + k)
    return None


def empty(im):
    return im is None or im.std() < 4


def flat(im):
    return ((im.min(2) > 250) | (im.max(2) < 4)).mean()


def shadow(im, gsd):
    """Direction où tombe l'ombre du mât : la ligne la plus sombre, face à ses deux côtés, depuis un pied cherché à 8 m près."""
    from scipy.ndimage import map_coordinates
    g = im.astype("float32").mean(2)
    g = np.clip((g - np.median(g)) / (1.48 * np.median(np.abs(g - np.median(g))) + 3), -3, 3)
    h, t = im.shape[0] / 2, np.arange(6, 46, 1.5)
    o = np.array([(x, y) for x in range(-8, 9, 2) for y in range(-8, 9, 2)], float)
    a = np.radians(np.arange(0, 360, 2))
    u, v = np.sin(a)[:, None, None], -np.cos(a)[:, None, None]

    def line(s):
        x, y = o[None, :, :1] + u * t + v * s, o[None, :, 1:] + v * t - u * s
        return map_coordinates(g, [h + y / gsd, h + x / gsd], order=1, mode="nearest")
    m, s = line(0), np.minimum(line(4.5), line(-4.5))
    q = np.clip(s - m, -1, 1.5).mean(2)
    i = int(np.argmax(q.max(1)))
    return i * 2, float(q.max())


def choose(a):
    """Toutes les éoliennes d'OpenStreetMap à Taïwan qui ont trois voisines à moins de 3 km, sauf celle déjà regardée."""
    from scipy.spatial import cKDTree
    o = json.loads((a.work / "osm_eol.json").read_text("utf-8"))
    d = pd.DataFrame([(int(i), v[0], v[1], v[2].get("ref") or v[2].get("name") or "") for i, v in o.items()], columns=["id", "lat", "lon", "nom"]).sort_values("id")
    d["x"], d["y"] = (d.lon * 111320 * np.cos(np.radians(24))).round(1), (d.lat * 110800).round(1)
    d = d[np.hypot(d.x - SEEN[1] * 111320 * np.cos(np.radians(24)), d.y - SEEN[0] * 110800) > 60]
    keep, t = [], cKDTree(d[["x", "y"]])
    for i, n in enumerate(t.query_ball_point(d[["x", "y"]], 40)):
        keep.append(min(n) == i)
    d = d[keep]
    n = cKDTree(d[["x", "y"]]).query_ball_point(d[["x", "y"]], NEAR, return_length=True) - 1
    d = d[n >= PEERS]
    d.to_csv(LIST, index=False)
    print(len(d), "éoliennes")


def read(a):
    import cv2

    from eolien.engine import Engine
    end, (part, parts), kind = time.time() + 60 * a.minutes, map(int, a.part.split("/")), "reserve" if a.reserve else "annuel"
    layers, d, out = MAPS if a.reserve else YEARLY, pd.read_csv(LIST), a.work / f"{kind}_{part}.csv"
    if a.reserve:
        s = pd.read_csv(PICKED)
        s = d[d.id.isin(s[s.designee].id)]
        d = d[[bool((np.hypot(s.x - x, s.y - y) <= NEAR).any()) for x, y in zip(d.x, d.y, strict=True)]]
    d = d.iloc[part::parts]
    done = set(pd.read_csv(out).id) if out.exists() else set()
    E, views = Engine(threads=1), a.work / f"vues_{kind}"
    views.mkdir(exist_ok=True)
    n = 0
    with cf.ThreadPoolExecutor(3) as ex:
        for m in d[~d.id.isin(done)].itertuples():
            if time.time() > end:
                break
            (px, py), gsd = grid(m.lat, m.lon), scale(m.lat)
            h = round(HALF / gsd)
            cx, cy = int(px // 256), int(py // 256)
            got, last = [], None
            here = [] if empty(tile("PHOTO2", cx, cy)) else layers  # en mer : pas de photo
            for la, im in zip(here, ex.map(lambda la: tile(la, cx, cy), here), strict=True):  # noqa: B023
                if empty(im) or (last is not None and np.abs(im.astype(int) - last).mean() < 6):
                    continue  # rien ici, ou la même photo que l'année d'avant
                got.append(la)
                last = im.astype(int)
            box = [(x, y) for x in range(int((px - h) // 256), int((px + h) // 256) + 1) for y in range(int((py - h) // 256), int((py + h) // 256) + 1)]
            jobs = [(la, x, y) for la in got for x, y in box]
            chips = {la: np.zeros((2 * h, 2 * h, 3), np.uint8) for la in got}
            for (la, x, y), im in zip(jobs, ex.map(lambda j: tile(*j), jobs), strict=True):
                if im is not None:
                    X, Y = round(x * 256 - px + h), round(y * 256 - py + h)
                    x0, y0, x1, y1 = max(X, 0), max(Y, 0), min(X + 256, 2 * h), min(Y + 256, 2 * h)
                    chips[la][y0:y1, x0:x1] = im[y0 - Y:y1 - Y, x0 - X:x1 - X]
            chips = {la: im for la, im in chips.items() if flat(im) < 0.3}
            rows = [dict(id=m.id, couche="", lu=np.nan, confiance=0, presence=0, ombre=np.nan, nettete=0)]
            if chips:
                r = E.predict(list(chips.values()), gsd)
                for (la, im), u, c, p in zip(chips.items(), r["yaw"], r["conf"], r["presence"], strict=True):
                    s, q = shadow(im, gsd)
                    rows.append(dict(id=m.id, couche=la, lu=round(float(u), 1), confiance=round(float(c), 3), presence=round(float(p), 3), ombre=s, nettete=round(q, 2)))
                    cv2.imwrite(str(views / f"{m.id}_{la}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 85])
            pd.DataFrame(rows).to_csv(out, mode="a", header=not out.exists(), index=False)
            n += 1
    print(part, n, "machines lues,", len(d) - len(done) - n, "restent")


def gather(a, kind, to):
    L = pd.concat([pd.read_csv(f) for f in sorted(a.work.glob(f"{kind}_*.csv"))])
    L = L[L.couche.notna() & (L.couche != "")].drop_duplicates(["id", "couche"]).sort_values(["id", "couche"])
    L.to_csv(to, index=False)
    return L


def gaps(L):
    """Écart de chaque machine à la médiane de ses voisines, prises dans la même série avec la même ombre. Positif : tournée à droite."""
    d = pd.read_csv(LIST).set_index("id")
    L, out = L[L.confiance >= CONF], []
    for la, g in L.groupby("couche"):
        xy, u, s = d.loc[g.id, ["x", "y"]].to_numpy(), g.lu.to_numpy(), g.ombre.to_numpy()
        for i in range(len(g)):
            n = np.flatnonzero((np.hypot(*(xy - xy[i]).T) <= NEAR) & (np.abs(diff(s, s[i])) <= SUN) & (np.arange(len(g)) != i))
            if len(n) >= PEERS:
                z = diff(u[n], u[i])
                e = float(np.median(z))
                if (np.abs(z - e) <= AGREE).mean() >= 0.8 and abs(e) <= STOPPED:
                    out.append((g.id.iloc[i], la, round(-e, 1), len(n), u[i], s[i]))
    return pd.DataFrame(out, columns=["id", "couche", "ecart", "voisines", "lu", "ombre"])


def pick(e):
    g = e.groupby("id").ecart
    s = pd.DataFrame(dict(vols=g.size(), ecart=g.median(), droite=g.apply(lambda v: (v > 0).mean())))
    s = s[s.vols >= DATES].copy()
    s["designee"] = (np.maximum(s.droite, 1 - s.droite) >= SIDE) & (s.ecart.abs() >= ASKEW)
    return s


def point(a):
    s = pick(gaps(gather(a, "annuel", READ)))
    s.round(2).reset_index().to_csv(PICKED, index=False)
    print(len(s), "machines mesurées sur", DATES, "vols ou plus ;", int(s.designee.sum()), "désignées")


def confirm(a):
    print(len(gather(a, "reserve", RESERVE)), "vues de réserve")


def chance(e, rounds=500):
    """Machines désignées si le côté de chaque écart était tiré au sort."""
    rng, keep = np.random.default_rng(53), e[e.groupby("id").id.transform("size") >= DATES]
    return float(np.mean([pick(keep.assign(ecart=keep.ecart * rng.choice([-1, 1], len(keep)))).designee.sum() for _ in range(rounds)]))


def judge():
    e = gaps(pd.read_csv(READ))
    s = pick(e)
    k = s[s.designee]
    r = gaps(pd.read_csv(RESERVE))
    r = r[r.id.isin(k.index)]
    r = r.assign(cote=r.ecart * np.sign(k.ecart.loc[r.id].to_numpy()))
    m = r.groupby("id").cote.mean()
    d = pd.read_csv(LIST).set_index("id")
    _, farm = np.unique((d.loc[m.index, ["x", "y"]] // 5000).to_numpy(), axis=0, return_inverse=True)
    rng, farms = np.random.default_rng(53), int(farm.max()) + 1 if len(m) else 0
    w = np.stack([np.bincount(rng.integers(0, farms, farms), minlength=farms) for _ in range(4000)])[:, farm.ravel()] if farms else np.zeros((1, 0))
    low, high = np.nanquantile((w @ m.to_numpy()) / np.maximum(w.sum(1), 1), (0.025, 0.975)) if farms else (np.nan, np.nan)
    sure = k[(k.ecart.abs() >= STRONG)].join(r.groupby("id").cote.agg(["min", "size"]), how="inner")
    sure = sure[sure["min"] >= 5]
    out = dict(machines=len(d), mesurees=len(s), designees=len(k), designees_par_hasard=round(chance(e), 1), ecart_ordinaire=round(float(e.ecart.std()), 1),
               confirmables=len(m), moyenne_reserve=round(float(m.mean()), 1) if len(m) else None, de_95=[round(float(v), 1) if np.isfinite(v) else None for v in (low, high)],
               solides=[dict(id=int(i), vols=int(v.vols), ecart=round(float(v.ecart), 1), reserve_vols=int(v["size"]), reserve_min=round(float(v["min"]), 1)) for i, v in sure.iterrows()])
    out["critere_123"] = bool(len(k) >= 2 * out["designees_par_hasard"] and len(k) >= 5)
    out["critere_124"] = bool(len(m) >= 5 and m.mean() >= 3.5 and low > 0)
    out["critere_125"] = bool(len(sure))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("choisir", "lire", "designer", "confirmer", "juger"))
    p.add_argument("--work", type=Path)
    p.add_argument("--reserve", action="store_true")
    p.add_argument("--part", default="0/1")
    p.add_argument("--minutes", type=float, default=1.8)
    a = p.parse_args()
    dict(choisir=choose, lire=read, designer=point, confirmer=confirm, juger=lambda _: judge())[a.quoi](a)


if __name__ == "__main__":
    main()
