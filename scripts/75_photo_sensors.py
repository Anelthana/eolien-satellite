"""Photos d'avion de 2014 de La Haute Borne face aux capteurs des nacelles (règle : docs/protocole_solutions.md, essai 12).

  lire    photos de l'IGN ; heure retrouvée par la direction de l'ombre des mâts ; lecture par l'outil livré -> results/photo_haute_borne_lectures.csv
  juger   lectures contre nacelles, nord des nacelles déjà publié -> results/photo_haute_borne_ecarts.csv et _bilan.json

--scada : table faite par scripts/33_north_by_wakes.py --build.
"""
import argparse
import datetime as dt
import io
import json
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

OUT = "results/photo_haute_borne_"
POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
FLIGHTS = {"2014-06-21": ("R80721", "R80736"), "2014-09-26": ("R80711", "R80790")}  # graphe de mosaïquage de l'IGN
GSD = 0.5


def cd(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


def shadow(light, col, row):
    """Azimut (grille) de l'ombre du mât : la droite sombre qui part du pied, entre 15 et 60 m, comparée au sol à 6 m de chaque côté."""
    import cv2
    r = np.arange(15, 60, 0.5) / GSD
    best = (-np.inf, 0.0)
    for step, around in ((0.5, None), (0.05, 1.0)):
        turns = np.arange(-120, 120, step) if around is None else np.arange(best[1] - around, best[1] + around, step)
        for a in turns:  # l'ombre va vers le nord, d'ouest en est, dans la journée
            u, v = np.sin(np.radians(a)), -np.cos(np.radians(a))
            side = np.arange(-8, 8.1, 0.5) / GSD
            x, y = col + r[None] * u - side[:, None] * v, row + r[None] * v + side[:, None] * u
            g = np.median(cv2.remap(light, x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR), 1)
            k = round(6 / 0.5)
            score = np.minimum(g[:-2 * k], g[2 * k:]) - g[k:-k]
            best = max(best, (float(score.max()), float(a)))
    return best[1] % 360, best[0]


def hour(day, azimuth, lon, lat):
    """Instant (UTC) où le soleil a cet azimut ce jour-là."""
    from eolien.sun import sun
    start = dt.datetime.fromisoformat(day + "T06:00:00+00:00")
    t = [start + dt.timedelta(seconds=10 * k) for k in range(12 * 360)]
    return min(t, key=lambda q: abs(cd(sun(q, lon, lat)[0], azimuth)))


def lire(work):
    import rasterio
    from PIL import Image
    from pyproj import Transformer
    from rasterio.transform import from_origin

    from eolien.engine import Engine
    from eolien.pipeline import Settings, grid_to_true, process_scene
    to = Transformer.from_crs(4326, 2154, always_xy=True)
    x, y = to.transform(*np.array(list(POS.values())).T)
    x0, y1 = np.floor(min(x) - 300), np.ceil(max(y) + 300)
    w, h = np.ceil(max(x) + 300 - x0), np.ceil(y1 - (min(y) - 300))
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="ORTHOIMAGERY.ORTHOPHOTOS2014", STYLES="", CRS="EPSG:2154", BBOX=f"{x0},{y1 - h},{x0 + w},{y1}",
             WIDTH=round(w / GSD), HEIGHT=round(h / GSD), FORMAT="image/jpeg")
    with urllib.request.urlopen(urllib.request.Request("https://data.geopf.fr/wms-r/wms?" + urllib.parse.urlencode(q), headers={"User-Agent": "eolien-research/1.0"}), timeout=120) as r:
        im = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"))
    work.mkdir(parents=True, exist_ok=True)
    path = work / "photo_2014.tif"
    with rasterio.open(path, "w", driver="GTiff", width=im.shape[1], height=im.shape[0], count=3, dtype="uint8", crs="EPSG:2154", transform=from_origin(x0, y1, GSD, GSD)) as f:
        f.write(im.transpose(2, 0, 1))
    light, engine, rows = im.mean(2).astype(np.float32), Engine(), []
    for day, names in FLIGHTS.items():
        times = {}
        for n in names:
            lon, lat = POS[n]
            a, contrast = shadow(light, (to.transform(lon, lat)[0] - x0) / GSD, (y1 - to.transform(lon, lat)[1]) / GSD)
            south = (a - grid_to_true(to, lon, lat) + 180) % 360
            times[n] = (hour(day, south, lon, lat), south, contrast)
        got = [t for t, _, _ in times.values()]
        gap = abs((got[0] - got[1]).total_seconds()) / 60
        when = got[0] + (got[1] - got[0]) / 2
        print(day, {n: (str(t)[11:19], round(a, 2), round(c)) for n, (t, a, c) in times.items()}, f"écart {gap:.1f} min")
        if gap > 6:
            raise SystemExit("les deux ombres ne donnent pas la même heure : essai arrêté")
        spots = [dict(id=n, lon=POS[n][0], lat=POS[n][1]) for n in names]
        with_hour = process_scene(path, spots, engine, Settings(use_metadata=False, acquired=when.isoformat()))[0]
        without = process_scene(path, spots, engine, Settings(use_metadata=False))[0]
        for r, b in zip(with_hour, without, strict=True):
            rows.append(dict(turbine=r["id"], utc=when.isoformat(timespec="seconds")[:19], soleil_azimut=round(times[r["id"]][1], 2), ecart_des_heures_min=round(gap, 1), statut=r["status"], azimut_lu=r["yaw_deg"],
                             demi_intervalle_90=r["half_width_90_deg"], machine=r["machine_yaw_deg"], ombre=r["shadow_yaw_deg"], confiance=r["confidence"], statut_sans_heure=b["status"], azimut_sans_heure=b["yaw_deg"], raisons=r["reasons"]))
    d = pd.DataFrame(rows).round(dict(azimut_lu=1, machine=1, ombre=1, confiance=3, azimut_sans_heure=1))
    d.to_csv(OUT + "lectures.csv", index=False)
    print(d.to_string(index=False))


