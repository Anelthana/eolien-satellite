"""La machine du Brésil a-t-elle changé en 2021 ? Les images CBERS-4A relues à l'œil et à l'aveugle (docs/protocole_solutions.md, essai 24).

    python scripts/95_brazil_change.py vignettes --work DOSSIER    # DOSSIER : celui de « 63_cbers.py lire --parc c01 » -> DOSSIER/bresil/ et results/bresil_cle.csv
    python scripts/95_brazil_change.py juger                       # sans image -> results/bresil_bilan.json
"""
import argparse
import importlib.util
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
SUSPECT, BESIDE, GROUP, TURN = 5, 3, [0, 1, 3, 4, 5], "2021"
SIDE, ACROSS = 300, 200  # pixels d'une vignette ; largeur montrée (m)


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def around(read, m):
    """{date : direction médiane des autres machines du groupe}, quand trois au moins sont d'accord à 20° près."""
    middle, out = sibling("88_google_earth").middle, {}
    for t, g in read[read.machine.isin(GROUP) & (read.machine != m)].groupby("date"):
        v = g.direction.dropna().tolist()
        if len(v) >= 3 and (np.abs(diff(np.array(v), middle(v))) <= 20).sum() >= 3:
            out[t] = middle(v)
    return out


def cbers():
    d = pd.read_csv(ROOT / "results/cbers_lectures.csv")
    return d[(d.parc == "c01") & (d.statut == "ok") & d.lu.notna()].rename(columns=dict(t="date", m="machine", lu="direction")).drop_duplicates(["date", "machine"])


def chip(path, lon, lat, across=ACROSS, side=SIDE):
    """Carré d'une image recalée, autour d'une machine, nord en haut."""
    import cv2
    import rasterio
    from rasterio.warp import transform
    with rasterio.open(path) as f:
        (x,), (y,) = transform("EPSG:4326", f.crs, [lon], [lat])
        c, r = ~f.transform * (x, y)
        p = cv2.getRectSubPix(f.read(1).astype(np.float32), (round(across / f.res[0]),) * 2, (c - 0.5, r - 0.5))
    lo, hi = np.percentile(p, [0.5, 99.7])
    return cv2.resize(np.uint8(np.clip((p - lo) / (hi - lo), 0, 1) * 235), (side, side), interpolation=cv2.INTER_CUBIC)


def images(work):
    """{date : fichier} des images recalées du parc."""
    d = pd.read_csv(ROOT / "results/cbers_lectures.csv")
    days, files = sorted(d[d.parc == "c01"].t.unique()), sorted((work / "c01").glob("[0-9]*.tif"))
    assert len(days) == len(files), (len(days), len(files))
    return dict(zip(days, files, strict=True))


def vignettes(a):
    import cv2
    read, rng, files = cbers(), np.random.default_rng(24), images(a.work)
    every = pd.read_csv(ROOT / "results/cbers_lectures.csv")
    at = every[every.parc == "c01"].drop_duplicates("m").set_index("m")
    k = pd.DataFrame([(m, t) for m in (SUSPECT, BESIDE) for t in around(read, m)], columns=["machine", "date"])
    k["tour"] = rng.integers(360, size=len(k))
    k = k.iloc[rng.permutation(len(k))].reset_index(drop=True)
    k.insert(0, "vignette", [f"B{i + 1:02d}" for i in range(len(k))])
    out, chips = a.work / "bresil", []
    out.mkdir(exist_ok=True)
    for r in k.itertuples():
        big = chip(files[r.date], at.lon[r.machine], at.lat[r.machine], ACROSS * 1.45, round(SIDE * 1.45))
        h, cut = big.shape[0] / 2, round(big.shape[0] / 2 - SIDE / 2)
        im = cv2.warpAffine(big, cv2.getRotationMatrix2D((h, h), -r.tour, 1), big.shape[:2], flags=cv2.INTER_CUBIC)[cut:cut + SIDE, cut:cut + SIDE].copy()
        im = cv2.resize(im, (2 * SIDE, 2 * SIDE), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, r.vignette, (8, 34), 0, 1, 255, 2)
        chips.append(im)
    for n in range(0, len(chips), 6):
        some = chips[n:n + 6] + [np.zeros_like(chips[0])] * (6 - len(chips[n:n + 6]))
        cv2.imwrite(str(out / f"g{n // 6}.jpg"), np.vstack([np.hstack(some[:3]), np.hstack(some[3:])]))
    k.to_csv(ROOT / "results/bresil_cle.csv", index=False)
    print(len(k), "vignettes")


