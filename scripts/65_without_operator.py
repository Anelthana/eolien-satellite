"""Séparer un défaut d'alignement de ce qui lui ressemble, sans l'aide d'un exploitant (docs/protocole_solutions.md, essais 6 et 7).

Trois causes possibles d'un écart persistant se contrôlent avec des données gratuites : le relief, le sillage d'une voisine, et le réglage de la machine, seul à pouvoir changer d'un coup.
Une quatrième s'est montrée au Pérou : le vent tourne d'un bout à l'autre du parc. Deux garde-fous sont donc essayés sur la commande « eolien offsets ».

    python scripts/65_without_operator.py relief --turbines turbines.parquet   # relief et voisines de chaque machine lue -> results/cbers_relief.csv et cbers_voisines.csv
    python scripts/65_without_operator.py bilan                                # sans image -> results/sans_exploitant_bilan.json

  Relief : Copernicus DEM GLO-30, © DLR e.V. 2010-2014 et © Airbus Defence and Space GmbH 2014-2018, fourni par l'Union européenne et l'ESA. https://registry.opendata.aws/copernicus-dem/
  Lectures : scripts/63_cbers.py. turbines.parquet : étape « machines » de 53_open_satellite.py.
"""
import argparse
import collections
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
RELIEF, NEAR, REPORT = (ROOT / "results" / f for f in ("cbers_relief.csv", "cbers_voisines.csv", "sans_exploitant_bilan.json"))
DEM = "https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/{0}/{0}.tif"
HUB, STEP, SIDE = 90.0, 50.0, 640  # hauteur de moyeu, maille et côté de la carte du relief (32 km)
WAKE_M, WAKE_DEG = 1500, 20
SHUFFLES, FEWER = 400000, 40000  # mélanges au plus : pour juger une machine, pour les sauts ajoutés
SAME_FARM_KM, GAIN = 2.0, 0.2  # deux machines plus proches : même parc ; baisse d'erreur exigée pour retirer le virage du vent


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# --- le relief ----------------------------------------------------------------------------------------------------------------------------------------------------

