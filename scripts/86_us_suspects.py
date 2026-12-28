"""États-Unis, suite de 85_united_states.py : les machines suspectes d'après les photos, puis ce qu'en dit le laser (docs/protocole_solutions.md, essai 17).

    python scripts/86_us_suspects.py suspectes               # sans image -> results/usa_suspectes.csv
    python scripts/86_us_suspects.py laser --work us         # relevés 3DEP autour des suspectes -> results/usa_laser.csv.gz
    python scripts/86_us_suspects.py relief                  # relief autour des suspectes -> results/usa_relief.csv
    python scripts/86_us_suspects.py bilan                   # sans image -> results/usa_bilan.json

  Laser : USGS 3D Elevation Program, domaine public, dépôt usgs-lidar-public d'Amazon.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import importlib.util
import io
import json
import multiprocessing
import time
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
MACHINES, READINGS, SUSPECTS, LASER, RELIEF, EYE, REPORT = (ROOT / "results" / f for f in ("usa_machines.csv.gz", "usa_lectures.csv.gz", "usa_suspectes.csv", "usa_laser.csv.gz", "usa_relief.csv", "usa_oeil.csv", "usa_bilan.json"))
FLOOR, CAP, LEAST, SIZE, SHARE = 4.0, 2.5, 5, 10.0, 0.10  # dispersion du jour au moins (°) ; écart borné ; dates utiles ; écart durable (°) ; part du hasard dans la liste
DRAWS, AROUND, SOON = 200, 5000.0, 30  # tirages ; voisines pour le laser : à moins de tant de mètres et de minutes
FAR, CLEAN = 8.0, 0.05  # candidate du laser, et machine établie : écart au moins (°) ; part du hasard parmi les machines établies
EXAM = DATA = None


def sibling(name):
    spec = importlib.util.spec_from_file_location("s" + name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# --- les photos -----------------------------------------------------------------------------------------------------------------------------------------------------

def around(v):
    """Médiane de directions, à cheval ou non sur le nord."""
    v = np.asarray(v, float)
    c = np.degrees(np.angle(np.exp(1j * np.radians(v)).mean()))
    return (c + float(np.median(diff(v, c)))) % 360


class Sheet:
    """Une feuille : écarts utiles (machines x dates), chacun compté depuis la médiane du jour, positions et direction du parc à chaque date."""

    def __init__(self, name, d, at):
        self.name, self.ids, self.days = name, np.unique(d.id), np.unique(d.jour)
        self.gaps = np.full((len(self.ids), len(self.days)), np.nan)
        self.gaps[np.searchsorted(self.ids, d.id), np.searchsorted(self.days, d.jour)] = d.ecart_outil
        few = np.isfinite(self.gaps).sum(0) < LEAST
        self.gaps[:, few] = np.nan
        self.gaps = self.gaps - np.nanmedian(np.where(few, 0.0, self.gaps), 0)
        self.wind = np.array([around((g.lu - g.ecart_outil) % 360) for _, g in d.groupby("jour")])
        self.at = at.loc[self.ids]
        self.xy = np.c_[self.at.lon * np.cos(np.radians(self.at.lat.mean())), self.at.lat] * 111.0


def usable(d):
    """Lectures que ``eolien offsets`` garde."""
    from eolien.offsets import MAX_DEVIATION, MIN_SUPPORT
    return d[(d.statut == "ok") & d.ecart_outil.notna() & (d.accord >= MIN_SUPPORT) & (d.ecart_outil.abs() <= MAX_DEVIATION)]


def lasting(gaps, xy):
    """Écart durable de chaque machine (moyenne pesée par la dispersion du jour, écarts bornés, virage du vent retiré), sa netteté, et ses dates utiles."""
    from eolien.offsets import MIN_DATES, wind_turn
    ok = np.isfinite(gaps)
    n = ok.sum(1)
    with np.errstate(all="ignore"):
        own = np.where(n > 0, np.nanmedian(np.where(n[:, None] > 0, gaps, 0.0), 1), 0.0)
        left = np.where(ok, np.abs(gaps - own[:, None]), np.nan)
        day = ok.any(0)
        s = np.full(gaps.shape[1], 10.0)
        s[day] = np.maximum(1.4826 * np.nanmedian(left[:, day], 0), FLOOR)
    w = np.where(ok, s ** -2, 0.0)
    total = np.maximum(w.sum(1), 1e-12)
    size = (np.where(ok, np.clip(np.nan_to_num(gaps) / s, -CAP, CAP) * s, 0.0) * w).sum(1) / total
    some, bend = np.flatnonzero(n >= MIN_DATES), np.zeros(len(n))
    if len(some):
        bend[some] = wind_turn(xy[some], size[some])
    return size - bend, (size - bend) * np.sqrt(total), n, bend


def shuffled(gaps, rng):
    """Les mêmes écarts, redistribués chaque jour entre les machines vues ce jour-là."""
    q = gaps.copy()
    for t in range(gaps.shape[1]):
        k = np.flatnonzero(np.isfinite(gaps[:, t]))
        q[k, t] = gaps[rng.permutation(k), t]
    return q


def sheets(lot=None):
    d, t = pd.read_csv(READINGS), pd.read_csv(MACHINES).set_index("id")
    d = d if lot is None else d[d.lot == lot]
    ok = usable(d)
    return [Sheet(f, g, t) for f, g in ok.groupby("feuille") if g.id.nunique() >= LEAST]


def ties(n):
    """Machines comparées entre elles : même nombre de dates utiles, 11 et plus réunies."""
    return np.minimum(n, 11)


def by_luck(farms, seed=0, draws=DRAWS):
    """Tirages au sort : pour chaque machine et chaque tirage, sa feuille, sa place, ses dates utiles, son écart durable et sa netteté."""
    rng, out = np.random.default_rng(seed), []
    for f, s in enumerate(farms):
        for k in range(draws):
            size, z, n, _ = lasting(shuffled(s.gaps, rng), s.xy)
            i = np.flatnonzero(n >= LEAST)
            out.append(np.c_[np.full(len(i), f), np.full(len(i), k), i, n[i], size[i], z[i]])
    return np.concatenate(out)


def chance(n, z, luck):
    """Part des tirages, à nombre de dates égal, dont la netteté est au moins celle-là."""
    p = np.ones(len(z))
    for k in np.unique(ties(n)):
        if k >= LEAST:
            q, i = np.sort(np.abs(luck[ties(luck[:, 3]) == k, 5])), ties(n) == k
            p[i] = (1 + len(q) - np.searchsorted(q, np.abs(z[i]) - 1e-12)) / (1 + len(q))
    return p


def suspects(farms, luck=None):
    """Les machines suspectes d'un lot, et ce que le hasard y mettrait."""
    luck = by_luck(farms) if luck is None else luck
    rows = []
    for s in farms:
        size, z, n, bend = lasting(s.gaps, s.xy)
        rows += [dict(feuille=s.name, id=int(s.ids[i]), dates=int(n[i]), ecart=float(size[i]), z=float(z[i]), virage=float(bend[i])) for i in np.flatnonzero(n >= LEAST)]
    r = pd.DataFrame(rows)
    r["hasard"] = chance(r.dates.to_numpy(), r.z.to_numpy(), luck)
    r = r.sort_values("hasard", kind="stable").reset_index(drop=True)
    good = np.flatnonzero(r.hasard <= SHARE * np.arange(1, len(r) + 1) / len(r))
    level = float(r.hasard.iloc[good[-1]]) if len(good) else 0.0
    r["suspecte"] = (r.hasard <= level) & (r.ecart.abs() >= SIZE)
    p = chance(luck[:, 3], luck[:, 5], luck)
    return r, dict(machines=len(r), seuil=level, suspectes=int(r.suspecte.sum()), par_hasard=round(float(((p <= level) & (np.abs(luck[:, 4]) >= SIZE)).sum() / (luck[:, 1].max() + 1)), 1))


