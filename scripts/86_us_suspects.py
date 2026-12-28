"""États-Unis, suite de 85_united_states.py : les machines suspectes d'après les photos, puis ce qu'en dit le laser (docs/protocole_solutions.md, essai 17).

    python scripts/86_us_suspects.py laser --work us         # relevés 3DEP de toutes les machines -> results/usa_laser.csv.gz
    python scripts/86_us_suspects.py bilan                   # sans image -> results/usa_suspectes.csv et usa_bilan.json
    python scripts/86_us_suspects.py relief                  # relief autour des machines retenues -> results/usa_relief.csv
    python scripts/86_us_suspects.py cibles --work us        # machines à regarder à l'œil -> us/cibles.csv, pour 80_blind_eye.py -> results/usa_oeil.csv et .json, puis « bilan » une seconde fois

  Laser : USGS 3D Elevation Program, domaine public, dépôt usgs-lidar-public d'Amazon.
  Relief : Copernicus DEM GLO-30, © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH 2014-2018, fourni par l'Union européenne et l'ESA.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import importlib.util
import io
import json
import multiprocessing
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
MACHINES, READINGS, SUSPECTS, LASER, RELIEF, EYE, REPORT = (ROOT / "results" / f for f in ("usa_machines.csv.gz", "usa_lectures.csv.gz", "usa_suspectes.csv", "usa_laser.csv.gz", "usa_relief.csv", "usa_oeil.csv", "usa_bilan.json"))
FLOOR, CAP, LEAST, SIZE, SHARE = 4.0, 2.5, 5, 10.0, 0.10  # dispersion du jour au moins (°) ; écart borné ; dates utiles ; écart durable (°) ; part du hasard dans la liste
DRAWS, AROUND, SOON, STABLE = 200, 5000.0, 30, 4.0  # tirages ; voisines pour le laser : à moins de tant de mètres et de minutes ; direction stable (°)
FAR, CLEAN = 8.0, 0.05  # candidate du laser, et machine établie : écart au moins (°) ; part du hasard parmi les machines établies
SURE, MANY, SAME = 12.0, 7, 0.85  # un exemple : écart durable (°) ; dates utiles ; part des dates du même côté
LEVEL = 5.0  # m : deux moyeux de même hauteur
APART, CLEAR, EACH, WAKE_DEG, HILL = 10.0, 3, 7.0, 20, 0.25  # de plus que les voisines (°) ; dates sans machine en amont ; écart par vent d'est, par vent d'ouest, à l'œil et au laser (°) ; en amont à tant de degrés près ; part du relief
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
        self.free = np.array([[not (np.abs(diff(w, v)) <= WAKE_DEG).any() for w in self.wind] for v in (np.array(str(q).split() if isinstance(q, str) else [], float) for q in self.at.voisines)])


def usable(d):
    """Lectures que ``eolien offsets`` garde."""
    from eolien.offsets import MAX_DEVIATION, MIN_SUPPORT
    return d[(d.statut == "ok") & d.ecart_outil.notna() & (d.accord >= MIN_SUPPORT) & (d.ecart_outil.abs() <= MAX_DEVIATION)]


def lasting(gaps, xy):
    """Écart durable de chaque machine (médiane de ses dates, virage du vent retiré), sa netteté (moyenne des écarts bornés, pesée par la dispersion du jour), ses dates utiles et le virage retiré."""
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
    mean = (np.where(ok, np.clip(np.nan_to_num(gaps) / s, -CAP, CAP) * s, 0.0) * w).sum(1) / total  # bornée : elle dit si l'écart est sûr, mais rapetisse les grands
    some, bend = np.flatnonzero(n >= MIN_DATES), np.zeros(len(n))
    if len(some):
        bend[some] = wind_turn(xy[some], mean[some])
    return own - bend, (mean - bend) * np.sqrt(total), n, bend


def shuffled(gaps, rng):
    """Les mêmes écarts, redistribués chaque jour entre les machines vues ce jour-là."""
    q = gaps.copy()
    for t in range(gaps.shape[1]):
        k = np.flatnonzero(np.isfinite(gaps[:, t]))
        q[k, t] = gaps[rng.permutation(k), t]
    return q


def sheets(d, t):
    return [Sheet(f, g, t) for f, g in usable(d).groupby("feuille") if g.id.nunique() >= LEAST]


def some_days(gap, days):
    """L'écart d'une machine sur quelques dates seulement : combien de dates, et leur médiane."""
    v = gap[days & np.isfinite(gap)]
    return len(v), float(np.median(v)) if len(v) else np.nan


def checks(sheet, gaps, got, i):
    """Les conditions du critère 30 que les photos seules peuvent remplir ou manquer."""
    size, _, n, bend = got
    side = np.sign(size[i])
    gap = side * (gaps[i] - bend[i])
    read = np.flatnonzero((n >= LEAST) & (np.arange(len(n)) != i))
    near = read[np.argsort(np.hypot(*(sheet.xy[read] - sheet.xy[i]).T), kind="stable")][:2]
    east = sheet.wind < 180
    clear, by_east, by_west = (some_days(gap, q) for q in (sheet.free[i], east, ~east))
    out = dict(meme_cote=float((gap[np.isfinite(gap)] > 0).mean()) if n[i] else 0.0, de_plus_que_les_voisines=[float(side * (size[i] - size[j])) for j in near],
               sans_amont=clear, par_vent_d_est=by_east, par_vent_d_ouest=by_west)
    out["tenue"] = bool(abs(size[i]) >= SURE and n[i] >= MANY and out["meme_cote"] >= SAME and len(near) == 2 and min(out["de_plus_que_les_voisines"]) >= APART
                        and clear[0] >= CLEAR and clear[1] >= APART and all(k >= 2 and v >= EACH for k, v in (by_east, by_west)))
    return out


def ties(n):
    """Machines comparées entre elles : même nombre de dates utiles, 11 et plus réunies."""
    return np.minimum(n, 11)


def draw(job):
    """Les tirages d'une feuille : dates utiles, écart durable, netteté de chaque machine, et si elle remplit par hasard les conditions du critère 30."""
    s, draws = job
    rng, out = np.random.default_rng(zlib.crc32(s.name.encode())), []
    for _ in range(draws):
        gaps = shuffled(s.gaps, rng)
        got = lasting(gaps, s.xy)
        size, z, n = got[:3]
        i = np.flatnonzero(n >= LEAST)
        good = [bool(abs(size[k]) >= SURE and n[k] >= MANY and checks(s, gaps, got, k)["tenue"]) for k in i]
        out.append(np.c_[n[i], size[i], z[i], good])
    return np.concatenate(out)


