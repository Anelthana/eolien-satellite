"""Essai contre le relevé laser d'Out Newton (docs/protocole_laser.md).

python scripts/47_laser_exam.py cut photos/*.zip --chips vignettes/          # demande ecw2tiff
python scripts/47_laser_exam.py read --chips vignettes/ --truth results/laser_passages.csv --out results/laser_lectures.csv
"""

import argparse
import importlib.util
import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("truth", Path(__file__).with_name("46_laser_truth.py"))
HALF, FINE = 130, 0.2  # demi-côté et pas des vignettes (m)
PART, MARGE = 0.65, 0.2  # passage gardé ; avant et arrière jugés
RUNS = {  # nom : (pas en m, réseaux, gros plan)
    "50 cm": (0.5, None, 1.0),
    "20 cm": (0.2, None, 1.0),
    "80 cm": (0.8, None, 1.0),
    "50 cm, monde": (0.5, "models/monde", 1.0),
    "50 cm, gros plan": (0.5, None, 1.7),
}


def cut(a):
    """Une vignette de 260 m par machine et par jour de prise de vue."""
    from ecw2tiff import EcwReader

    a.chips.mkdir(parents=True, exist_ok=True)
    n = round(2 * HALF / FINE)
    for path in a.archives:
        chips = {}
        with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
            for name in z.namelist():
                days = re.search(r"_(20\d{6})_(20\d{6})", name)
                if not name.endswith(".ecw") or not days or days[1] != days[2]:
                    continue
                r = EcwReader(z.extract(name, tmp))
                c, (ox, oy) = r.info["cell_size"][0], r.info["origin"]
                k = round(FINE / c)
                for j, (x, y) in truth.MACHINES.items():
                    left, top = round((x - HALF - ox) / c), round((oy - y - HALF) / c)
                    x0, y0 = max(left, 0), max(top, 0)
                    x1, y1 = min(left + n * k, r.info["width"]), min(top + n * k, r.info["height"])
                    if x1 <= x0 or y1 <= y0:
                        continue
                    raw, w, h, bands = r.tile(x0, y0, x1 - x0, y1 - y0, encode="raw")
                    im = np.frombuffer(raw, np.uint8).reshape(h, w, bands)[:, :, :3]
                    full = chips.setdefault((days[1], j), np.zeros((n * k, n * k, 3), np.uint8))
                    part = full[y0 - top : y0 - top + h, x0 - left : x0 - left + w]
                    seen = im.max(2) > 8  # le vide des bords n'est pas tout à fait noir
                    part[seen] = im[seen]
        for (day, j), full in chips.items():
            k = full.shape[0] // n
            small = full.reshape(n, k, n, k, 3).mean((1, 3)).round().astype(np.uint8)
            np.save(a.chips / f"{day}_{j}.npy", small)
        print(path, sorted({d for d, _ in chips}), len(chips), flush=True)


def reference(path):
    """Par jour et par machine : axe moyen, écart entre passages, azimut complet s'il est sûr."""
    import pandas as pd

    t = pd.read_csv(path, dtype=dict(debut=str, fin=str))
    t = t[(t.debut == t.fin) & (t.part >= PART)]
    out = {}
    for (day, j), g in t.groupby(["debut", "machine"]):
        a = np.radians(g.azimut.to_numpy())
        axis = np.degrees(np.angle(np.exp(2j * a).mean())) / 2 % 180
        spread = np.abs((g.azimut - axis + 90) % 180 - 90).max() * (len(g) > 1)
        mean = np.degrees(np.angle(np.exp(1j * a).mean())) % 360
        sure = (g.marge >= MARGE).any() and (np.cos(a[:, None] - a) > 0).all()
        out[day, j] = dict(laser=round(axis, 1), ecart_passages=round(spread, 1), laser_360=round(mean, 1) if sure else np.nan)
    return out


def read(a):
    import cv2
    import pandas as pd
    import rasterio
    from pyproj import Transformer

    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene

    ref, lonlat, rows = reference(a.truth), Transformer.from_crs(27700, 4326, always_xy=True), []
    engines = {m: Engine(m) if m else Engine() for m in {r[1] for r in RUNS.values()}}
    with tempfile.TemporaryDirectory() as tmp:
        for (day, j), t in sorted(ref.items()):
            chip = a.chips / f"{day}_{j}.npy"
            if not chip.exists():
                continue
            im, (x, y) = np.load(chip), truth.MACHINES[j]
            lon, lat = lonlat.transform(x, y)
            for name, (g, models, zoom) in RUNS.items():
                n = round(2 * HALF / g)
                small = im if g == FINE else cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA)
                scene = Path(tmp) / f"{day}_{j}.tif"
                grid = rasterio.transform.from_origin(x - HALF, y + HALF, 2 * HALF / n, 2 * HALF / n)
                with rasterio.open(scene, "w", driver="GTiff", width=n, height=n, count=3, dtype="uint8", crs="EPSG:27700", transform=grid) as dst:
                    dst.write(small.transpose(2, 0, 1))
                s = Settings(use_context=False, use_shadow=False, close_up=zoom, hub_height=a.hub_height)
                got, _ = process_scene(scene, [dict(id=str(j), lon=lon, lat=lat)], engines[models], s)
                r = got[0]
                az = r["yaw_deg"]
                row = dict(jour=day, machine=j, essai=name, statut=r["status"], **t, lu=None if az is None else round(az, 1), marge_90=r["half_width_90_deg"])
                if az is not None and np.isfinite(az):
                    row["ecart"] = round(abs((az - t["laser"] + 90) % 180 - 90), 1)
                    if np.isfinite(t["laser_360"]):
                        row["inverse"] = abs((az - t["laser_360"] + 180) % 360 - 180) > 90
                rows.append(row)
    d = pd.DataFrame(rows)
    d.to_csv(a.out, index=False)
    for name in RUNS:
        e = d[d.essai == name]
        ok = e[e.statut == "ok"]
        print(f"{name:18s} {len(e)} machines, {len(ok)} acceptées ; écart médian {ok.ecart.median():.1f}°, 90 % sous {ok.ecart.quantile(0.9):.1f}°,", end=" ")
        print(
            f"maximum {ok.ecart.max():.1f}° ; inversions {int(ok.inverse.sum())}/{ok.inverse.notna().sum()} ; dans la marge annoncée {(ok.ecart <= ok.marge_90).sum()}/{len(ok)}"
        )


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("cut")
    p.add_argument("archives", nargs="+")
    p.add_argument("--chips", type=Path, required=True)
    p.set_defaults(run=cut)
    p = sub.add_parser("read")
    p.add_argument("--chips", type=Path, required=True)
    p.add_argument("--truth", required=True)
    p.add_argument("--hub-height", type=float, default=47)
    p.add_argument("--out", required=True)
    p.set_defaults(run=read)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    truth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(truth)
    main()
