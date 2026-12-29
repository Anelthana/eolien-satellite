"""Quarante et une éoliennes britanniques, l'image face aux capteurs (règle : docs/protocole_solutions.md, essai 29).

  lire      captures datées de Google Earth (non republiées) ; heure retrouvée par l'ombre des mâts ; lecture par l'outil livré -> results/britanniques_lectures.csv, britanniques_heures.csv
  allemagne essai 26 : les cinq machines d'Allemagne, de la même façon -> results/google_earth_allemagne_lectures.csv, _heures.csv
  designer  écart de chaque machine à son parc, machines désignées par l'image seule -> results/britanniques_designees.csv

--captures : dossier avec kel/, pen/, west/ et east/, une image par date (vues de VIEWS, nord en haut, vue à la verticale).
"""
import argparse
import datetime as dt
import math
from pathlib import Path

import numpy as np
import pandas as pd

OUT = "results/britanniques_"
VIEWS = dict(kel=("Kelmarsh", 52.4016, -0.9425, 1250), pen=("Penmanshiel", 55.9042, -2.2918, 2163), west=("Hill of Towie", 57.5067, -3.0798, 4250), east=("Hill of Towie", 57.5064, -3.0488, 2800))  # centre, distance de la caméra (m)
TOP, BOTTOM = 158, 34  # barres de Google Earth, en pixels
GERMANY = dict(de=("Allemagne", 50.9319, 6.2725, 1300))  # essai 26
SEAM = {("2018-04-05", "KWF6")}  # machine à cheval sur deux jours, écartée avant lecture


