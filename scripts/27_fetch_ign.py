"""Vignettes satellite réelles d'éoliennes françaises : ORTHO-SAT Pléiades (0,5 m) et SPOT 6-7 (1,5 m), flux IGN.

Licence Ouverte (métadonnées IGNF_ORTHO-SAT_PLEIADES et IGNF_ORTHO-SAT_SPOT) : réutilisation permise, y compris
commerciale, en citant « IGN - ORTHO-SAT ». Seul le flux est utilisé ; les fichiers bruts du catalogue Dinamis
relèvent, eux, de licences Airbus restrictives.

Projection Mercator : elle est conforme, donc l'azimut lu dans l'image est compté depuis le nord vrai.
La séparation apprentissage / réglage / test est géographique (mailles de 0,5°) et fixée avant tout téléchargement.
"""
import argparse
import concurrent.futures as cf
import math
import threading
import time
import zlib
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

URL, UA = "https://data.geopf.fr/wms-r", "eolien-research"
KEEP_OUT = [(2.80, 49.84), (5.59, 48.45)]  # SMARTEOLE, La Haute Borne : réservés à la validation par capteurs


def split(lon, lat):
    c = (math.floor(lon * 2), math.floor(lat * 2))
    if any(c == (math.floor(x * 2), math.floor(y * 2)) for x, y in KEEP_OUT):
        return "scada"
    h = zlib.crc32(f"{c[0]}_{c[1]}".encode()) % 100
    return "test" if h < 15 else "val" if h < 25 else "train"


class Rate:
    """Au plus ``per_s`` requêtes par seconde, tous fils confondus (limite du service : 40/s)."""

    def __init__(self, per_s):
        self.dt, self.t, self.lock = 1 / per_s, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            self.t = max(self.t + self.dt, time.monotonic())
            d = self.t - time.monotonic()
        time.sleep(max(0, d))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--turbines", required=True, help="CSV id, lon, lat, parc")
    ap.add_argument("--coverage", required=True, help="CSV parc, PLEIADES.2012...")
    ap.add_argument("--source", choices=["PLEIADES", "SPOT"], required=True)
    ap.add_argument("--years", type=int, default=0, help="nombre d'années tirées par parc (0 : toutes)")
    ap.add_argument("--size-m", type=float, default=400)
    ap.add_argument("--gsd", type=float, required=True)
    ap.add_argument("--rate", type=float, default=12)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import requests  # ici seulement : les tests n'ont besoin que de ``split``
    from requests.adapters import HTTPAdapter
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    T, C = pd.read_csv(a.turbines), pd.read_csv(a.coverage).set_index("parc")
    # tout un parc suit la maille de son centre : jamais à cheval sur deux jeux
    T["split"] = T.parc.map({p: split(g.lon.median(), g.lat.median()) for p, g in T.groupby("parc")})
    J = []
    for p, g in T.groupby("parc"):
        if a.source == "PLEIADES":
            Y = [y for y in range(2012, 2027) if f"PLEIADES.{y}" in C and C[f"PLEIADES.{y}"][p] > 0.05]
        else:
            Y = list(range(2014, 2026)) if C["SPOT.2019"][p] > 0.5 else []
        if a.years and len(Y) > a.years:
            Y = sorted(np.random.default_rng(zlib.crc32(f"{g.lon.iloc[0]:.4f}".encode())).choice(Y, a.years, replace=False).tolist())
        J += [(r, y) for r in g.itertuples() for y in Y]
    px, S, rate = round(a.size_m / a.gsd), requests.Session(), Rate(a.rate)
    S.mount("https://", HTTPAdapter(pool_connections=32, pool_maxsize=32, max_retries=2))
    S.headers["User-Agent"] = UA

    def one(j):
        r, y = j
        f = f"{a.source.lower()}_{y}_{r.id[:13]}.jpg"
        row = dict(file=f, source=a.source, annee=y, turbine=r.id, parc=r.parc, lon=r.lon, lat=r.lat, split=r.split, gsd=a.gsd)
        if (out / f).exists():
            return row | dict(etat="ok")
        k = 6378137.0
        x, m, h = k * math.radians(r.lon), k * math.asinh(math.tan(math.radians(r.lat))), a.size_m / 2 / math.cos(math.radians(r.lat))
        rate.wait()
        try:
            q = S.get(URL, timeout=40, params=dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=f"ORTHOIMAGERY.ORTHO-SAT.{a.source}.{y}", STYLES="",
                                                   CRS="EPSG:3857", BBOX=f"{x - h},{m - h},{x + h},{m + h}", WIDTH=px, HEIGHT=px, FORMAT="image/png"))
        except requests.RequestException as e:
            return row | dict(etat=type(e).__name__)
        im = cv2.imdecode(np.frombuffer(q.content, np.uint8), cv2.IMREAD_COLOR) if q.ok and q.headers.get("Content-Type", "").startswith("image") else None
        if im is None:
            return row | dict(etat=f"HTTP {q.status_code}")
        c = im[px // 4:-px // 4, px // 4:-px // 4]
        if ((c.max(2) == 0) | (c.min(2) == 255)).mean() > 0.3 or c.std() < 2:  # hors emprise
            return row | dict(etat="vide")
        cv2.imwrite(str(out / f), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        return row | dict(etat="ok")

    t = time.time()
    with cf.ThreadPoolExecutor(24) as ex:
        R = pd.DataFrame(list(ex.map(one, J)))
    R[R.etat == "ok"].drop(columns="etat").to_csv(out / "chips.csv", index=False)
    print(a.source, len(J), "demandes", R.etat.value_counts().to_dict(), R[R.etat == "ok"].split.value_counts().to_dict(), f"{time.time() - t:.0f} s")
