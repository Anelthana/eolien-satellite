"""Parc d'Enriquillo (République dominicaine) vu à 5 dates par SpaceEye-T, 25 cm, CC BY 4.0 (docs/protocole_libre.md). Jamais appris.

  images  bande panchromatique autour du parc, ramenée à 0,5 m, positions recalées et manifeste lot.csv -> --out
  bilan   lectures acceptées et accord entre machines du parc, pour chaque dossier de sorties de « eolien run »

  python scripts/56_spaceeye.py images --positions eoliennes.csv --out spaceeye
  eolien run --manifest spaceeye/lot.csv --bands 1 --image-only --out sorties/v140
  python scripts/56_spaceeye.py bilan --sorties v140=sorties/v140 candidate=sorties/candidate --out spaceeye

--positions : CSV id, lon, lat (OpenStreetMap). Les images livrées sont décalées au sol, différemment à chaque date : décalages mesurés à l'œil
sur deux ou trois machines par date, ci-dessous. Environ 15 Go téléchargés, 1,5 Go gardés.
"""
import argparse
import concurrent.futures as cf
import time
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import requests
from pyproj import Transformer
from rasterio.transform import Affine

from eolien.fusion import diff

ROOT = "https://st-vvhr-opendata.s3.us-west-2.amazonaws.com/Time Series/Enriquillo, Dominican Republic/ORT_Basic_Bundle_GTiff/"
# dossier, image, est et nord à ajouter aux positions (m), incidence, azimut du satellite, prise
SCENES = [
    ("ST1_20260503_151113_ORT_SSI1_002/IMG_01", "202605031511136", "LWO_202606_01543_001", 92, 50, 39.7, 262.8, "2026-05-03T15:11:14Z"),
    ("ST1_20260513_150005_ORT_SSI1_003/IMG_01", "202605131500054", "LWO_202606_01544_001", 38, 55, 15.1, 215.5, "2026-05-13T15:00:06Z"),
    ("ST1_20260513_150005_ORT_SSI1_003/IMG_02", "202605131500071", "LWO_202606_01544_002", 38, 55, 15.1, 215.5, "2026-05-13T15:00:08Z"),
    ("ST1_20260522_150846_ORT_SSI1_005/IMG_01", "202605221508465", "LWO_202606_01546_001", 70, 45, 34.5, 263.0, "2026-05-22T15:08:47Z"),
    ("ST1_20260528_144244_ORT_SSI1_001/IMG_01", "202605281442447", "LWO_202606_01542_001", 4, 8, 39.0, 85.1, "2026-05-28T14:42:46Z"),
    ("ST1_20260531_151636_ORT_SSI1_004/IMG_01", "202605311516367", "LWO_202606_01545_001", 3, 8, 49.6, 263.6, "2026-05-31T15:16:38Z"),
]
AROUND, ROWS = 1000, 400  # marge autour des machines et lignes par requête, en pixels de 25 cm


def fetch(url, start, size):
    for k in range(6):
        try:
            r = requests.get(url, headers={"Range": f"bytes={start}-{start + size - 1}"}, timeout=60)
            if r.status_code == 206 and len(r.content) == size:
                return r.content
        except requests.RequestException:
            pass
        time.sleep(1 + k)
    raise OSError(url)