def by_luck(farms, workers=1, draws=DRAWS):
    """Tous les tirages au sort d'un lot."""
    jobs = [(s, draws) for s in farms]
    if workers == 1:
        return np.concatenate([draw(j) for j in jobs])
    with cf.ProcessPoolExecutor(workers, multiprocessing.get_context("spawn")) as ex:
        return np.concatenate(list(ex.map(draw, jobs, chunksize=8)))


def chance(n, z, luck):
    """Part des tirages, à nombre de dates égal, dont la netteté est au moins celle-là."""
    p = np.ones(len(z))
    for k in np.unique(ties(n)):
        if k >= LEAST:
            q, i = np.sort(np.abs(luck[ties(luck[:, 0]) == k, 2])), ties(n) == k
            p[i] = (1 + len(q) - np.searchsorted(q, np.abs(z[i]) - 1e-12)) / (1 + len(q))
    return p


def suspects(farms, luck, draws=DRAWS):
    """Les machines suspectes d'un lot, et ce que le hasard y mettrait."""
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
    p = chance(luck[:, 0], luck[:, 2], luck)
    return r, dict(machines=len(r), seuil=level, suspectes=int(r.suspecte.sum()), par_hasard=round(float(((p <= level) & (np.abs(luck[:, 1]) >= SIZE)).sum() / draws), 1), tenues_par_hasard=float(luck[p <= level, 3].sum() / draws))