# --- le laser -------------------------------------------------------------------------------------------------------------------------------------------------------

def surveys(work, t):
    """Relevés pris après l'installation de chaque machine : l'étape « jours » de 48_laser_us_data.py, sur toutes les machines."""
    f = work / "laser.csv"
    if not f.exists():
        t.reset_index()[["id", "lon", "lat"]].to_csv(work / "eoliennes.csv", index=False)
        sibling("48_laser_us_data").jours(argparse.Namespace(work=work))
    q = pd.read_csv(f).merge(t[["annee", "feuille"]], left_on="id", right_index=True)
    return q[q.jour.str[:4].astype(int) > q.annee].drop_duplicates(["id", "projet"])[["id", "projet", "feuille"]]


def cloud(m, base, spots, threads=16):
    """Points laser autour de chaque machine d'un relevé : {id: (altitude du sol, points est, nord, altitude, heure GPS)}. Un point va à la machine la plus proche."""
    import laspy
    X, c = m.mercator(spots), np.cos(np.radians(spots.lat.to_numpy()))
    got = [[] for _ in range(len(spots))]

    def one(kv):
        p = laspy.read(io.BytesIO(m.get(f"{base}ept-data/{kv[0]}.laz").content))
        P = np.c_[p.x, p.y, p.z, p.gps_time]
        for i in kv[1]:
            Q = P[(np.abs(P[:, :2] - X[i]) * c[i] < m.NEAR).all(1)]
            if len(Q):
                got[i].append(np.c_[(Q[:, :2] - X[i]) * c[i], Q[:, 2:]])
    with cf.ThreadPoolExecutor(threads) as ex:
        list(ex.map(one, m.noeuds(base, X, m.NEAR / c).items()))
    out = {}
    for i, v in enumerate(got):
        P = np.concatenate(v) if v else np.zeros((0, 4))
        r = np.hypot(P[:, 0], P[:, 1])
        if (r < 15).sum() < 5:
            continue
        ground = float(np.percentile(P[r < 15][:, 2], 5))
        P = P[(P[:, 2] - ground > 15) & (r < m.NEAR)]
        V = (X - X[i]) * c[i]
        for w in V[(np.hypot(*V.T) > 8) & (np.hypot(*V.T) < 150)]:
            P = P[np.hypot(P[:, 0], P[:, 1]) < np.hypot(*(P[:, :2] - w).T)]
        out[int(spots.id.iloc[i])] = ground, P
    return out