def cd(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


TURNS = np.arange(-70, 70, 0.25)


def shadow(light, col, row, gsd, reach):
    """Netteté de l'ombre du mât pour chaque direction de TURNS : droite sombre partant du pied, de 3 m à `reach`, comparée au sol à 7 m de chaque côté."""
    import cv2
    r, side, k, out = np.arange(3, reach, 0.5) / gsd, np.arange(-14, 14.1, 0.5) / gsd, 14, []
    for a in TURNS:
        u, v = np.sin(np.radians(a)), -np.cos(np.radians(a))
        x, y = col + r[None] * u - side[:, None] * v, row + r[None] * v + side[:, None] * u
        g = np.median(cv2.remap(light, x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR), 1)
        out.append(max(0.0, float((np.minimum(g[:-2 * k], g[2 * k:]) - g[k:-k]).max())))
    top = max(out)
    return np.array(out) / (top + 1e-6) * min(1, top / 15)


def common(curves):
    """Direction d'ombre commune à toutes les machines : sommet de la somme des courbes."""
    s = np.sum(curves, 0)
    i = int(s.argmax())
    z = slice(max(0, i - 6), i + 7)
    c = np.polyfit(TURNS[z], s[z], 2)
    return float(-c[1] / 2 / c[0])


def hour(day, azimuth, lon, lat):
    """Instant (UTC) où le soleil a cet azimut ce jour-là."""
    from eolien.sun import sun
    start = dt.datetime.fromisoformat(day + "T07:00:00+00:00")
    return min((start + dt.timedelta(seconds=10 * k) for k in range(10 * 360)), key=lambda q: abs(cd(sun(q, lon, lat)[0], azimuth)))


def lire(captures, work, views=VIEWS, table="data/parcs_britanniques.csv", out=OUT):
    import cv2
    import rasterio
    from pyproj import CRS, Transformer
    from rasterio.transform import from_origin

    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene
    from eolien.sun import sun
    work.mkdir(parents=True, exist_ok=True)
    M, engine, scenes, rows = pd.read_csv(table) if isinstance(table, str) else table, Engine(), [], []
    for view, (park, lat, lon, distance) in views.items():
        to = Transformer.from_crs(4326, CRS.from_proj4(f"+proj=tmerc +lat_0={lat} +lon_0={lon} +ellps=WGS84"), always_xy=True)
        for f in sorted((captures / view).glob("*.png")):
            im = cv2.imread(str(f))
            h, w = im.shape[:2]
            gsd = 2 * math.tan(math.radians(17.5)) * distance / h
            noon = max(sun(dt.datetime.fromisoformat(f"{f.stem}T{q:02d}:00:00+00:00"), lon, lat)[1] for q in range(10, 15))
            light, got = im.mean(2).astype(np.float32), []
            for m in M[M.vue == view].itertuples():
                x, y = to.transform(m.lon, m.lat)
                if (f.stem, m.id) not in SEAM:
                    got.append(shadow(light, w / 2 + x / gsd, h / 2 - y / gsd, gsd, 0.75 * m.moyeu / math.tan(math.radians(noon))))
            scenes.append(dict(vue=view, parc=park, jour=f.stem, gsd=gsd, lon=lon, lat=lat, im=im, to=to, ombres=got))
    hours, rng = [], np.random.default_rng(0)
    for park, day in sorted({(s["parc"], s["jour"]) for s in scenes}):
        same = [s for s in scenes if (s["parc"], s["jour"]) == (park, day)]
        curves, lon, lat = np.array([c for s in same for c in s["ombres"]]), same[0]["lon"], same[0]["lat"]
        a, drawn = common(curves), [common(curves[rng.integers(0, len(curves), len(curves))]) for _ in range(200)]
        t, near = hour(day, a + 180, lon, lat), [hour(day, a + e + 180, lon, lat) for e in (-1, 1)]
        spread = 1.4826 * float(np.median(np.abs(np.array(drawn) - a)))
        hours.append(dict(parc=park, jour=day, utc=t.strftime("%Y-%m-%dT%H:%M:%S"), ombre=round(a % 360, 1), machines=len(curves), incertitude_deg=round(spread, 1), incertitude_min=round(spread * (near[1] - near[0]).total_seconds() / 120)))
    H = pd.DataFrame(hours)
    H.to_csv(out + "heures.csv", index=False)
    print(H.to_string(index=False))
    for s in scenes:
        when = H[(H.parc == s["parc"]) & (H.jour == s["jour"])].utc.iloc[0]
        im, (h, w), g = s["im"].copy(), s["im"].shape[:2], s["gsd"]
        im[:TOP] = 0
        im[h - BOTTOM:] = 0
        path = work / f"{s['vue']}_{s['jour']}.tif"
        with rasterio.open(path, "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs=s["to"].target_crs, transform=from_origin(-w / 2 * g, h / 2 * g, g, g)) as f:
            f.write(im[..., ::-1].transpose(2, 0, 1))
        spots = [dict(id=m.id, lon=m.lon, lat=m.lat) for m in M[M.vue == s["vue"]].itertuples() if (s["jour"], m.id) not in SEAM]
        a, b = (process_scene(path, spots, engine, Settings(use_metadata=False, acquired=q))[0] for q in (None if s["jour"].endswith("12-31") else when + "+00:00", None))
        for r, z in zip(a, b, strict=True):
            rows.append(dict(parc=s["parc"], jour=s["jour"], turbine=r["id"], utc=when, statut=r["status"], azimut_lu=r["yaw_deg"], demi_intervalle_90=r["half_width_90_deg"], machine=r["machine_yaw_deg"], ombre=r["shadow_yaw_deg"],
                             confiance=r["confidence"], statut_sans_heure=z["status"], azimut_sans_heure=z["yaw_deg"], raisons=r["reasons"]))
    d = pd.DataFrame(rows).round(dict(azimut_lu=1, machine=1, ombre=1, confiance=3, azimut_sans_heure=1))
    d.to_csv(out + "lectures.csv", index=False)
    print(d.groupby(["parc", "jour"]).agg(lues=("statut", "size"), acceptees=("statut", lambda v: (v == "ok").sum()), direction=("azimut_lu", "median")))


def allemagne(captures, work):
    """Essai 26 : les cinq machines d'Allemagne. Une image datée d'un 31 décembre n'a que son année : elle est lue sans l'heure."""
    m = pd.read_csv("data/google_earth_cle_sud.csv")
    m = m[m.groupe == "DE"].rename(columns=dict(lettre="id")).assign(vue="de", moyeu=85.0)
    lire(captures, work, GERMANY, m, "results/google_earth_allemagne_")


def designer(save=True):
    """Écart de chaque machine à la médiane des autres du parc, même image ; désignées par la règle du critère 56, sans capteur."""
    d = pd.read_csv(OUT + "lectures.csv")
    d = d[d.statut == "ok"].copy()
    gaps = []
    for r in d.itertuples():
        o = d[(d.parc == r.parc) & (d.jour == r.jour) & (d.turbine != r.turbine)].azimut_lu
        turn = cd(o, r.azimut_lu)
        gaps.append(round(-float(np.median(turn)), 1) if len(o) >= 3 else np.nan)
    d["ecart_au_parc"] = gaps
    d = d.dropna(subset=["ecart_au_parc"])
    rows = []
    for (park, name), g in d.groupby(["parc", "turbine"]):
        mid, side = float(g.ecart_au_parc.median()), np.sign(g.ecart_au_parc)
        rows.append(dict(parc=park, turbine=name, dates=len(g), ecart_median=round(mid, 1), du_meme_cote=int((side == np.sign(mid)).sum()), ecarts=" ".join(f"{v:+.0f}" for v in g.sort_values("jour").ecart_au_parc)))
    t = pd.DataFrame(rows)
    t["designee"] = (t.dates >= 3) & (t.ecart_median.abs() >= 5) & (t.du_meme_cote >= t.dates - 1)
    t["droite"] = (t.dates >= 3) & (t.ecart_median.abs() < 2)
    if save:
        t.to_csv(OUT + "designees.csv", index=False)
        print(t.to_string(index=False))
    return d, t


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "allemagne", "designer"])
    ap.add_argument("--captures", type=Path)
    ap.add_argument("--work", type=Path, default=Path("britanniques"))
    a = ap.parse_args()
    if a.etape == "designer":
        designer()
    else:
        (lire if a.etape == "lire" else allemagne)(a.captures, a.work)