def found(farms, luck, level, each=5):
    """Part des défauts ajoutés à une machine qui la rendraient suspecte."""
    rng, hits = np.random.default_rng(0), {size: [] for size in (10, 15, 20)}
    for s in farms:
        n = np.isfinite(s.gaps).sum(1)
        for i in rng.permutation(np.flatnonzero(n >= LEAST))[:each]:
            for size in hits:
                gaps = s.gaps.copy()
                gaps[i] += size * rng.choice([-1, 1])
                gaps[i, np.abs(gaps[i]) > 45] = np.nan
                got = lasting(gaps, s.xy)
                hits[size].append((got[2][i], got[1][i], got[0][i]))
    out = {}
    for size, v in hits.items():
        n, z, e = np.array(v).T
        out[str(size)] = round(float(((chance(n.astype(int), z, luck) <= level) & (np.abs(e) >= SIZE)).mean()), 2)
    return out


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


def facing(X):
    """Direction du rotor d'après les points d'un passage (est, nord, hauteur au moyeu) : le calcul de ``fit`` dans 49_laser_us_exam.py, trois fois plus vite, à 0,05° près."""
    from scipy.optimize import minimize
    X = X if len(X) <= 1500 else X[np.random.default_rng(0).choice(len(X), 1500, replace=False)]
    dz = X[:, 2]
    d = X[:, :2] - np.median(X[np.abs(dz) < 4][:, :2], 0)
    r = np.hypot(np.hypot(*d.T), dz)
    size = np.percentile(r, 98)
    e = max(0.35, 0.03 * size)
    w = np.clip(r / size - 0.12, 0, 1) * ~((np.hypot(*d.T) < 0.12 * size) & (dz < -0.08 * size))  # sans le mât ; les bouts de pale pèsent le plus
    k = w > 0
    if k.sum() < 12:
        return None
    dk, zk, w = d[k], dz[k], w[k] / w.sum()

    def loss(p):
        return 20 * max(0, abs(p[2]) - 0.16) - (w * np.exp(-((dk @ np.array([np.sin(p[0]), np.cos(p[0])]) - p[1] + np.tan(p[2]) * zk) / e) ** 2)).sum()
    offs, best = np.arange(-0.3 * size, 0.31 * size, e), []
    for a in np.radians(np.arange(0, 180, 4)):
        u = dk @ np.array([np.sin(a), np.cos(a)])
        for t in (-0.09, 0, 0.09):
            v = -(np.exp(-((((u + np.tan(t) * zk)[None] - offs[:, None]) / e) ** 2)) @ w)
            best += [(v[j], a, offs[j], t) for j in np.argsort(v)[:4]]
    step = np.array([[0, 0, 0], [0.05, 0, 0], [0, e, 0], [0, 0, 0.05]])
    a, o, _ = min((minimize(loss, q[1:], method="Nelder-Mead", options=dict(initial_simplex=np.array(q[1:]) + step, xatol=1e-4, fatol=1e-5, maxiter=250)) for q in sorted(best)[:4]), key=lambda z: z.fun).x
    u, y = d @ np.array([np.sin(a), np.cos(a)]) - o, d @ np.array([np.cos(a), -np.sin(a)])
    flat = np.abs(dz) < 0.08 * size
    j = flat & (np.abs(u) > 0.05 * size) & (np.abs(y) < 0.4 * size)
    axis = np.median(y[j if j.sum() >= 5 else flat]) if flat.any() else 0
    n = u[(np.abs(y - axis) < 0.09 * size) & (dz > -0.06 * size) & (dz < 0.1 * size)]
    return float(np.degrees(a + np.pi * (np.percentile(n, 96) > -np.percentile(n, 4))) % 360) if len(n) >= 8 else None


def steady(kept):
    """Le contrôle de stabilité du cinquième essai laser : de combien la direction bouge (écart quadratique) quand elle est refaite huit fois sur des points retirés au sort."""
    out = kept.with_suffix(".jeu")
    if not out.exists():
        rows, points, play = json.loads(kept.read_text(encoding="utf-8")), np.load(kept.with_suffix(".npz")), []
        for r in rows:
            q, rng = points[f"{r['id']}_{r['passage']}"].astype(float), np.random.default_rng(0)
            again = [facing(q[rng.integers(0, len(q), len(q))]) for _ in range(8)]
            play.append(round(float(np.sqrt(np.mean([180**2 if v is None else diff(v, r["azimut"]) ** 2 for v in again]))), 2))
        out.with_suffix(".tmp2").write_text(json.dumps(play), encoding="utf-8")
        out.with_suffix(".tmp2").replace(out)
    return json.loads(out.read_text(encoding="utf-8"))