def orient(e, who, ground, P):
    """Orientation de la machine à chaque passage de l'avion : la mesure de 49_laser_us_exam.py. Renvoie les lignes, et les points de chaque passage."""
    P, out, points = P[np.argsort(P[:, 3])], [], {}
    for k, p in enumerate(np.split(P, np.flatnonzero(np.diff(P[:, 3]) > 10) + 1)):
        Q, hub = e.clean(p, ground) if len(p) >= 25 else (p[:0], 0)
        r = e.fit(Q, hub) if len(Q) >= 25 else None
        if r and r["part"] >= e.PART and r["marge"] >= e.MARGE:
            when = dt.datetime(1980, 1, 6) + dt.timedelta(seconds=float(p[:, 3].mean()) + 1e9 - 18)
            out.append(dict(id=int(who), passage=k, utc=when.isoformat(timespec="seconds"), points=len(Q), moyeu=round(hub - ground, 1), rayon=r["rayon"], azimut=r["azimut"]))
            points[f"{who}_{k}"] = np.c_[Q[:, :2], Q[:, 2] - hub].astype(np.float32)
    return out, points


def begin():
    global EXAM, DATA
    import requests
    EXAM, DATA = sibling("49_laser_us_exam"), sibling("48_laser_us_data")
    DATA.web.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=32))


def survey(job):
    """Un relevé sur une feuille : les machines y sont mesurées, et leurs points gardés."""
    kept, name, spots = Path(job[0]), job[1], pd.DataFrame(job[2])
    if not kept.exists():
        rows, points = [], {}
        for who, (ground, P) in cloud(DATA, f"{DATA.EPT}{name}/", spots).items():
            r, p = orient(EXAM, who, ground, P)
            rows, points = rows + r, points | p
        np.savez_compressed(kept.with_suffix(".npz"), **points)
        kept.with_suffix(".tmp").write_text(json.dumps(rows), encoding="utf-8")
        kept.with_suffix(".tmp").replace(kept)
    return json.loads(kept.read_text(encoding="utf-8"))