def images(a):
    T, lot = pd.read_csv(a.positions), []
    a.out.mkdir(parents=True, exist_ok=True)
    for folder, stamp, tail, east, north, tilt, side, when in SCENES:
        url = ROOT + f"{folder}_ST1_PAN2/IMG_ST1_{stamp}_PAN2_ORT_{tail}.TIF"
        url = urllib.parse.quote(url, safe=":/")
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open("/vsicurl/" + url) as s:
            tf, w, h, crs, b = s.transform, s.width, s.height, s.crs, s.bounds
            first, last = (int(s.get_tag_item(f"BLOCK_OFFSET_0_{r}", "TIFF", bidx=1)) for r in (0, h - 1))
        if last - first != (h - 1) * w * 2:
            raise SystemExit(f"{stamp} : lignes non contiguës")
        x, y = Transformer.from_crs(4326, crs, always_xy=True).transform(T.lon.to_numpy(), T.lat.to_numpy())
        inside = (x > b[0] + 60) & (x < b[2] - 60) & (y > b[1] + 60) & (y < b[3] - 60)
        P, x, y = T.loc[inside, ["id"]].copy(), x[inside], y[inside]
        c, r = ~tf * (x, y)
        r0, r1 = int(max(r.min() - AROUND, 0)) // 4 * 4, int(min(r.max() + AROUND, h)) // 4 * 4
        c0, c1 = int(max(c.min() - AROUND, 0)) // 4 * 4, int(min(c.max() + AROUND, w)) // 4 * 4
        Z = np.zeros(((r1 - r0) // 2, (c1 - c0) // 2), np.uint16)

        def part(q, url=url, first=first, w=w, r0=r0, r1=r1, c0=c0, c1=c1, Z=Z):
            n = min(ROWS, r1 - q)
            A = np.frombuffer(fetch(url, first + q * w * 2, n * w * 2), "<u2").reshape(n, w)[:, c0:c1].astype(np.uint32)
            Z[(q - r0) // 2:(q - r0 + n) // 2] = (A[::2, ::2] + A[1::2, ::2] + A[::2, 1::2] + A[1::2, 1::2] + 2) // 4

        with cf.ThreadPoolExecutor(8) as ex:
            list(ex.map(part, [q for q in range(r0, r1, ROWS) if ((r > q - AROUND) & (r < q + ROWS + AROUND)).any()]))
        out = a.out / f"{stamp}.tif"
        with rasterio.open(out, "w", driver="GTiff", height=Z.shape[0], width=Z.shape[1], count=1, dtype="uint16", crs=crs, nodata=0,
                           transform=tf * Affine.translation(c0, r0) * Affine.scale(2), compress="deflate", predictor=2, tiled=True) as f:
            f.write(Z, 1)
        P["lon"], P["lat"] = Transformer.from_crs(crs, 4326, always_xy=True).transform(x + east, y + north)
        P.to_csv(out.with_suffix(".positions.csv"), index=False)
        lot.append(dict(scene=out, positions=out.with_suffix(".positions.csv"), off_nadir=tilt, view_azimuth=side, acquired=when))
        print(stamp, len(P), "positions", Z.shape, flush=True)
    pd.DataFrame(lot).to_csv(a.out / "lot.csv", index=False)


def bilan(a):
    Q = []
    for name, folder in (x.split("=") for x in a.sorties):
        Q += [pd.read_csv(f).assign(scene=f.stem, modele=name) for f in sorted(Path(folder).glob("*.csv"))]
    Q = pd.concat(Q)
    Q["jour"] = Q.scene.str.extract(r"(20\d{6})", expand=False)
    for (name, day), q in Q.groupby(["modele", "jour"]):
        k = q[q.status == "ok"]
        z = np.exp(1j * np.radians(k.yaw_deg)).mean()
        off = np.abs(diff(k.yaw_deg, np.degrees(np.angle(z)) % 360))
        print(f"{name} {day} : {len(k)} acceptées sur {(q.status != 'outside').sum()} dans l'image ; parc vers {np.degrees(np.angle(z)) % 360:.0f}°, "
              f"écart médian {np.median(off):.0f}°, {(off > 45).sum()} à plus de 45°")
    keep = ["scene", "modele", "id", "lon", "lat", "status", "yaw_deg", "half_width_90_deg", "confidence", "machine_yaw_deg", "shadow_yaw_deg", "reasons"]
    Q[keep].round(dict(lon=6, lat=6, yaw_deg=1, confidence=3, machine_yaw_deg=1, shadow_yaw_deg=1)).to_csv(a.out / "lectures.csv", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["images", "bilan"])
    ap.add_argument("--positions", type=Path, help="CSV id, lon, lat des éoliennes")
    ap.add_argument("--sorties", nargs="+", default=[], help="nom=dossier")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    {"images": images, "bilan": bilan}[a.etape](a)