def laser(a):
    """Toutes les machines des feuilles, relevé par relevé."""
    p, t = sibling("85_united_states"), pd.read_csv(MACHINES).set_index("id")
    want = surveys(a.work, t)
    want = want[want.feuille.isin(set(p.TRIAL) if a.essai else {f for k in (a.lot or (1, 2)) for f in p.lot(t, k)})]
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
        done = [k for k, j in jobs.items() if Path(j[0]).exists()]
        play = {(*k, r["id"], r["passage"]): v for k, q in zip(done, ex.map(steady, [Path(jobs[k][0]) for k in done], chunksize=2), strict=True) for r, v in zip(json.loads(Path(jobs[k][0]).read_text(encoding="utf-8")), q, strict=True)}
    d = pd.DataFrame(rows).sort_values(["feuille", "projet", "utc", "id"])
    d["jeu"] = [play[k] for k in zip(d.projet, d.feuille, d.id, d.passage, strict=True)]
    d.drop(columns="passage").to_csv(LASER if not a.essai else a.work / "essai.csv", index=False)
    d.to_csv(a.work / "passages.csv", index=False)
    print(len(d), "passages mesurés,", d.id.nunique(), "machines ;", round(time.time() - start), "s", flush=True)


# --- le laser, machine par machine ------------------------------------------------------------------------------------------------------------------------------------

def deviations(d, t, level=False):
    """Écart au laser de chaque passage : la direction de la machine moins la médiane des autres, à moins de 5 km et de 30 minutes ; puis une ligne par machine et par jour.

    ``level`` : face aux seules machines de même hauteur, car le vent tourne avec l'altitude."""
    d = d[d.jeu <= STABLE]
    d = d.assign(when=pd.to_datetime(d.utc, format="ISO8601")).sort_values(["id", "when"]).reset_index(drop=True)
    again = (d.id == d.id.shift()) & ((d.when - d.when.shift()).dt.total_seconds() < 10)  # un même passage publié dans deux relevés
    d, rows = d[~again], []
    for _, g in d.groupby("projet"):
        i, s = g.id.to_numpy(), g.when.to_numpy().astype("datetime64[ms]").astype(float) / 6e4
        lon, lat, az, hub = t.lon.loc[i].to_numpy(), t.lat.loc[i].to_numpy(), g.azimut.to_numpy(), t.moyeu.loc[i].to_numpy()
        for k in range(len(g)):
            far = np.hypot((lon - lon[k]) * 111320 * np.cos(np.radians(lat[k])), (lat - lat[k]) * 110570)
            q = np.flatnonzero((far < AROUND) & (np.abs(s - s[k]) <= SOON) & (i != i[k]) & ((not level) | (np.abs(hub - hub[k]) <= LEVEL)))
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
    return r if level else r.dropna(subset="dispersion")


def same_height(m, d, flat, t):
    """Écarts de la machine face aux seules machines de même hauteur, à moins de 5 km : dates, médiane et part du même côté sur les photos, puis moyenne au laser."""
    me = t.loc[m.id]
    far = np.hypot((t.lon - me.lon) * 111320 * np.cos(np.radians(me.lat)), (t.lat - me.lat) * 110570)
    d, v = d[d.id.isin(t.index[(far < AROUND) & ((t.moyeu - me.moyeu).abs() <= LEVEL)])], []
    for _, g in d.groupby("jour"):
        mine, rest = g.lu[g.id == m.id].to_numpy(), g.lu[g.id != m.id].to_numpy()
        if len(mine) and len(rest) >= 4:
            v.append(float(diff(mine[0], around(rest))))
    v = np.array([x for x in v if abs(x) <= 45])
    size, seen, side = float(np.median(v)) if len(v) else np.nan, flat.ecart[flat.id == m.id].mean(), np.sign(m.ecart)
    same = float((np.sign(v) == side).mean()) if len(v) else np.nan
    return dict(dates_meme_hauteur=len(v), ecart_meme_hauteur=size, meme_cote_meme_hauteur=round(same, 2), laser_meme_hauteur=seen,
                hauteur_tenue=bool(len(v) >= LEAST and side * size >= SIZE and same >= SAME and side * seen >= EACH))