def laser(a):
    """Toutes les machines des feuilles, relevé par relevé."""
    p, t = sibling("85_united_states"), pd.read_csv(MACHINES).set_index("id")
    want = surveys(a.work, t)
    want = want[want.feuille.isin(set(p.TRIAL) if a.essai else set(p.lot(t, 1)) | set(p.lot(t, 2)))]
    kept, spots = a.work / "mesures", t.reset_index()[["id", "lon", "lat"]].set_index("id")
    kept.mkdir(exist_ok=True)
    jobs = {(q, f): (str(kept / f"{q}__{f}.json"), q, spots.loc[g.id].reset_index().sort_values(["lat", "lon"]).to_dict("records")) for (q, f), g in want.groupby(["projet", "feuille"]) if len(g) >= LEAST}
    first = set(p.lot(t, 1))
    jobs = {k: jobs[k] for k in sorted((list(jobs)[i] for i in np.random.default_rng(0).permutation(len(jobs))), key=lambda k: k[1] not in first)}  # le lot 1 d'abord, puis dans un ordre tiré au sort
    print(len(jobs), "relevés de feuille,", sum(len(j[2]) for j in jobs.values()), "machines à mesurer", flush=True)
    rows, lost, start = [], [], time.time()
    with cf.ProcessPoolExecutor(a.processus, multiprocessing.get_context("spawn"), initializer=begin) as ex:
        todo = {ex.submit(survey, j): k for k, j in jobs.items()}
        for n, f in enumerate(cf.as_completed(todo), 1):
            if f.exception():
                lost.append(todo[f])
            else:
                rows += [dict(projet=todo[f][0], feuille=todo[f][1]) | r for r in f.result()]
            if n % 50 == 0:
                print(n, "relevés sur", len(jobs), ";", len(rows), "passages ;", round(time.time() - start), "s ;", len(lost), "en échec", flush=True)
        for k in lost:  # panne du serveur : une seconde fois, à la fin
            f = ex.submit(survey, jobs[k])
            if f.exception():
                print("relevé perdu :", k, str(f.exception())[:160], flush=True)
            else:
                rows += [dict(projet=k[0], feuille=k[1]) | r for r in f.result()]
    d = pd.DataFrame(rows).sort_values(["feuille", "projet", "utc", "id"])
    d.drop(columns="passage").to_csv(LASER if not a.essai else a.work / "essai.csv", index=False)
    d.to_csv(a.work / "passages.csv", index=False)
    print(len(d), "passages mesurés,", d.id.nunique(), "machines ;", round(time.time() - start), "s", flush=True)


# --- le laser, machine par machine ------------------------------------------------------------------------------------------------------------------------------------

