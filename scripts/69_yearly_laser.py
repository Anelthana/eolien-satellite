"""Le laser voit-il les mêmes écarts que les photos annuelles ? (docs/protocole_solutions.md, critère 15)

Le relevé laser des Pays-Bas, AHN4 (2020 à 2022), donne la direction du rotor à la seconde, sans photo et sans l'outil. Il est lu par morceaux dans le miroir ouvert de Flai
(https://github.com/flai-ai/open-lidar-data), et mesuré comme pour les essais laser (docs/protocole_laser.md).

    python scripts/69_yearly_laser.py lire --turbines turbines.parquet   # machines des Pays-Bas de results/annuel_lectures.csv -> results/annuel_laser.csv
    python scripts/69_yearly_laser.py bilan                              # sans laser -> results/annuel_laser_bilan.json
"""
import argparse
import importlib
import json
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from eolien import offsets
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READINGS, LASER, REPORT = (ROOT / "results" / f for f in ("annuel_lectures.csv", "annuel_laser.csv", "annuel_laser_bilan.json"))
SURVEY = "NL/AHN/AHN4_2020-2022"
MINUTES, OTHERS, CLOSE = 15, 4, 20  # machines vues ensemble : à moins de 15 minutes ; il en faut quatre autres ; d'accord à 20° près


def tools():
    sys.path.insert(0, str(Path(__file__).parent))
    points, exam = importlib.import_module("59_laser_points"), importlib.import_module("49_laser_us_exam")
    points.COTE = 2 * points.NEAR  # sans photo à refaire, le voisinage de la machine suffit
    return points, exam


def one(job):
    """Passages laser d'une machine : jour, heure, direction du rotor. Même tri des points, même ajustement et mêmes refus que dans les essais laser."""
    work, w, around = job
    points, exam = tools()
    points.SOURCES[SURVEY] = (SURVEY, 28992)
    cloud = points.lire_dalles(w, 28992, SURVEY)
    near = np.hypot(cloud[:, 0], cloud[:, 1])
    if (near < 15).sum() < 5:
        return w.id, []
    cloud = cloud[(near < 15) | (cloud[:, 2] > np.percentile(cloud[near < 15][:, 2], 5) + 15)]  # le sol, loin du mât, ne sert qu'à refaire une photo
    out = []
    for c in points.couples(work, w, around, cloud):
        f = work / "pts" / f"{c['id']}.npy"
        out += [q | dict(jour=c["jour"]) for q in exam.passages(f, tirages=8)]
        f.unlink()
        (work / "ph" / f"{c['id']}.tif").unlink()
    return w.id, out


def survey(farms, turbines):
    """Machines de ``farms`` (parc, m, id, lon, lat) couvertes par le relevé, et leurs voisines."""
    points, _ = tools()
    catalogue = importlib.import_module("60_data_catalogue")
    epsg, boxes, name = catalogue.emprises(f"data/{SURVEY}/")
    every = catalogue.couvertes(pd.read_parquet(turbines), epsg, boxes)
    x, jobs = every[["x", "y"]].to_numpy(), []
    for w in every.merge(farms[["parc", "m", "id"]], on="id").to_dict("records"):
        v = x - [w["x"], w["y"]]
        far = np.hypot(*v.T)
        jobs.append((SimpleNamespace(**w | dict(source=SURVEY, case=w["parc"], fichiers=" ".join(map(name, w["fichiers"])))), v[(far > 8) & (far < 2 * points.NEAR)]))
    return jobs


def lire(a, farms=None):
    d = pd.read_csv(READINGS) if farms is None else farms
    d = d[d.source == "nl"].drop_duplicates(["parc", "m"])
    for q in ("pts", "ph"):
        (a.work / q).mkdir(parents=True, exist_ok=True)
    jobs, rows = survey(d, a.turbines), []
    who = {w.id: (w.parc, w.m) for w, _ in jobs}
    with ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn")) as ex:
        for k, f in enumerate(as_completed([ex.submit(one, (a.work, *j)) for j in jobs]), 1):
            i, found = f.result()
            rows += [dict(parc=who[i][0], m=who[i][1], id=i, jour=q["jour"], utc=q["utc"], direction=q["azimut"], part=q["part"], marge=q["marge"], jeu=q.get("jeu"), points=q["points"]) for q in found]
            if k % 50 == 0:
                print(k, "sur", len(jobs), flush=True)
    return pd.DataFrame(rows).sort_values(["parc", "m", "jour", "utc"])


def measured(p):
    """Passages dont la direction est sûre : règle des essais laser."""
    return p[(p.part >= 0.6) & (p.marge >= 0.1) & (p.jeu <= 4)]


def middle(v):
    """Direction médiane d'un groupe de machines."""
    c = min(v, key=lambda a: np.abs(diff(v, a)).sum())
    return c + np.median(diff(v, c))