def juger(scada):
    S = {k: g.set_index("t").sort_index() for k, g in pd.read_parquet(scada).reset_index().rename(columns={"Date_time": "t"}).groupby("Wind_turbine_name")}
    north = {r["turbine"]: r for r in json.loads(Path("results/pleiades_haute_borne_nord.json").read_text()) if r["scene"] == "PLEIADES.2014"}
    rows = []
    for r in pd.read_csv(OUT + "lectures.csv").itertuples():
        t, g, off = pd.Timestamp(r.utc), S[r.turbine], north[r.turbine]
        q = g.loc[[t.floor("10min"), t.ceil("10min")]]
        turn = float(cd(*q.Ya_avg.to_numpy()[::-1]))
        raw = q.Ya_avg.to_numpy()[0] + turn * ((t - t.floor("10min")) / pd.Timedelta("10min"))
        nacelle = (raw - off["decalage"]) % 360
        rows.append(dict(turbine=r.turbine, utc=r.utc, statut=r.statut, lu=r.azimut_lu, demi_intervalle_90=r.demi_intervalle_90, nacelle=round(float(nacelle), 1), ecart=round(float(cd(r.azimut_lu, nacelle)), 1),
                         ecart_sans_heure=round(float(cd(r.azimut_sans_heure, nacelle)), 1), nord=off["decalage"], nord_incertitude=off["incertitude"], rotation_10min=round(turn, 1), vent_ms=round(float(q.Ws_avg.mean()), 1),
                         puissance_kw=round(float(q.P_avg.mean()))))
    d = pd.DataFrame(rows)
    d.to_csv(OUT + "ecarts.csv", index=False)
    print(d.to_string(index=False))
    Path(OUT + "bilan.json").write_text(json.dumps(resume(d), ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(resume(d), ensure_ascii=False))


def resume(d):
    gap = d.ecart.abs()
    return dict(lectures=len(d), acceptees=int((d.statut == "ok").sum()), mediane=round(float(gap.median()), 1), max=float(gap.max()), biais=round(float(d.ecart.mean()), 1), sans_heure_mediane=round(float(d.ecart_sans_heure.abs().median()), 1),
                dans_la_marge=int((gap <= d.demi_intervalle_90).sum()), en_rotation=d.turbine[d.rotation_10min.abs() > 15].tolist(), critere_21=bool((d.statut == "ok").all() and gap.median() <= 5 and gap.max() <= 15))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "juger"])
    ap.add_argument("--work", type=Path, default=Path("photo_haute_borne"))
    ap.add_argument("--scada")
    a = ap.parse_args()
    lire(a.work) if a.etape == "lire" else juger(a.scada)
