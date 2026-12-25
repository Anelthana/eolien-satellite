"""L'inclinaison des mâts mesurée sur l'image, prise par prise : angle de visée absent, juste, inversé, faux de 90° ou hauteur fausse.

Scènes reconstituées par ``25_eval_chain.py scenes``."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

from eolien.engine import Engine
from eolien.pipeline import Settings, _Scene, expected_shift, view_shift

ap = argparse.ArgumentParser()
ap.add_argument("--scenes", required=True)
ap.add_argument("--models", default="src/eolien/weights")
ap.add_argument("--threads", type=int, default=4)
ap.add_argument("--out")
a = ap.parse_args()
e, out = Engine(a.models, a.threads), []


def word(w):
    for k in ("inconnu", "inversé", "hauteur", "incohérent"):
        if k in (w or ""):
            return k
    return "rien à signaler"


for _, r in pd.read_csv(Path(a.scenes) / "lot_angle.csv").iterrows():
    q = pd.read_csv(Path(a.scenes) / r.positions)
    q = q[q.etat == "ok"]
    true, res = q[["east", "north"]].median().values, dict(prise=r.scene[:-4], n=len(q), off_nadir=round(float(r.off_nadir), 1))
    with rasterio.open(Path(a.scenes) / r.scene) as src:
        sc = _Scene(src, Settings())
        xy = [sc.to_grid.transform(lo, la) for lo, la in zip(q.lon, q.lat, strict=True)]
        given = lambda dv, h=95.0: expected_shift(Settings(off_nadir=r.off_nadir, view_azimuth=(r.view_azimuth + dv) % 360, hub_height=h))  # noqa: B023,E731
        for name, g in (("absent", None), ("juste", given(0)), ("inverse", given(180)), ("faux_90", given(90)), ("hauteur_60", given(0, 60.0))):
            got, w = view_shift(sc, e, xy, g)
            res[name], res[name + "_ecart_m"] = word(w), round(float(np.hypot(*(np.array(got) - true))), 1)
        alone = [view_shift(sc, e, [p], None) for p in xy]  # chaque machine traitée comme si elle était seule dans la scène
        far = np.array([np.hypot(*(np.array(s) - v)) for (s, _), v in zip(alone, q[["east", "north"]].values, strict=True)])
        found = np.array([w is None for _, w in alone])
        res.update(seules_trouvees=int(found.sum()), seules_justes=int((far[found] < 8).sum()))
    out.append(res)
    print(json.dumps(res, ensure_ascii=False), flush=True)
if a.out:
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