def closest(who, d, t, l, most=6, reach=2500.0):
    """Après coup : la machine face à ses ``most`` plus proches voisines de même hauteur, sur chaque photo et à chaque passage du laser (trois voisines lues au moins)."""
    me = t.loc[who]
    far = np.hypot((t.lon - me.lon) * 111320 * np.cos(np.radians(me.lat)), (t.lat - me.lat) * 110570)
    ids = far[(far > 0) & (far < reach) & ((t.moyeu - me.moyeu).abs() <= LEVEL)].sort_values().index[:most]
    photos, flights, l = {}, {}, l[l.jeu <= STABLE].assign(when=lambda q: pd.to_datetime(q.utc, format="ISO8601"))
    for day, g in d[(d.statut == "ok") & (d.accord >= 0.8) & d.id.isin([who, *ids])].groupby("jour"):
        v = g.set_index("id").lu
        if who in v and len(v) >= 4:
            photos[day] = round(float(diff(v[who], around(v.drop(who).to_numpy()))), 1)
    for r in l[l.id == who].itertuples():
        near = l[l.id.isin(ids) & ((l.when - r.when).abs() <= pd.Timedelta(minutes=SOON))].drop_duplicates("id")
        if len(near) >= 3:
            flights[r.utc] = round(float(diff(r.azimut, around(near.azimut.to_numpy()))), 1)
    return photos, flights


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
            q = luck[ties(luck[:, 0]) == k, 2]
            q, i = np.sort(np.r_[q, -q]), ties(n) == k
            p[i] = (1 + len(q) - np.searchsorted(q, (side * z)[i] - 1e-12)) / (1 + len(q))
    return p


def settle(c):
    """Les candidates du laser que les photos établissent : écart du même côté, et pas plus de ``CLEAN`` de hasard dans la liste entière."""
    c = c.assign(du_meme_cote=np.sign(c.laser) * c.ecart).sort_values("hasard_photos", kind="stable")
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


# --- le relief et le verdict -------------------------------------------------------------------------------------------------------------------------------------------

def relief(a):
    """Écoulement du vent sur le relief, par 65_without_operator.py, pour toutes les machines des feuilles où une machine est retenue."""
    w, t, q = sibling("65_without_operator"), pd.read_csv(MACHINES), pd.read_csv(SUSPECTS)
    want = sorted(q[q.suspecte | q.etablie].feuille.unique())

    def one(f):
        g = t[t.feuille == f]
        lon, lat = g.lon.mean(), g.lat.mean()
        h = w.ground(lon, lat)
        fields = h, np.hypot(*np.gradient(h, w.STEP)), *w.flow(h)
        i, j = (np.round(v / w.STEP + w.SIDE / 2).astype(int) for v in ((g.lon - lon) * 111320 * np.cos(np.radians(lat)), (g.lat - lat) * 110570))
        return g[["feuille", "id"]].assign(**{n: v[j, i].round(4) for n, v in zip(("altitude", "pente", "a", "b", "acceleration"), fields, strict=True)})
    with cf.ThreadPoolExecutor(4) as ex:
        pd.concat(ex.map(one, want)).round(dict(altitude=0, pente=3)).to_csv(RELIEF, index=False)
    print(len(want), "feuilles", flush=True)


def hill(sheet, r):
    """L'écart durable que le relief seul donnerait à chaque machine, aux mêmes dates, par le même calcul."""
    w = sibling("65_without_operator")
    model = np.stack([w.bend(r.loc[sheet.ids], np.full(len(sheet.ids), v)) for v in sheet.wind], 1)
    model = np.where(np.isfinite(sheet.gaps), model, np.nan)
    empty = ~np.isfinite(model).any(0)
    return lasting(model - np.nanmedian(np.where(empty, 0.0, model), 0), sheet.xy)[0]