def ground(lon, lat):
    """Altitude sur une grille carrée de ``STEP`` mètres centrée sur le parc, lignes du sud au nord."""
    import cv2
    import rasterio
    from rasterio.merge import merge
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="3")
    at = (np.arange(SIDE) - SIDE / 2) * STEP
    x, y = lon + at / (111320 * np.cos(np.radians(lat))), lat + at / 110570
    tiles = []
    for j in range(int(np.floor(y[0])), int(np.floor(y[-1])) + 1):
        for i in range(int(np.floor(x[0])), int(np.floor(x[-1])) + 1):
            name = f"Copernicus_DSM_COG_10_{'N' if j >= 0 else 'S'}{abs(j):02d}_00_{'E' if i >= 0 else 'W'}{abs(i):03d}_00_DEM"
            try:
                tiles.append(rasterio.open("/vsicurl/" + DEM.format(name)))
            except rasterio.errors.RasterioIOError:  # pas de tuile : la mer
                continue
    a, t = merge(tiles, bounds=(x[0] - 0.01, y[0] - 0.01, x[-1] + 0.01, y[-1] + 0.01), nodata=0)
    c, r = (x - t.c) / t.a - 0.5, (y - t.f) / t.e - 0.5
    return cv2.remap(a[0].astype(np.float32), *(q.astype(np.float32) for q in np.meshgrid(c, r)), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def flow(h, height=HUB):
    """Écoulement potentiel sur un relief doux, à hauteur de moyeu : (a, b) tels que la déviation du vent soit ``a sin 2θ + b cos 2θ`` radians, et l'accélération moyenne."""
    n = len(h)
    y, x = np.mgrid[:n, :n] / n - 0.5
    plane = np.stack([np.ones(n * n), x.ravel(), y.ravel()], 1)
    h = h - (plane @ np.linalg.lstsq(plane, h.ravel(), rcond=None)[0]).reshape(n, n)
    edge = np.clip((0.5 - np.abs(np.arange(n) / n - 0.5)) / 0.15, 0, 1)
    edge = 0.5 - 0.5 * np.cos(np.pi * edge)
    H = np.fft.fft2(h * np.outer(edge, edge))
    k = 2 * np.pi * np.fft.fftfreq(n, STEP)
    ky, kx = np.meshgrid(k, k, indexing="ij")
    size = np.hypot(kx, ky)
    size[0, 0] = 1
    H = H * np.exp(-size * height) / size
    xx, yy, xy = (np.fft.ifft2(H * q).real for q in (kx * kx, ky * ky, kx * ky))
    return (xx - yy) / 2, xy, (xx + yy) / 2


def relief(a):
    c = sibling("63_cbers")
    t = pd.read_parquet(a.turbines)
    d = pd.concat([pd.read_csv(f) for f in (c.READINGS, c.OTHERS) if f.exists()]).drop_duplicates(["parc", "m"]).sort_values(["parc", "m"])
    rows, near = [], []
    for name, g in d.groupby("parc"):
        lon, lat = g.lon.mean(), g.lat.mean()
        h = ground(lon, lat)
        fields = (h, np.hypot(*np.gradient(h, STEP)), *flow(h))
        kx, ky = 111320 * np.cos(np.radians(lat)), 110570
        x, y = (t.lon.to_numpy() - lon) * kx, (t.lat.to_numpy() - lat) * ky
        for r in g.itertuples():
            px, py = (r.lon - lon) * kx, (r.lat - lat) * ky
            j, i = round(py / STEP + SIDE / 2), round(px / STEP + SIDE / 2)
            v = [float(f[j, i]) for f in fields]
            rows.append(dict(parc=name, m=r.m, altitude=round(v[0]), pente=round(v[1], 3), a=round(v[2], 4), b=round(v[3], 4), acceleration=round(v[4], 3)))
            q = np.hypot(x - px, y - py)
            for k in np.flatnonzero((q > 60) & (q < WAKE_M)):
                near.append(dict(parc=name, m=r.m, distance=round(q[k]), vers=round(float(np.degrees(np.arctan2(x[k] - px, y[k] - py)) % 360))))
        print(name, len(g), "machines, altitude", round(h[SIDE // 2, SIDE // 2]), "m, déviation la plus forte", round(max(np.degrees(np.hypot(r["a"], r["b"])) for r in rows if r["parc"] == name), 1), "°", flush=True)
    pd.DataFrame(rows).to_csv(RELIEF, index=False)
    pd.DataFrame(near).to_csv(NEAR, index=False)


def bend(r, wind):
    """Déviation (degrés) d'un vent venant de ``wind``, d'après le relief."""
    s, c = np.sin(2 * np.radians(wind)), np.cos(2 * np.radians(wind))
    return np.degrees(np.arctan2(r.a * s + r.b * c, 1 + r.acceleration - r.a * c + r.b * s))


def together(farms, rng):
    """Écart lu et écart calculé d'après le relief, machines à 10 dates : corrélation, et part des tirages (mélange dans chaque parc) qui font aussi bien."""
    pairs = [(q.lu - q.lu.mean(), q.relief - q.relief.mean()) for q in farms if len(q) >= 4]
    x, y = (np.concatenate([p[k] for p in pairs]) for k in (0, 1))
    r = float(np.corrcoef(x, y)[0, 1])
    luck = [np.corrcoef(x, np.concatenate([rng.permutation(p[1]) for p in pairs]))[0, 1] for _ in range(20000)]
    return dict(parcs=len(pairs), machines=len(x), correlation=round(r, 2), hasard=round((1 + float(np.sum(np.array(luck) >= r))) / 20001, 4), pente=round(float((x * y).sum() / (y * y).sum()), 2),
                ecart_type_lu=round(float(x.std()), 1), ecart_type_relief=round(float(y.std()), 1), ecart_type_reste=round(float((x - y).std()), 1))


# --- le changement ------------------------------------------------------------------------------------------------------------------------------------------------

def best_split(ranks):
    """Pour chaque ligne (rangs des écarts d'une machine, dans l'ordre des dates) : netteté du meilleur partage en un avant et un après, et sa place. Test de Pettitt, ramené à l'écart-type de chaque partage."""
    n = ranks.shape[1]
    k = np.arange(4, n - 3)
    z = np.abs(2 * np.cumsum(ranks, 1)[:, k - 1] - k * (n + 1)) / np.sqrt(k * (n - k) * (n + 1) / 3)
    return z.max(1), k[z.argmax(1)]


def exact(ranks, score):
    """Part exacte des ordres possibles dont un partage est aussi net : on compte les suites par ensemble de premières dates, jusqu'à 20 dates."""
    n = len(ranks)
    size, total = np.zeros(1, int), np.zeros(1)
    for r in ranks:  # tous les ensembles de dates, un bit par date
        size, total = np.append(size, size + 1), np.append(total, total + r)
    middle = (size >= 4) & (size <= n - 4)
    z = np.zeros(len(size))
    z[middle] = np.abs(2 * total[middle] - size[middle] * (n + 1)) / np.sqrt(size[middle] * (n - size[middle]) * (n + 1) / 3)
    fair = np.zeros(len(size))  # probabilité d'arriver à cet ensemble sans partage aussi net
    fair[0] = 1
    for k in range(1, n + 1):
        sets = np.flatnonzero(size == k)
        for i in range(n):
            has = sets[sets >> i & 1 == 1]
            fair[has] += fair[has ^ (1 << i)] / k
        fair[sets[z[sets] >= score - 1e-9]] = 0
    return float(1 - fair[-1])


def change(g, spread, rng, most):
    """(place du saut, saut en degrés, probabilité d'un partage aussi net quand les dates sont mélangées) : exacte jusqu'à 20 dates, ou sur ``most`` mélanges au plus.

    Chaque écart est divisé par la dispersion du parc ce jour-là : un jour sans vent, où chacun regarde ailleurs, compte moins. Réglé sur l'essai 6, avant de lire l'essai 7."""
    ranks = pd.Series((g - np.median(g)) / spread).rank().to_numpy()
    score, at = best_split(ranks[None])
    jump = float(np.median(g[at[0]:]) - np.median(g[:at[0]]))
    if len(g) <= 20 and most == SHUFFLES:
        return int(at[0]), jump, exact(ranks, score[0])
    beat = done = 0
    while done < most and beat < 200:  # assez pour savoir que ce n'est pas rare
        beat, done = beat + int((best_split(ranks[rng.random((4000, len(g))).argsort(1)])[0] >= score[0] - 1e-9).sum()), done + 4000
    return int(at[0]), jump, (1 + beat) / (1 + done)


def step(gap, t, day):
    """Écart médian à partir de ``day`` moins écart médian avant, ou None s'il y a moins de 3 dates d'un côté."""
    a, b = gap[(t < day).to_numpy()], gap[(t >= day).to_numpy()]
    return float(np.nanmedian(b) - np.nanmedian(a)) if min(a.notna().sum(), b.notna().sum()) >= 3 else None


def changes(farms, rng, added=True):
    """Machines dont l'écart change d'un coup. Seuil : 5 % de fausses découvertes sur toutes les machines testées. Puis (``added``) les sauts ajoutés que la méthode aurait vus."""
    tests = []
    for name, (d, farm, gap, spread) in farms.items():
        at = d.drop_duplicates("m").set_index("m")[["lon", "lat"]]
        x, y = at.lon * np.cos(np.radians(at.lat.mean())), at.lat
        order = d.sort_values("t").index
        for m, i in d.loc[order].groupby("m").groups.items():
            if len(i) >= 10:
                tests.append(dict(parc=name, m=int(m), i=i, near=np.hypot(x - x[m], y - y[m]).drop(m).sort_values().index, g=gap[i].to_numpy(), spread=spread[i].to_numpy()))
    for q in tests:
        q["at"], q["jump"], q["p"] = change(q["g"], q["spread"], rng, SHUFFLES)
    p = np.sort([q["p"] for q in tests])
    good = np.flatnonzero(p <= 0.05 * np.arange(1, len(p) + 1) / len(p))
    limit, found = p[good[-1]] if len(good) else 0, []
    for rank, q in enumerate(sorted(tests, key=lambda q: q["p"])):
        if rank and (q["p"] > limit or abs(q["jump"]) < 10):  # la plus nette est toujours décrite, même sous le seuil
            continue
        d, farm, gap, _ = farms[q["parc"]]
        day, side = d.t[q["i"][q["at"]]], np.sign(q["jump"])
        mine = d.loc[q["i"]]
        seen = {name: step(pd.Series(diff(mine[name], mine.t.map(farm)), mine.index), mine.t, day) for name in ("rotor", "ombre")}
        beside = [v for v in (step(gap[d.m == k], d.t[d.m == k], day) for k in q["near"]) if v is not None][:2]
        found.append(dict(parc=q["parc"], machine=q["m"], dates=len(q["i"]), a_partir_de=day[:10], saut=round(q["jump"], 1), hasard=round(q["p"], 5), hasard_parmi_toutes=round(min(1.0, float(q["p"] * len(p) / np.searchsorted(p, q["p"], "right"))), 3), **{k: None if v is None else round(v, 1) for k, v in seen.items()},
                          voisines=[round(v, 1) for v in beside], retenu=bool(q["p"] <= limit and abs(q["jump"]) >= 10 and all(v is not None and side * v >= 7 for v in seen.values()) and len(beside) == 2 and max(map(abs, beside)) < 7)))
    power = {}
    for least, most in ((10, 19), (20, 999)) if added else ():
        some = [q for q in tests if least <= len(q["g"]) <= most]
        rows = {}
        for size in (10, 15, 20):
            hits = 0
            for k, q in enumerate(some):
                g = q["g"].copy()
                g[len(g) // 2:] += size * (-1) ** k
                _, jump, chance = change(g, q["spread"], rng, FEWER)
                hits += chance <= 0.05 / len(tests) and abs(jump) >= 10
            rows[str(size)] = round(hits / len(some), 2) if some else None
        power[f"{least} à {most} dates" if most < 999 else f"{least} dates ou plus"] = dict(machines=len(some), sauts_vus=rows)
    return dict(machines_testees=len(tests), les_plus_nets=found, retenus=sum(f["retenu"] for f in found), sauts_ajoutes=power)


# --- la commande « eolien offsets » et deux garde-fous ------------------------------------------------------------------------------------------------------------

def whole_farms(c, d):
    """Réunit les cases voisines d'un même parc : machines renumérotées, écarts repris contre la direction commune de chaque jour."""
    at = d.drop_duplicates(["parc", "m"])
    spots = {n: g[["lon", "lat"]].to_numpy() for n, g in at.groupby("parc")}
    root = {n: n for n in spots}

    def apart(p, q):  # une seule latitude pour les deux cases : prendre celle de chaque machine déforme les distances loin de Greenwich
        x, y = (p[:, None] - q[None]).transpose(2, 0, 1)
        return np.hypot(x * np.cos(np.radians((p[:, 1].mean() + q[:, 1].mean()) / 2)) * 111.32, y * 110.57).min()
    for a in spots:
        for b in spots:
            if a < b and apart(spots[a], spots[b]) < SAME_FARM_KM:
                root = {k: root[a] if v == root[b] else v for k, v in root.items()}
    out = []
    for _, g in d.assign(case=d.parc, numero=d.m).groupby(d.parc.map(root)):
        cells = sorted(g.case.unique())
        if len(cells) > 1:
            g = g.assign(parc="+".join(cells), m=g.numero + 100 * g.case.map(cells.index), t=g.t.str[:10])
            gap = pd.Series(diff(g.lu, g.t.map(c.persistent(c.readable(g))[0])), g.index)
            g = g.assign(ecart_outil=gap, statut=g.statut.where(gap.notna(), "review"))
        out.append(g)
    return pd.concat(out)


def turn(xy, gaps):
    """Virage du vent : le plan des écarts dans le parc, s'il prédit chaque machine nettement mieux que la moyenne des autres. Sinon zéro."""
    n = len(gaps)
    if n < 8:
        return np.zeros(n)
    A = np.c_[np.ones(n), xy]
    H = A @ np.linalg.pinv(A)
    flat, tilt = np.abs(gaps - gaps.mean()) / (1 - 1 / n), np.abs(gaps - H @ gaps) / np.maximum(1 - np.diag(H), 0.05)  # erreur sur chaque machine, prédite sans elle
    if tilt.mean() > (1 - GAIN) * flat.mean():
        return np.zeros(n)
    weight = np.ones(n)
    for _ in range(30):  # ajustement robuste : une machine défaillante ne doit pas tirer le plan à elle
        w = np.sqrt(weight)[:, None]
        plane = A @ np.linalg.lstsq(A * w, gaps * w[:, 0], rcond=None)[0]
        left = np.abs(gaps - plane)
        weight = np.minimum(1, 1.345 * max(1.4826 * np.median(left), 1.0) / np.maximum(left, 1e-6))
    return plane - np.median(plane)


def verdicts(seen, xy, turning, both, who=None, defect=0.0):
    """Verdict de la commande livrée sur chaque machine d'un parc, et le virage du vent retiré. ``seen`` : écarts [lecture réunie, rotor, ombre] x machines x dates. ``defect`` : degrés ajoutés à la machine ``who``."""
    from eolien.offsets import MAX_DEVIATION, MIN_DATES, judge
    v = seen.copy()
    if who is not None:
        v[:, who] += defect
        v[:, who, np.abs(v[0, who]) > MAX_DEVIATION] = np.nan
    some, bend = np.flatnonzero(np.isfinite(v[0]).sum(1) >= MIN_DATES), np.zeros(len(xy))
    if turning:
        bend[some] = turn(xy[some], np.nanmean(v[0, some], 1))
    rows = judge({i: list(g[np.isfinite(g)] - b) for i, (g, b) in enumerate(zip(v[0], bend))}, dict.fromkeys(range(len(xy)), v.shape[2]))[0]
    out = {r["id"]: r for r in rows if r["dates"] >= MIN_DATES}
    for i, r in out.items():
        r["alerte"] = r["verdict"] == "écart persistant"
        if both and r["alerte"]:
            r["alerte"] = bool((np.sign(r["offset_deg"]) * (np.nanmedian(v[1:, i], 1) - bend[i]) >= abs(r["offset_deg"]) / 2).all())
    return out, bend


def command(d, turning, both, added=True):
    """« eolien offsets » sur ces lectures. ``turning`` : le virage du vent est retiré. ``both`` : le rotor et l'ombre, lus séparément, doivent montrer chacun au moins la moitié de l'écart, du même côté."""
    from eolien.offsets import MIN_DATES, usable
    judged, alerts, turns, found = 0, [], [], collections.defaultdict(list)
    for name, every in d.groupby("parc"):
        ids, dates = np.unique(every.m), np.unique(every.t)
        first = every.drop_duplicates("m").set_index("m").loc[ids]
        xy = np.c_[first.lon * np.cos(np.radians(first.lat.mean())), first.lat] * 111
        ok = every[[usable(dict(status=s, deviation_deg=str(g), site_support=a)) is not None for s, g, a in zip(every.statut, every.ecart_outil, every.accord)]]
        seen = np.full((3, len(ids), len(dates)), np.nan)
        side = [ok.ecart_outil + (ok[k] - ok.lu + 90) % 180 - 90 for k in ("rotor", "ombre")]  # le sens vient de la lecture réunie
        seen[:, np.searchsorted(ids, ok.m), np.searchsorted(dates, ok.t)] = np.stack([ok.ecart_outil, *side])
        plain, bend = verdicts(seen, xy, turning, both)
        judged += len(plain)
        if bend.any():
            turns.append(dict(parc=name, machines=len(plain), d_un_bout_a_l_autre=round(float(np.ptp(bend[list(plain)])), 1)))
        alerts += [dict(parc=first.case.iloc[i], machine=int(first.numero.iloc[i]), dates=r["dates"], ecart=round(r["offset_deg"], 1)) for i, r in sorted(plain.items()) if r["alerte"]]
        for i, r in plain.items() if added else ():
            size = next(k for k in (20, 10, MIN_DATES) if r["dates"] >= k)
            found[size].append([np.mean([verdicts(seen, xy, turning, both, i, e)[0].get(i, dict(alerte=False))["alerte"] for e in (z, -z)]) for z in (5, 10, 15)])
    names = {3: "3 à 9 dates", 10: "10 à 19 dates", 20: "20 dates ou plus"}
    return dict(machines_jugees=judged, alertes=alerts, **(dict(virages=turns) if turning else {}),
                defauts_ajoutes={names[k]: dict(machines=len(v), vus=dict(zip(("5", "10", "15"), np.mean(v, 0).round(2).tolist()))) for k, v in sorted(found.items())})


# --- le bilan -----------------------------------------------------------------------------------------------------------------------------------------------------

def one_trial(c, d, relief, near, added=True):
    """Critères 8, 9 et 10 sur un fichier de lectures."""
    rng, table, farms, before, after, sure = np.random.default_rng(0), [], {}, [], [], []
    for name, every in d.groupby("parc"):
        ok = c.readable(every)
        if ok.t.nunique() < 10:
            continue
        farm, own, gap = c.persistent(ok)
        farms[name] = ok, farm, gap, (1.4826 * (gap - ok.m.map(own)).abs().groupby(ok.t).transform("median")).clip(lower=4)
        r = relief[relief.parc == name].set_index("m")
        wind = every.t.map(farm)
        shift = pd.Series(bend(r.loc[every.m], wind.to_numpy()).to_numpy(), every.index).fillna(0)
        model = c.persistent(ok.assign(lu=(ok.t.map(farm) + shift[ok.index]) % 360))[1]
        size = ok.m.value_counts()
        many = size.index[size >= 10].sort_values()
        table.append(pd.DataFrame(dict(parc=name, lu=own[many], relief=model[many])))
        for halves, e in ((before, every), (after, every.assign(lu=(every.lu - shift) % 360))):
            both = c.farm_report(e)[0].get("ecarts")
            if both:
                halves.append(np.array([v["moitie"] for v in both.values()]).T)
        for s in c.suspects(ok):
            m = s["machine"]
            i = ok.index[ok.m == m]
            w, to = ok.t[i].map(farm).to_numpy(), near[(near.parc == name) & (near.m == m)].vers.to_numpy()
            wake = (np.abs(diff(w[:, None], to[None])) <= WAKE_DEG).any(1) if len(to) else np.zeros(len(w), bool)
            sector = (np.round(w / 45) % 8).astype(int)
            middle = {k: dict(dates=int(q.sum()), ecart=round(float(np.median(gap[i][q])), 1) if q.any() else None) for k, q in (("sans_sillage", ~wake), ("dans_un_sillage", wake))}
            sure.append(dict(parc=name, machine=m, dates=len(i), ecart=s["ecart"], relief=round(float(model[m]), 1), part_du_relief=round(float(model[m] / own[m]), 2), pente=float(r.pente[m]), **middle,
                             par_direction_du_vent={n: dict(dates=int((sector == k).sum()), ecart=round(float(np.median(gap[i][sector == k])), 1)) for k, n in enumerate(("N", "NE", "E", "SE", "S", "SO", "O", "NO")) if (sector == k).any()},
                             tenu=bool(abs(model[m] / own[m]) < 0.25 and middle["sans_sillage"]["dates"] >= 3 and np.sign(own[m]) * middle["sans_sillage"]["ecart"] >= 10)))
    return dict(critere_8=together(table, rng), part_qui_se_repete=dict(lue=c.repeated(before, np.random.default_rng(0)), relief_retire=c.repeated(after, np.random.default_rng(0))), critere_9=sure, critere_10=changes(farms, rng, added))


def bilan(added=True):
    """``added`` : avec les défauts et les sauts ajoutés, le plus long du calcul."""
    c, relief, near = sibling("63_cbers"), pd.read_csv(RELIEF), pd.read_csv(NEAR)
    d = {"essai_6": pd.read_csv(c.READINGS), "essai_7": pd.read_csv(c.OTHERS)}
    out = {name: one_trial(c, q, relief, near, added) for name, q in d.items()}
    every = whole_farms(c, pd.concat(d.values(), ignore_index=True))
    out["ensemble"] = dict(cases=every.case.nunique(), parcs=every.parc.nunique(), machines=len(every.drop_duplicates(["parc", "m"])), lectures=len(every),
                           **{name: command(every, *guards, added) for name, guards in (("commande_livree", (False, False)), ("virage_retire", (True, False)), ("virage_retire_rotor_et_ombre_d_accord", (True, True)))})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["relief", "bilan"])
    ap.add_argument("--turbines", type=Path, help="positions des éoliennes (id, lon, lat)")
    a = ap.parse_args()
    if a.etape == "relief":
        relief(a)
    else:
        B = bilan()
        REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
        print(json.dumps(B, indent=1, ensure_ascii=False))
