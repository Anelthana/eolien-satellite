"""Les petites machines sont-elles trop petites dans nos vues ? Relecture en gros plan, sans réentraîner.

Les réseaux voient toutes les machines à la même échelle. Ici on relit les scènes avec un cadrage 1,7 fois plus serré, comme si l'image était
1,7 fois plus grossière et la machine 1,7 fois plus grande. Sur les scènes de RÉGLAGE du monde seulement (``40_world_archive.py``, part val).
C'est un essai : rien de ceci n'est livré.

    python scripts/43_close_up.py lire --work monde --zoom 1.0 --part 0/4     # et 1/4, 2/4, 3/4 ; puis --zoom 1.7
    python scripts/43_close_up.py comparer --work monde
"""
import argparse
import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import shadow
from eolien.engine import Engine
from eolien.pipeline import Settings, process_scene, read_positions
from eolien.sun import SunView

HUB = 95.0  # hauteur de moyeu attendue par défaut


class CloseUp(Engine):
    zoom = 1.0

    def predict(self, imgs, gsd, centers=None, min_weight=0.1, kind=""):
        return super().predict(imgs, gsd if kind else gsd * self.zoom, centers, min_weight, kind)


def read(work, zoom, part, parts):
    logging.disable(logging.WARNING)
    if zoom != 1:  # l'ombre est redressée à l'échelle de la hauteur attendue
        def side(h):
            return shadow.GSD * h / shadow.HEIGHT
        shadow.view = lambda g, foot, az, el, h: SunView(g, foot, az, el, h, shadow.SIZE, side(h))
        shadow.reach = lambda el, h: math.hypot(1 / math.tan(math.radians(el)), 1) * shadow.SIZE * side(h) / 2 + 3
    engine, out = CloseUp(threads=1), []
    engine.zoom = zoom
    for r in pd.read_csv(work / "sc_val/lot.csv")[part::parts].itertuples():
        s = Settings(off_nadir=r.off_nadir, view_azimuth=r.view_azimuth, acquired=r.acquired, hub_height=round(HUB / zoom))
        rows, _ = process_scene(work / "sc_val" / r.scene, read_positions(work / "sc_val" / r.positions), engine, s)
        out += [{k: q[k] for k in ("id", "status", "yaw_deg", "hub_height_m", "reasons")} | dict(file=r.scene[:-4] + ".jpg") for q in rows]
    pd.DataFrame(out).to_csv(work / f"gros_plan_{zoom}_{part}.csv", index=False)


def compare(work, zoom):
    img = pd.read_csv(work / "images.csv").set_index("file")[["country_code"]].join(pd.read_csv(work / "vent.csv").set_index("file"))
    pos = pd.read_csv(work / "positions_val.csv", dtype=dict(id=str)).query("cible == True")[["file", "id"]]
    a, b = (pos.merge(pd.concat(pd.read_csv(f, dtype=dict(id=str)) for f in work.glob(f"gros_plan_{z}_*.csv")), how="left").join(img, on="file") for z in (1.0, zoom))
    ok, near = a.status == "ok", b.status == "ok"
    zone = a.country_code.where(a.country_code.isin(["IND", "CHN"]), "autres")
    height = pd.cut(b.hub_height_m.astype(float), [0, 45, 60, 80, 250], right=False)
    t = pd.DataFrame(dict(n=1, normal=ok, gros_plan=near, l_un_ou_l_autre=ok | near))
    print(t.groupby(zone).sum().to_string(), "\n", t.groupby(height, observed=True).sum().to_string())
    off = np.abs((b.yaw_deg - b.vent + 180) % 360 - 180) > 45
    new = near & ~ok & (a.v >= 5.5)
    print("lectures ajoutées, vent d'au moins 5,5 m/s :", new.sum(), "; à plus de 45° du vent :", (new & off).sum())
    gap = np.abs((a.yaw_deg - b.yaw_deg + 180) % 360 - 180)[ok & near]
    print("acceptées deux fois :", len(gap), "; écart médian", round(gap.median(), 1), "; plus de 30° :", (gap > 30).sum())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["lire", "comparer"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--zoom", type=float)
    ap.add_argument("--part", default="0/1")
    a = ap.parse_args()
    if a.step == "lire":
        read(a.work, a.zoom or 1.0, *map(int, a.part.split("/")))
    else:
        compare(a.work, a.zoom or 1.7)