def cibles(a, beside=3):
    """À regarder à l'œil : chaque machine qui remplit déjà toutes les autres conditions, et ses plus proches voisines lues le même jour."""
    q, t, d, url = pd.read_csv(SUSPECTS), pd.read_csv(MACHINES).set_index("id"), usable(pd.read_csv(READINGS)), pd.read_csv(a.work / "prises.csv").set_index(["feuille", "jour"]).url
    rows = []
    for m in q[q.retenue & q.photos_tenues & q.laser_tenu & q.relief_tenu].itertuples():
        for day, g in d[d.feuille == m.feuille].groupby("jour"):
            g = g.set_index("id")
            if m.id in g.index:
                far = np.hypot((t.lon[g.index] - t.lon[m.id]) * np.cos(np.radians(t.lat[m.id])), t.lat[g.index] - t.lat[m.id]).sort_values(kind="stable")
                rows += [dict(source="naip", parc=m.feuille, machine=i, role="suspecte" if i == m.id else "voisine", groupe=m.id, photo=url[m.feuille, day], jour=day, lon=t.lon[i], lat=t.lat[i], lu=g.lu[i]) for i in [m.id, *far.index.drop(m.id)[:beside]]]
    pd.DataFrame(rows).to_csv(a.work / "cibles.csv", index=False)
    print(len(rows), "vignettes,", len({r["groupe"] for r in rows}), "machines")


