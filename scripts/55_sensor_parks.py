"""Relit les deux parcs français à capteurs publics avec n'importe quels réseaux, et compare aux nacelles déjà recalées au nord.

  python scripts/55_sensor_parks.py --work data/capteurs --models src/eolien/weights models/autre

Images : IGN, ORTHO-SAT SPOT (Licence Ouverte). Nacelles : results/scada_haute_borne_ecarts.csv et results/scada_smarteole_candidat.csv. Les machines qui
pivotaient pendant la mesure (moyenne sur dix minutes inutilisable) sont écartées, comme dans docs/etude.md.
"""
import argparse
import io
import math
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.transform import from_origin

from eolien.engine import Engine
from eolien.pipeline import Settings, process_scene

BORNE = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359), R80721=(5.58689, 48.44973), R80736=(5.59246, 48.44603))
SMART = dict(SMV1=(2.80194, 49.84975), SMV2=(2.8015, 49.84661), SMV3=(2.80162, 49.84347), SMV4=(2.80122, 49.84033), SMV5=(2.8008, 49.83719),
             SMV6=(2.79886, 49.83477), SMV7=(2.79934, 49.83196))
SCENES = [("SPOT.2014", BORNE, "2014-07-02T10:18:17Z"), ("SPOT.2015", BORNE, "2015-08-22T10:16:13Z"), ("SPOT.2016", BORNE, "2016-03-17T10:17:41Z"),
          ("SPOT.2017", BORNE, "2017-06-21T10:20:08Z"), ("SPOT.2020", SMART, "2020-04-25T10:27:00Z")]
R = 6378137.0


def fetch(f, layer, park):
    """Image du parc à 1 m au sol, 250 m de marge."""
    import cv2
    lat = np.mean([q[1] for q in park.values()])
    g = 1 / math.cos(math.radians(lat))
    x = [R * math.radians(q[0]) for q in park.values()]
    y = [R * math.asinh(math.tan(math.radians(q[1]))) for q in park.values()]
    x0, y1, w, h = min(x) - 250 * g, max(y) + 250 * g, int((max(x) - min(x)) / g) + 500, int((max(y) - min(y)) / g) + 500
    q = requests.get("https://data.geopf.fr/wms-r", timeout=60, headers={"User-Agent": "eolien-research"}, params=dict(
        SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=f"ORTHOIMAGERY.ORTHO-SAT.{layer}", STYLES="", CRS="EPSG:3857",
        BBOX=f"{x0},{y1 - h * g},{x0 + w * g},{y1}", WIDTH=w, HEIGHT=h, FORMAT="image/png"))
    q.raise_for_status()
    im = cv2.imdecode(np.frombuffer(io.BytesIO(q.content).read(), np.uint8), cv2.IMREAD_COLOR)[..., ::-1]
    with rasterio.open(f, "w", driver="GTiff", width=w, height=h, count=3, dtype="uint8", crs="EPSG:3857", transform=from_origin(x0, y1, g, g)) as d:
        d.write(im.transpose(2, 0, 1))


def truth():
    b = pd.read_csv("results/scada_haute_borne_ecarts.csv")
    b = b[b.rotation_10min < 1].assign(nacelle=lambda d: (d.lu - d.ecart) % 360)[["scene", "turbine", "nacelle"]]
    s = pd.read_csv("results/scada_smarteole_candidat.csv").drop_duplicates("id")
    return pd.concat([b, pd.DataFrame(dict(scene="SPOT.2020", turbine=s.id, nacelle=s.nacelle))])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=Path, default=Path("data/capteurs"))
    ap.add_argument("--models", nargs="+", default=["src/eolien/weights"])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    L = []
    for m in a.models:
        e = Engine(m)
        for layer, park, when in SCENES:
            f = a.work / f"{layer}.tif"
            if not f.exists():
                fetch(f, layer, park)
            rows, _ = process_scene(str(f), [dict(id=k, lon=x, lat=y) for k, (x, y) in park.items()], e, Settings(acquired=when))
            L += [dict(modele=Path(m).name, scene=layer, turbine=r["id"], statut=r["status"], lu=r["yaw_deg"]) for r in rows]
    D = pd.DataFrame(L).merge(truth(), on=["scene", "turbine"])
    D["ecart"] = ((D.lu.astype(float) - D.nacelle + 180) % 360 - 180).round(1)
    D["lu"], D["nacelle"] = D.lu.astype(float).round(1), D.nacelle.round(1)
    print(D.pivot_table(index=["scene", "turbine"], columns="modele", values="ecart").to_string())
    k = D[D.statut == "ok"].assign(parc=np.where(D[D.statut == "ok"].scene == "SPOT.2020", "SMARTEOLE", "Haute Borne"), abs=lambda d: d.ecart.abs())
    print(k.groupby(["parc", "modele"])["abs"].agg(["size", "median", "max"]).to_string())
    if a.out:
        D.to_csv(a.out, index=False)