def rank(before, after):
    """Test de rang exact, d'un seul côté : part des partages où « après » est au moins aussi haut."""
    r = pd.Series([*before, *after]).rank().to_numpy()
    seen, sums = r[len(before):].sum(), [r[list(c)].sum() for c in combinations(range(len(r)), len(after))]
    return float(np.mean(np.array(sums) >= seen - 1e-9))


def series(m):
    """Après coup : [(date, direction des voisines, écart plafonné à 60°, source)], les deux jeux d'images ensemble."""
    earth = pd.read_csv(ROOT / "results/google_earth_bresil_lectures.csv").merge(pd.read_csv(ROOT / "data/google_earth_cle_sud.csv")[["lettre", "machine"]], on="lettre")
    out = []
    for name, d in (("cbers", cbers()), ("google_earth", earth[earth.sur == "oui"])):
        way, mine = around(d, m), d[d.machine == m].set_index("date").direction
        out += [(t[:10], round(w), round(float(np.clip(diff(mine[t], w), -60, 60)), 1), name) for t, w in way.items() if t in mine.index]
    return sorted(out)


def shuffled(x, rng, times=3000):
    """Hasard de la meilleure date de changement (3 dates au moins de chaque côté), quand les dates sont mélangées."""
    n, k = len(x), np.arange(3, len(x) - 2)
    ranks = pd.Series(x).rank().to_numpy()
    scale = np.sqrt((n + 1) * k / (12 * (n - k)))
    best = lambda r: float(np.max(np.abs(np.array([r[i:].mean() for i in k]) - (n + 1) / 2) / scale))
    seen = best(ranks)
    return (1 + sum(best(rng.permutation(ranks)) >= seen - 1e-9 for _ in range(times))) / (times + 1)


def later():
    """Après coup : chaque machine du groupe avant et depuis 2021, et la suspecte selon le vent."""
    rng, out = np.random.default_rng(24), {}
    for m in GROUP:
        s = series(m)
        north = {when: [e for t, w, e, _ in s if (t < TURN) == early and (w >= 300 or w <= 30)] for when, early in (("avant", True), ("depuis", False))}
        out[m] = dict(dates=len(s), avant=round(float(np.median([q[2] for q in s if q[0] < TURN])), 1), depuis=round(float(np.median([q[2] for q in s if q[0] >= TURN])), 1), hasard=round(shuffled([q[2] for q in s], rng), 4), vent_du_nord=north)
    return dict(machines=out, suspecte=series(SUSPECT))


def juger(a=None):
    read = cbers()
    k = pd.read_csv(ROOT / "results/bresil_cle.csv").merge(pd.read_csv(ROOT / "results/bresil_oeil.csv"), on="vignette")
    tool = read.set_index(["machine", "date"]).direction
    k["vu"], out = (k.direction - k.tour) % 360, {}
    for name, m in (("machine_5", SUSPECT), ("voisine_3", BESIDE)):
        way = around(read, m)
        rows = [dict(date=r.date[:10], ecart=round(float(diff(r.vu, way[r.date])), 1), outil=round(float(diff(tool[m, r.date], way[r.date])), 1) if (m, r.date) in tool.index else None) for r in k[(k.machine == m) & k.vu.notna()].sort_values("date").itertuples()]
        before, after = ([q["ecart"] for q in rows if (q["date"] < TURN) == early] for early in (True, False))
        out[name] = dict(dates=rows, avant=round(float(np.median(before)), 1) if before else None, depuis=round(float(np.median(after)), 1) if after else None, n=[len(before), len(after)], p=round(rank(before, after), 5) if before and after else None)
    s, n = out["machine_5"], out["voisine_3"]
    enough = s["n"][0] >= 3 and s["n"][1] >= 5
    out["critere_45"] = bool(s["depuis"] - s["avant"] >= 15 and s["p"] < 0.01 and abs(n["depuis"] - n["avant"]) < 10) if enough else "non mesuré"
    out["apres_coup"] = later()
    if a:
        (ROOT / "results/bresil_bilan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["vignettes", "juger"])
    ap.add_argument("--work", type=Path, default=Path("cbers"))
    A = ap.parse_args()
    dict(vignettes=vignettes, juger=juger)[A.etape](A)