def gaps(p):
    """Écart au laser de chaque passage : direction de la machine moins celle des autres machines de la case vues au même moment, si elles sont d'accord entre elles."""
    out = []
    for (parc, day), g in measured(p).groupby(["parc", "jour"]):
        for r in g.itertuples():
            near = g[(g.m != r.m) & ((g.utc - r.utc).abs() * 60 <= MINUTES)]
            near = near.assign(far=(near.utc - r.utc).abs()).sort_values("far").drop_duplicates("m").direction.to_numpy()
            if len(near) < OTHERS:
                continue
            c = middle(near)
            gap = float(diff(r.direction, c))
            if (np.abs(diff(near, c)) < CLOSE).mean() >= offsets.MIN_SUPPORT and abs(gap) <= offsets.MAX_DEVIATION:
                out.append(dict(parc=parc, m=r.m, jour=day, laser=gap, autres=len(near)))
    return pd.DataFrame(out, columns=["parc", "m", "jour", "laser", "autres"])


def slope(x, y):
    return float(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())


def compare(both, rng, draws=4000):
    """Pente de l'écart au laser selon l'écart durable des photos, et son intervalle à 95 % : parcs tirés au sort."""
    farms, tries = [g for _, g in both.groupby("parc")], []
    for _ in range(draws):
        q = pd.concat([farms[i] for i in rng.integers(len(farms), size=len(farms))])
        tries.append(slope(q.photo, q.laser))
    return dict(machines=len(both), parcs=len(farms), pente=round(slope(both.photo, both.laser), 2), intervalle_95=[round(float(v), 2) for v in np.quantile(tries, (0.025, 0.975))],
                correlation=round(float(np.corrcoef(both.photo, both.laser)[0, 1]), 2))


def bilan():
    yearly = importlib.import_module("67_yearly_photos")
    d = pd.read_csv(READINGS)
    d, p = yearly.usable(yearly.dated(d[d.source == "nl"])), pd.read_csv(LASER)
    d = d.assign(parc=d.parc.str[:-3], pair=d.groupby(["parc", "m"]).cumcount() % 2)
    photo = d.groupby(["parc", "m"]).ecart_outil.agg(dates="size", photo="mean").join(d.pivot_table(index=["parc", "m"], columns="pair", values="ecart_outil").add_prefix("moitie_"))
    g = gaps(p)
    laser = g.groupby(["parc", "m"]).agg(laser=("laser", "median"), jours=("jour", "nunique"))
    both = photo[photo.dates >= 10].join(laser, how="inner").reset_index()
    half = np.corrcoef(both.moitie_0, both.moitie_1)[0, 1]
    out = dict(machines_lues=int(p.groupby(["parc", "m"]).ngroups), machines_mesurees=int(measured(p).groupby(["parc", "m"]).ngroups), avec_un_parc_d_accord=len(laser), jours=[g.jour.min(), g.jour.max()])
    out["pente"] = compare(both, np.random.default_rng(0)) | dict(pente_attendue=round(float(2 * half / (1 + half)), 2))  # l'écart des photos est lui-même bruité : la pente ne peut pas atteindre 1
    # la même pente, mais avec le laser de la plus proche voisine : un vent local toucherait les deux machines, un défaut une seule
    at, beside = d.drop_duplicates(["parc", "m"]).set_index(["parc", "m"])[["lon", "lat"]], []
    for parc, q in both.groupby("parc"):
        xy = at.loc[[(parc, m) for m in q.m]].to_numpy() * [np.cos(np.radians(at.loc[parc].lat.mean())) * 111, 111]
        beside += [dict(parc=parc, photo=q.photo.iloc[i], laser=q.laser.iloc[j]) for i in range(len(q)) if (j := yearly.beside(xy, range(len(q)), i)) is not None]
    out["pente_avec_la_voisine"] = compare(pd.DataFrame(beside), np.random.default_rng(0))
    big = both[both.photo.abs() >= 7]
    out["ecarts_de_7_ou_plus"] = dict(machines=len(big), meme_cote=int((np.sign(big.photo) == np.sign(big.laser)).sum()), photo=round(float(big.photo.abs().median()), 1), laser=round(float((np.sign(big.photo) * big.laser).median()), 1))
    known = json.loads(yearly.REPORT.read_text())
    out["machines_du_critere_13"] = [dict(case=s["case"], machine=s["machine"], photo=s["ecart"], toutes_les_autres_conditions=s["tenu"],
                                          laser=[dict(jour=q.jour, ecart=round(q.laser, 1), autres=int(q.autres)) for q in g[(g.parc == s["case"][:-3]) & (g.m == s["machine"])].itertuples()])
                                     for s in known["critere_13"] if s["case"].endswith("nl")]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "bilan"])
    ap.add_argument("--turbines", type=Path)
    ap.add_argument("--work", type=Path, default=Path("annuel_laser"))
    ap.add_argument("--processus", type=int, default=4)
    A = ap.parse_args()
    if A.etape == "lire":
        lire(A).to_csv(LASER, index=False)
    else:
        sys.path.insert(0, str(Path(__file__).parent))
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(json.dumps(B, indent=1, ensure_ascii=False))