def deviations(d, t):
    """Écart au laser de chaque passage : la direction de la machine moins la médiane des autres, à moins de 5 km et de 30 minutes ; puis une ligne par machine et par jour."""
    d = d.assign(when=pd.to_datetime(d.utc, format="ISO8601")).sort_values(["id", "when"]).reset_index(drop=True)
    again = (d.id == d.id.shift()) & ((d.when - d.when.shift()).dt.total_seconds() < 10)  # un même passage publié dans deux relevés
    d, rows = d[~again], []
    for _, g in d.groupby("projet"):
        i, s = g.id.to_numpy(), g.when.to_numpy().astype("datetime64[ms]").astype(float) / 6e4
        lon, lat, az = t.lon.loc[i].to_numpy(), t.lat.loc[i].to_numpy(), g.azimut.to_numpy()
        for k in range(len(g)):
            far = np.hypot((lon - lon[k]) * 111320 * np.cos(np.radians(lat[k])), (lat - lat[k]) * 110570)
            q = np.flatnonzero((far < AROUND) & (np.abs(s - s[k]) <= SOON) & (i != i[k]))
            q = q[np.argsort(np.abs(s[q] - s[k]), kind="stable")]
            q = q[np.unique(i[q], return_index=True)[1]]  # une seule mesure par voisine, la plus proche dans le temps
            if len(q) >= 4:
                farm = around(az[q])
                if (np.abs(diff(az[q], farm)) <= 20).mean() >= 0.6:
                    rows.append((i[k], g.projet.iloc[k], str(g.when.iloc[k])[:10], farm, float(diff(az[k], farm)), len(q)))
    r = pd.DataFrame(rows, columns=["id", "projet", "jour", "parc", "ecart", "voisines"])
    r = r[r.ecart.abs() <= 45]
    r = r.groupby(["id", "jour"]).agg(projet=("projet", "first"), parc=("parc", around), ecart=("ecart", "mean"), voisines=("voisines", "max"), passages=("ecart", "size")).reset_index()
    r["feuille"] = r.id.map(t.feuille)
    r["dispersion"] = r.groupby(["feuille", "jour"]).ecart.transform(lambda v: max(1.4826 * float(np.median(np.abs(v - np.median(v)))), 2.0) if len(v) >= LEAST else np.nan)
    return r.dropna(subset="dispersion")


def together(r):
    """Une ligne par machine : écart au laser sur tous ses jours, pesé par la dispersion de chacun."""
    w = r.dispersion ** -2
    g = r.assign(w=w, v=r.ecart * w).groupby("id")
    out = pd.DataFrame(dict(jours=g.size(), laser=g.v.sum() / g.w.sum(), flou=g.w.sum() ** -0.5))
    out["candidate"] = (out.laser.abs() >= FAR) & (out.laser.abs() >= 3 * out.flou)
    return out


def one_sided(n, z, side, luck):
    """Part des tirages, à nombre de dates égal, aussi nets de ce côté-là."""
    p = np.ones(len(z))
    for k in np.unique(ties(n)):
        if k >= LEAST:
            q = luck[ties(luck[:, 3]) == k, 5]
            q, i = np.sort(np.r_[q, -q]), ties(n) == k
            p[i] = (1 + len(q) - np.searchsorted(q, (side * z)[i] - 1e-12)) / (1 + len(q))
    return p


def settle(c, luck):
    """Les candidates du laser que les photos établissent. ``c`` : une ligne par candidate, avec ``laser``, ``dates``, ``ecart`` et ``z``."""
    side = np.sign(c.laser.to_numpy())
    c = c.assign(du_meme_cote=side * c.ecart, hasard_photos=one_sided(c.dates.to_numpy(), c.z.to_numpy(), side, luck)).sort_values("hasard_photos", kind="stable")
    good = np.flatnonzero(c.hasard_photos <= CLEAN * np.arange(1, len(c) + 1) / len(c))
    level = float(c.hasard_photos.iloc[good[-1]]) if len(good) else 0.0
    return c.assign(etablie=(c.hasard_photos <= level) & (c.du_meme_cote >= FAR)), level


def spread(v, sheet, draws=4000, seed=0):
    """Moyenne et intervalle à 95 %, feuilles tirées au sort."""
    v, rng = np.asarray(v, float), np.random.default_rng(seed)
    if not len(v):
        return None
    name, k = np.unique(sheet, return_inverse=True)
    total, count = np.bincount(k, v), np.bincount(k)
    i = rng.integers(len(name), size=(draws, len(name)))
    low, high = np.quantile(total[i].sum(1) / count[i].sum(1), (0.025, 0.975))
    return dict(machines=len(v), feuilles=len(name), moyenne=round(float(v.mean()), 1), intervalle_95=[round(float(low), 1), round(float(high), 1)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["laser"])
    ap.add_argument("--work", type=Path, default=Path("us"))
    ap.add_argument("--processus", type=int, default=8)
    ap.add_argument("--essai", action="store_true", help="seulement les feuilles de mise au point, écrites dans --work")
    A = ap.parse_args()
    dict(laser=laser)[A.etape](A)
