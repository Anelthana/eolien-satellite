"""L'éolienne du Chili sur cinq ans d'images jamais lues (docs/protocole_solutions.md, essai 56).

    pip install rasterio pandas opencv-python shapely
    python scripts/131_chile_unread_years.py lire --turbines turbines.parquet   # images de l'INPE, 2020 à janvier 2025 -> results/chili_2020_lectures.csv
    python scripts/131_chile_unread_years.py juger                              # sans image -> results/chili_2020_bilan.json

  Images : CBERS-4A WPM, bande panchromatique à 2 m, INPE, CC BY 4.0, https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L4-DN-1. Non redistribuées ici.
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import importlib
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT = ROOT / "results" / "chili_2020_lectures.csv", ROOT / "results" / "chili_2020_bilan.json"
STAC, DATA = "https://data.inpe.br/bdc/stac/v1/search", "https://data.inpe.br/bdc/data/CB4A-WPM-L4-DN/"
AT, UNTIL = (-68.96, -22.89), "2025-02-01"  # le parc ; tout ce qui suit a déjà été lu à l'essai 3
TARGET = (-68.960987, -22.884789)  # désignée le 27 décembre 2026
AGREE, FAR, NEEDED = 20, 45, 3  # voisines d'accord à tant de degrés ; au-delà, la date ne compte pas ; voisines d'accord qu'il faut (sur 4)
DRAWS = 20000


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


def middle(a):
    m = np.degrees(np.angle(np.exp(1j * np.radians(a)).mean()))
    return (m + np.median(diff(a, m))) % 360


class Catalogue:
    """Remplace l'archive d'Amazon de 63_cbers.py par le catalogue de l'INPE, plus complet."""

    def __init__(self, lon, lat):
        q = json.dumps(dict(collections=["CB4A-WPM-L4-DN-1"], intersects=dict(type="Point", coordinates=[lon, lat]), limit=500)).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request(STAC, data=q, headers={"User-Agent": "eolien-research/1.0", "Content-Type": "application/json"}), timeout=60))
        self.scenes = {(f["properties"]["datetime"][:19], f["assets"]["BAND0"]["href"].removeprefix(DATA).removesuffix("_BAND0.tif")) for f in r["features"] if f["properties"]["datetime"] < UNTIL}

    def over(self, lon, lat):
        return self.scenes


def lire(a):
    import rasterio
    sys.path.insert(0, str(ROOT / "scripts"))  # les processus de lecture doivent retrouver ce module par son nom
    c = importlib.import_module("63_cbers")
    c.BUCKET, download = DATA, c.chip

    def chip(path, lon, lat, half):  # chaque morceau est gardé : 150 Mo à relire sinon
        f = a.work / "morceaux" / (path.rsplit("/", 1)[1] + ".npz")
        if not f.exists():
            got = download(path, lon, lat, half)
            if got is None:
                return None
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(f, im=got[0], tr=np.array(got[1])[:6], epsg=got[2])
        z = np.load(f)
        return z["im"], rasterio.Affine(*z["tr"]), int(z["epsg"])
    c.chip = chip

    def save(path, image, corner, epsg):  # comme l'original, mais compressé
        path.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(path, "w", driver="GTiff", width=image.shape[1], height=image.shape[0], count=1, dtype="uint16", crs=f"EPSG:{epsg}", compress="deflate", predictor=2, transform=rasterio.Affine(c.GSD, 0, corner[0], 0, -c.GSD, corner[1])) as f:
            f.write(np.clip(image, 0, 65535).astype(np.uint16), 1)
        return str(path)
    c.save = save
    A = Catalogue(*AT)
    print(len(A.scenes), "scènes")
    c.read_farm("atacama", *AT, A, pd.read_parquet(a.turbines), a).to_csv(READINGS, index=False)


def gaps(d, m, near=4):
    """Écart d'une machine à la médiane de ses quatre plus proches voisines, date par date : (heure, écart, vent des voisines)."""
    p = d.drop_duplicates("m").set_index("m")[["lon", "lat"]]
    r = np.hypot((p.lon - p.lon[m]) * np.cos(np.radians(p.lat[m])), p.lat - p.lat[m]).drop(m).nsmallest(near).index
    y, out = d[d.statut == "ok"].pivot(index="t", columns="m", values="lu").reindex(columns=p.index), []
    for t, q in y.iterrows():
        v = q[r].dropna().to_numpy()
        if np.isnan(q[m]) or len(v) < NEEDED:
            continue
        w = middle(v)
        e = float(diff(q[m], w))
        if (np.abs(diff(v, w)) <= AGREE).sum() >= NEEDED and abs(e) <= FAR:
            out.append((t, e, w))
    return pd.DataFrame(out, columns=["t", "ecart", "vent"]), list(r)


def summary(e):
    n = len(e)
    return dict(dates=n, mediane=round(float(e.ecart.median()), 1) if n else None, a_gauche=int((e.ecart < 0).sum()))


def judge():
    d = pd.read_csv(READINGS)
    p = d.drop_duplicates("m").set_index("m")
    m = int(np.hypot(p.lon - TARGET[0], p.lat - TARGET[1]).idxmin())
    e, near = gaps(d, m)
    s = summary(e)
    east, west = e[(e.vent < 135)], e[(e.vent >= 180) & (e.vent < 315)]
    y = d[d.statut == "ok"].pivot(index="t", columns="m", values="lu")
    pairs = {int(k): summary(pd.DataFrame(dict(ecart=[x for x in diff(y.loc[e.t, m], y.loc[e.t, k]) if abs(x) <= FAR]))) for k in near}
    rest = {int(k): summary(gaps(d, k)[0]) for k in p.index if k != m}
    rng, z = np.random.default_rng(56), [y.loc[t, [m, *near]].dropna().to_numpy() for t in e.t]
    draws = np.empty((DRAWS, len(z)))  # hasard : à chaque date, n'importe laquelle des cinq tient le rôle de la suspecte
    for j, v in enumerate(z):
        g = np.array([diff(v[i], middle(np.delete(v, i))) for i in range(len(v))])
        draws[:, j] = rng.choice(g, DRAWS)
    b = dict(machine=m, voisines=[int(k) for k in near], jours_nets=int(d.t.nunique()), du=str(d.t.min())[:10], au=str(d.t.max())[:10], **s, vent_est=summary(east), vent_ouest=summary(west), face_a_chaque_voisine=pairs, autres_machines=rest,
             hasard=round(float((np.median(draws, 1) <= s["mediane"]).mean()), 5))
    b["132"] = s["dates"] >= 20 and s["mediane"] <= -8 and s["a_gauche"] >= 0.8 * s["dates"]
    b["133"] = all(q["dates"] >= 5 and q["mediane"] <= -5 for q in (b["vent_est"], b["vent_ouest"]))
    b["134"] = b["hasard"] <= 0.001 and all(abs(q["mediane"]) < abs(s["mediane"]) for q in rest.values() if q["dates"] >= 10)
    b["135"] = all(q["dates"] >= 10 and q["mediane"] <= -5 for q in pairs.values())
    REPORT.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return b


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("lire", "juger"))
    p.add_argument("--turbines", type=Path)
    p.add_argument("--work", type=Path, default=Path("cbers_chili"))
    p.add_argument("--processus", type=int, default=4)
    a = p.parse_args()
    if a.quoi == "lire":
        lire(a)
    else:
        print(json.dumps(judge(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