def bilan(a):
    t, d, e = pd.read_csv(MACHINES).set_index("id"), pd.read_csv(READINGS), deviations(pd.read_csv(LASER), pd.read_csv(MACHINES).set_index("id"))
    seen, lots, every, lucky, sheet = together(e), {}, [], [], {}
    for k, part in d.groupby("lot"):
        farms = sheets(part, t)
        luck = by_luck(farms, a.processus)
        r, facts = suspects(farms, luck)
        r = r.join(seen, on="id")
        r["candidate"] = r.candidate.eq(True)
        c = r.candidate.to_numpy()
        r.loc[c, "hasard_photos"] = one_sided(r.dates[c].to_numpy(), r.z[c].to_numpy(), np.sign(r.laser[c].to_numpy()), luck)
        lots[str(k)] = dict(lectures=len(part), acceptees=round(float((part.statut == "ok").mean()), 3), utiles=round(len(usable(part)) / len(part), 3), feuilles=len(farms), dates_utiles=round(float(r.dates.mean()), 1), **facts, defauts_ajoutes_vus=found(farms, luck, facts["seuil"]))
        good = luck[luck[:, 3] > 0]
        lucky.append(pd.DataFrame(dict(photos=chance(good[:, 0], good[:, 2], luck) <= facts["seuil"], d_un_cote=one_sided(good[:, 0], good[:, 2], np.sign(good[:, 2]), luck))))
        every.append(r.assign(lot=k))
        sheet |= {s.name: s for s in farms}
        print("lot", k, json.dumps(lots[str(k)], ensure_ascii=False), flush=True)
    r, lucky = pd.concat(every, ignore_index=True), pd.concat(lucky)
    c, level = settle(r[r.candidate])
    r = r.join(c[["du_meme_cote", "etablie"]])
    r["etablie"] = r.etablie.eq(True)
    q = r[r.suspecte | r.candidate].sort_values(["etablie", "suspecte", "hasard"], ascending=[False, False, True]).reset_index(drop=True)
    hills = pd.read_csv(RELIEF).set_index("id") if RELIEF.exists() else None
    eyes = {m["machine"]: m["ecart_median"] for m in json.loads(EYE.with_suffix(".json").read_text(encoding="utf-8"))["machines"] if m["role"] == "suspecte"} if EYE.with_suffix(".json").exists() else {}
    flights, more, flat, good = e.groupby("id").jour.agg(set), [], deviations(pd.read_csv(LASER), t, level=True), usable(d)
    for m in q.itertuples():
        s = sheet[m.feuille]
        i, got, side = int(np.searchsorted(s.ids, m.id)), lasting(s.gaps, s.xy), np.sign(m.ecart)
        v = checks(s, s.gaps, got, i)
        own = float(hill(s, hills)[i]) if (m.suspecte or m.etablie) and hills is not None and m.id in hills.index else np.nan
        apart = side * m.laser if np.isfinite(m.laser) else np.nan
        near = [round(x, 1) for x in v["de_plus_que_les_voisines"]] + [None, None]
        more.append(dict(meme_cote=round(v["meme_cote"], 2), de_plus_que_la_1re_voisine=near[0], de_plus_que_la_2e_voisine=near[1], dates_sans_amont=v["sans_amont"][0], ecart_sans_amont=v["sans_amont"][1], dates_vent_d_est=v["par_vent_d_est"][0], ecart_vent_d_est=v["par_vent_d_est"][1],
                         dates_vent_d_ouest=v["par_vent_d_ouest"][0], ecart_vent_d_ouest=v["par_vent_d_ouest"][1], photos_tenues=v["tenue"], laser_tenu=bool(apart >= EACH), relief=own, relief_tenu=bool(abs(own) < HILL * abs(m.ecart)), oeil=eyes.get(m.id, np.nan),
                         oeil_tenu=bool(side * eyes.get(m.id, 0.0) >= EACH), photo_le_jour_du_laser=len(flights.get(m.id, set()) & set(s.days[np.isfinite(s.gaps[i])])), **same_height(m, good, flat, t)))
    q = pd.concat([q, pd.DataFrame(more)], axis=1)
    q["retenue"] = q.suspecte | q.etablie
    q["exemple"] = q.retenue & q.photos_tenues & q.laser_tenu & q.relief_tenu & q.oeil_tenu
    q["meme_a_hauteur_egale"] = q.exemple & q.hauteur_tenue
    q = q.join(t[["lon", "lat", "etat", "parc_nom", "annee", "rotor", "moyeu"]], on="id")
    q["jours"] = q.jours.astype("Int64")
    q.drop(columns=["z", "virage"]).round(dict(hasard=6, hasard_photos=6) | dict.fromkeys(["ecart", "laser", "flou", "du_meme_cote", "relief", "oeil", *(n for n in q if n.startswith(("ecart_", "laser_meme")))], 1)).to_csv(SUSPECTS, index=False)

    share = [float((v & r.laser.notna()).sum() / len(r) / 2) for v in (r.laser.abs() >= EACH, r.candidate)]  # une machine au hasard a un écart au laser de ce côté-là
    luck_of_it = float((lucky.photos.sum() * share[0] + (~lucky.photos & (lucky.d_un_cote <= level)).sum() * share[1]) / DRAWS)
    sure, both = q[q.suspecte & q.laser.notna()], q[q.candidate]
    a29, a31 = spread(np.sign(sure.ecart) * sure.laser, sure.feuille), spread(both.du_meme_cote, both.feuille)
    out = dict(lots=lots, laser=dict(machines_avec_un_ecart=int(r.laser.notna().sum()), jours_par_machine=round(float(r.jours.mean()), 2), candidates=int(r.candidate.sum()), seuil=round(level, 5), au_moins_7_degres=round(2 * share[0], 3)),
               critere_29=dict(suspectes=int(q.suspecte.sum()), mesurees_au_laser=len(sure), ecart_des_photos=round(float(sure.ecart.abs().mean()), 1) if len(sure) else None, laser_du_meme_cote=a29,
                               tenu=bool(a29 and a29["moyenne"] >= sure.ecart.abs().mean() / 2 and a29["intervalle_95"][0] > 0)),
               critere_31=dict(candidates=len(both), photos_du_meme_cote=a31, etablies=int(q.etablie.sum()), tenu=bool(a31 and a31["intervalle_95"][0] > 0 and q.etablie.sum() >= 5)),
               critere_30=dict(retenues=int(q.retenue.sum()), et_photos=int((q.retenue & q.photos_tenues).sum()), et_laser=int((q.retenue & q.photos_tenues & q.laser_tenu).sum()), et_relief=int((q.retenue & q.photos_tenues & q.laser_tenu & q.relief_tenu).sum()),
                               et_oeil=int(q.exemple.sum()), machines=q[q.exemple].id.tolist(), a_hauteur_egale=q[q.meme_a_hauteur_egale].id.tolist(), par_hasard=round(luck_of_it, 4), tenu=bool(q.exemple.any() and luck_of_it < 0.1)))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "lots"}, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["laser", "bilan", "relief", "cibles"])
    ap.add_argument("--work", type=Path, default=Path("us"))
    ap.add_argument("--processus", type=int, default=8)
    ap.add_argument("--lot", type=int, nargs="*", choices=[1, 2], help="laser : un seul lot")
    ap.add_argument("--essai", action="store_true", help="seulement les feuilles de mise au point, écrites dans --work")
    A = ap.parse_args()
    dict(laser=laser, bilan=bilan, relief=relief, cibles=cibles)[A.etape](A)
