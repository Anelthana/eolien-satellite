"""Pays-Bas : combien d'éoliennes sont tournées durablement de travers face à leurs voisines ? (docs/protocole_solutions.md, essai 28)

    python scripts/99_netherlands.py reunir --work DOSSIER   # lectures laser et photos -> results/pays_bas_*.csv
    python scripts/99_netherlands.py simuler                 # le jugement sur des données inventées -> results/pays_bas_simulation.json
    python scripts/99_netherlands.py juger                   # sans image -> results/pays_bas_bilan.json
    python scripts/99_netherlands.py suspectes               # après coup -> results/pays_bas_suspectes.csv et .json

Laser : AHN3 à AHN6. Photos : Beeldmateriaal, prises une par une, CC BY 4.0 (basisdata.nl). Photos annuelles : essai 8.
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
MACHINES, LASER, PHOTOS, GAPS, REPORT, FAKE, YEARLY, LIST = (RESULTS / f for f in ("pays_bas_machines.csv", "pays_bas_laser.csv", "pays_bas_photos.csv", "pays_bas_ecarts.csv", "pays_bas_bilan.json", "pays_bas_simulation.json", "annuel_lectures.csv", "pays_bas_suspectes.csv"))
AROUND, MINUTES, STRIP, OTHERS, AGREE, CLOSE, STOPPED = 2500, 15, 400, 3, 0.8, 20, 45  # mètres ; minutes ; photos d'une même bande, faute d'heure ; voisines ; part d'accord, à tant de degrés ; machine arrêtée au-delà
DAYS, ASKEW, SIDE, BESIDE, UPWIND, FREE = 8, 7, 0.8, 5, 1500, 3  # désignée : jours de photo, degrés, part du même côté, degrés face aux deux plus proches, amont (m), jours sans amont
CHANCE = 0.05  # machines « réparées et prouvées » que des dates mélangées donneraient en moyenne dans tout le pays
LASER_DAYS, HOLD, STRAIGHT = 2, 5, 2  # laser : jours, degrés pour confirmer, degrés sous lesquels une machine est droite


def lines(f):
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]


def reunir(work, name="pays"):
    m = pd.read_parquet(work / "cat/machines.parquet")
    m.assign(m=range(len(m)))[["m", "id", "lon", "lat", "x", "y"]].round(6).to_csv(MACHINES, index=False)
    who = dict(zip(m.id, range(len(m))))
    rows = [dict(m=who[i], source=s, jour=q["jour"], utc=q["utc"], lu=q["azimut"], part=q["part"], marge=q["marge"], jeu=q.get("jeu"), points=q["points"]) for i, s, found in lines(work / f"laser_{name}.jsonl") for q in found]
    d = pd.DataFrame(rows)
    d["jour"] = d.jour.where(~d.jour.between("2020-04-05", "2020-04-11") | (d.source != "AHN3"), "semaine inconnue, jour " + d.jour.str[-2:].astype(int).sub(5).astype(str))  # une partie d'AHN3 ne donne que l'heure dans la semaine
    d.sort_values(["m", "jour", "utc"]).to_csv(LASER, index=False)
    p = pd.DataFrame([q for q in lines(work / f"photos_{name}.jsonl") if "lu" in q])
    gps = p.gps.map(lambda g: (g or {}).get("GPS_TIME")).astype("string").str.zfill(6)
    p["sec"] = (gps.str[:2].astype("Float64") * 3600 + gps.str[2:4].astype("Float64") * 60 + gps.str[4:].astype("Float64")).fillna(p.sec.astype("Float64"))
    p["jour"] = p.gps.map(lambda g: "20" + g["GPS_DATE"] if g and "GPS_DATE" in g else None).fillna(p.jour)
    p[["m", "vol", "jour", "sec", "nom", "pente", "lu", "conf", "pres", "est", "nord", "vide"]].sort_values(["vol", "jour", "m"]).to_csv(PHOTOS, index=False)


def middle(v):
    """Direction médiane d'un groupe de machines."""
    c = v[np.argmin([np.abs(diff(v, a)).sum() for a in v])]
    return c + np.median(diff(v, c))


def readings():
    """Toutes les lectures sûres : machine, jour, source, instant en minutes (ou place dans la bande), groupe où l'instant a un sens."""
    a = pd.read_csv(LASER)
    a = a[(a.part >= 0.6) & (a.marge >= 0.1) & (a.jeu <= 4)]  # règle des essais laser
    a = pd.DataFrame(dict(m=a.m, jour=a.jour, genre="laser", source=a.source, groupe=a.source + a.jour, t=a.utc * 60, large=MINUTES, lu=a.lu))
    p = pd.read_csv(PHOTOS, dtype={"jour": str})
    p = p[(p.conf >= 0.8) & (p.pres >= 0.5)]
    strip = p.nom.map(lambda n: re.search(r"^(.*?)(\d{4})\D*$", n).groups())
    timed = p.sec.notna()
    p = pd.DataFrame(dict(m=p.m, jour=p.jour.fillna("") + p.vol, genre="photo", source=p.vol, groupe=(p.vol + p.jour.fillna("")).where(timed, strip.str[0]), t=(p.sec / 60).where(timed, strip.str[1].astype(float)), large=np.where(timed, MINUTES, STRIP), lu=p.lu))
    y = pd.read_csv(YEARLY)
    y, m = y[(y.source == "nl") & (y.statut == "ok")], pd.read_csv(MACHINES)
    dx, dy = np.subtract.outer(y.lon.to_numpy(), m.lon.to_numpy()) * 68500, np.subtract.outer(y.lat.to_numpy(), m.lat.to_numpy()) * 111200  # même machine : à moins de 30 m (la liste a changé de numéros)
    far = np.hypot(dx, dy)
    y = y.assign(m=m.m.to_numpy()[far.argmin(1)])[far.min(1) < 30].drop_duplicates(["m", "photo"])
    new = y.photo.str[:4].astype(int) * 10 + y.photo.str.contains("HR", case=False)
    y = y[~new.isin([20240, 20241, 20250, 20251, 20261])]  # mêmes vols que les photos prises une par une
    y = pd.DataFrame(dict(m=y.m, jour=y.photo, genre="photo", source="annuel", groupe=y.photo, t=0.0, large=1, lu=y.lu))
    return pd.concat([a, p, y], ignore_index=True)


def around(m):
    """Voisines à moins de ``AROUND`` : [(numéros, distances, azimuts)], de la plus proche à la plus lointaine."""
    x, out = m[["x", "y"]].to_numpy(), []
    for i in range(len(m)):
        v = x - x[i]
        h = np.hypot(*v.T)
        k = np.argsort(h)[1:]
        k = k[h[k] <= AROUND]
        out.append((k, h[k], np.degrees(np.arctan2(v[k, 0], v[k, 1])) % 360))
    return out


def gaps(r, near):
    """Écart aux voisines vues au même moment, une valeur par machine, par jour et par source. ``b1``, ``b2`` : face aux deux plus proches ; ``amont`` : une machine est au vent."""
    out = []
    for (g, day, kind, source), q in r.groupby(["groupe", "jour", "genre", "source"]):
        m, t, lu, width = q.m.to_numpy(), q.t.to_numpy(), q.lu.to_numpy(), q.large.iloc[0]
        where = {i: np.flatnonzero(m == i) for i in np.unique(m)}
        for i, mine in where.items():
            k, far, az = near[i]
            seen = [(j, h) for j, h in zip(k, far) if j in where]
            if len(seen) < OTHERS:
                continue
            found = []
            for a in mine:
                others, two = [], []
                for j, _ in seen:
                    b = where[j][np.argmin(np.abs(t[where[j]] - t[a]))]
                    if abs(t[b] - t[a]) <= width:
                        others.append(lu[b])
                        two.append(j)
                if len(others) < OTHERS:
                    continue
                others = np.array(others)
                c = middle(others)
                e = float(diff(lu[a], c))
                if (np.abs(diff(others, c)) < CLOSE).mean() >= AGREE and abs(e) <= STOPPED:
                    b = [float(diff(lu[a], others[two.index(j)])) if j in two else np.nan for j in k[:2]]
                    found.append((e, *b, bool(((np.abs(diff(az, c)) <= 20) & (far <= UPWIND)).any()), len(others)))
            if found:
                f = np.array(found, float)
                out.append(dict(m=i, jour=day, genre=kind, source=source, ecart=np.median(f[:, 0]), b1=np.median(f[:, 1]), b2=np.median(f[:, 2]), amont=f[:, 3].mean() > 0.5, voisines=int(np.median(f[:, 4]))))
    return pd.DataFrame(out).round(1)


def spread(e, near, cell, rng, beside=False, draws=2000):
    """Produit moyen de l'écart en photo et de l'écart au laser d'une même machine (ou de sa plus proche voisine), et son intervalle : parcs tirés au sort."""
    s = e.groupby(["m", "genre"]).ecart.agg(["sum", "size"]).unstack()
    p, a = s.xs("photo", axis=1, level=1).dropna(), s.xs("laser", axis=1, level=1).dropna()
    rows = [(cell[i], p["sum"][i] * a["sum"][j], p["size"][i] * a["size"][j]) for i in p.index if (j := next((k for k in near[i][0] if k in a.index), -1) if beside else i) in a.index]
    d = pd.DataFrame(rows, columns=["cell", "produit", "paires"]).groupby("cell")[["produit", "paires"]].sum().to_numpy()
    k = rng.integers(len(d), size=(draws, len(d)))
    tries = d[k].sum(1)
    return dict(machines=len(rows), produit=round(float(d[:, 0].sum() / d[:, 1].sum()), 2), intervalle_95=[round(float(v), 2) for v in np.quantile(tries[:, 0] / tries[:, 1], (0.025, 0.975))])


def share(var):
    """Part des machines au-delà de 5, 8 et 10°, pour une répartition en cloche et pour une répartition à bords plus larges (Student à 4 degrés de liberté)."""
    from math import erfc, sqrt
    s = sqrt(max(var, 0))
    if not s:
        return {}

    def student(x):
        u = x * sqrt(2) / s  # variance de Student(4) : 2
        c = u / sqrt(4 + u * u)
        return 1 - (c + c * (1 - c * c) / 2)
    return {f"plus_de_{k}": [round(100 * erfc(k / s / sqrt(2)), 2), round(100 * student(k), 2)] for k in (5, 8, 10)}


def one(p, days=DAYS):
    """Une machine en photo : médiane, part du même côté, et la règle qui la désigne."""
    mid = p.ecart.median()
    s, free = np.sign(mid), p[~p.amont.astype(bool)]
    far = [s * p[b].median() for b in ("b1", "b2") if p[b].notna().any()]
    side = float((np.sign(p.ecart) == s).mean())
    return dict(jours=len(p), photo=round(float(mid), 1), cote=round(side, 2), sans_amont=round(float(free.ecart.median()), 1) if len(free) else None,
                designee=bool(len(p) >= days and abs(mid) >= ASKEW and side >= SIDE and len(far) == 2 and min(far) >= BESIDE and len(free) >= min(FREE, days // 2) and s * free.ecart.median() >= BESIDE))


def years(e):
    """Année de chaque jour. Sans date (une partie d'AHN3), on sait seulement que c'est avant 2020 : 2019,5 ne passe « avant » qu'à partir de 2020."""
    return e.jour.map(lambda d: float(d[:4]) if d[:4].isdigit() else 2019.5).to_numpy()


def mended(p, py, a, ay):
    """Écart qui disparaît : (année, avant, après, netteté du changement, prouvé par le laser) ou None. ``p``, ``a`` : écarts en photo et au laser ; ``py``, ``ay`` : leurs années."""
    best = None
    for c in range(2017, 2027):
        x, y = p[py < c], p[py >= c]
        if min(len(x), len(y)) < 4 or abs(x.mean()) < 3:
            continue
        b, z = np.median(x), np.median(y)
        if abs(b) >= ASKEW and (np.sign(x) == np.sign(b)).mean() >= SIDE and abs(z) <= 3 and (best is None or abs(b - z) > abs(best[1] - best[2])):
            best = (c, float(b), float(z))
    if best is None:
        return None
    c, b, z = best
    dated = ay != 2019.5
    x, y = a[(ay < c) & (dated | (c >= 2020))] * np.sign(b), a[(ay >= c) & dated] * np.sign(b)
    u, w = p[py < c], p[py >= c]
    clear = abs(u.mean() - w.mean()) / np.sqrt(((u - u.mean()) ** 2).sum() + ((w - w.mean()) ** 2).sum() + 1e-9) * np.sqrt((len(p) - 2) / (1 / len(u) + 1 / len(w)))
    return (*best, float(clear), bool(len(x) and len(y) and np.median(x) >= HOLD and np.median(y) <= 3))


def repairs(e, rng, draws=100):
    """Machines réparées, et ce que donneraient les mêmes écarts avec des dates mélangées."""
    beam = {i: (q.ecart.to_numpy(), years(q)) for i, q in e[e.genre == "laser"].groupby("m")}
    empty = (np.empty(0), np.empty(0))
    sets = [(i, q.ecart.to_numpy(), years(q), *beam.get(i, empty)) for i, q in e[e.genre == "photo"].groupby("m") if len(q) >= 8]
    found = [dict(m=int(i), annee=r[0], avant=round(r[1], 1), apres=round(r[2], 1), nettete=round(r[3], 2), laser=r[4]) for i, *x in sets if (r := mended(*x))]
    luck = [r[3] for _ in range(draws) for _, p, py, a, ay in sets if (r := mended(rng.permutation(p), py, rng.permutation(a), ay)) and r[4]]
    bar = next(b / 4 for b in range(8, 100) if sum(v >= b / 4 for v in luck) <= draws * CHANCE)  # plus bas seuil de netteté où le hasard ne prouve presque jamais une machine
    return dict(reparees=found, seuil=bar, prouvees=sum(q["laser"] and q["nettete"] >= bar for q in found), hasard_sans_seuil=round(len(luck) / draws, 2), hasard=sum(v >= bar for v in luck) / draws)


def verdict(photo, laser):
    if len(laser) < LASER_DAYS:
        return "non tranchee"
    v = np.sign(photo) * laser.median()
    return "confirmee" if v >= HOLD else "dementie" if v < STRAIGHT else "non tranchee"


def juger(save=True, r=None, draws=100):
    m = pd.read_csv(MACHINES)
    near, cell = around(m), list(zip(m.x // 4000, m.y // 4000))
    e = gaps(readings() if r is None else r, near)
    if save:
        e.to_csv(GAPS, index=False)
    photo, laser = (e[e.genre == g] for g in ("photo", "laser"))
    t = pd.DataFrame([dict(m=i, **one(q)) for i, q in photo.groupby("m")])
    beam = dict(list(laser.groupby("m").ecart))
    empty = pd.Series(dtype=float)
    t["laser_jours"] = [len(beam.get(i, empty)) for i in t.m]
    t["laser"] = [round(float(beam[i].median()), 1) if i in beam else None for i in t.m]
    t["verdict"] = [verdict(a, beam.get(i, empty)) for i, a in zip(t.m, t.photo)]
    t = t.merge(m[["m", "id", "lon", "lat"]], on="m")
    named, straight = t[t.designee], t[(t.jours >= DAYS) & (t.photo.abs() < STRAIGHT) & (t.laser_jours >= LASER_DAYS)]
    can = named[named.laser_jours >= LASER_DAYS]
    rng = np.random.default_rng(28)
    own, beside = spread(e, near, cell, rng), spread(e, near, cell, rng, beside=True)
    ok, wrong = float((can.verdict == "confirmee").mean()) if len(can) else 0.0, float((straight.laser.abs() >= HOLD).mean()) / 2 if len(straight) else 1.0  # d'un seul côté, comme pour une désignée
    out = dict(machines=len(m), ecarts=len(e), jours={g: q.groupby("m").size().describe()[["count", "mean", "50%"]].round(1).to_dict() for g, q in e.groupby("genre")}, dispersion={s: round(float(q.ecart.abs().median()), 1) for s, q in e.groupby("source")},
               produit=own, produit_voisine=beside, ecart_durable=round(max(own["produit"], 0) ** 0.5, 1), parts=share(own["produit"]), parts_basses=share(own["intervalle_95"][0]), parts_hautes=share(own["intervalle_95"][1]),
               machines_a_8_jours=int((t.jours >= DAYS).sum()), designees=named.drop(columns=["designee"]).to_dict("records"), jugeables=len(can), confirmees=int((named.verdict == "confirmee").sum()), dementies=int((named.verdict == "dementie").sum()), part_confirmee=round(ok, 2), au_dela_du_hasard=round(float((named.verdict == "confirmee").sum()) - wrong * len(can), 1), droites=len(straight), droites_qui_passent=round(wrong, 2))
    out["reparations"] = repairs(e, rng, draws)
    if save:
        out["moins_de_jours"] = fewer(photo, beam)
    out["criteres"] = {"51": bool(own["intervalle_95"][0] > 0 and beside["produit"] < own["produit"] / 2), "52": bool(ok >= 0.6 and wrong <= 0.15), "53": out["au_dela_du_hasard"] >= 10, "54": out["reparations"]["prouvees"] >= 1}
    if save:
        REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def fewer(photo, beam, draws=20):
    """Étape C : la même recherche avec moins de jours de photo, tirés au sort. Pour chaque nombre de jours : machines désignées, jugées et confirmées par le laser, en moyenne."""
    sets, out, rng = {i: q for i, q in photo.groupby("m")}, {}, np.random.default_rng(3)
    for days in (3, 5, 8, 12, 16):
        n = []
        for _ in range(draws):
            v = [verdict(o["photo"], beam[i]) if i in beam else "non tranchee" for i, q in sets.items() if len(q) >= days and (o := one(q.iloc[rng.choice(len(q), days, replace=False)], days))["designee"]]
            n.append((len(v), v.count("confirmee"), v.count("dementie")))
        a = np.mean(n, 0)
        out[days] = dict(machines=sum(len(q) >= days for q in sets.values()), designees=round(float(a[0]), 1), confirmees=round(float(a[1]), 1), dementies=round(float(a[2]), 1))
    return out


def both(v, laser, bar=5):
    """Netteté d'un écart vu des deux côtés : zéro si la médiane des photos et celle du laser ne sont pas à ``bar`` ou plus du même côté."""
    p, a = v[~laser], v[laser]
    s = np.sign(np.median(p))
    return float(abs(v.mean()) / (max(v.std(ddof=1), 5) / len(v) ** 0.5)) if min(s * np.median(p), s * np.median(a)) >= bar else 0.0


def suspectes(draws=600):
    """Après coup : machines qui s'écartent du même côté sur les photos et au laser, et combien le hasard en donnerait (signe de chaque jour tiré à pile ou face), puis avec l'écart ordinaire entre voisines en plus."""
    e, m, rng = pd.read_csv(GAPS), pd.read_csv(MACHINES).set_index("m"), np.random.default_rng(28)
    sets = {i: (q.ecart.to_numpy(), (q.genre == "laser").to_numpy(), q) for i, q in e.groupby("m") if len(q) >= 6 and (q.genre == "laser").sum() >= 2 and (q.genre == "photo").sum() >= 4}
    seen = {i: both(v, a) for i, (v, a, _) in sets.items()}
    luck = np.array([[both(v * rng.choice([-1, 1], len(v)), a) for v, a, _ in sets.values()] for _ in range(draws)])
    wide = json.loads(REPORT.read_text(encoding="utf-8"))["ecart_durable"]  # écart ordinaire d'une machine à ses voisines, de l'étape A
    plain = np.array([[both(v * rng.choice([-1, 1], len(v)) + rng.normal(0, wide), a) for v, a, _ in sets.values()] for _ in range(draws)])
    levels = {str(h): dict(trouvees=sum(t >= h for t in seen.values()), hasard=round(float((luck >= h).sum(1).mean()), 2), ecarts_ordinaires=round(float((plain >= h).sum(1).mean()), 2)) for h in (2, 2.5, 3, 3.5, 4)}
    rows = [dict(m=i, lat=m.lat[i], lon=m.lon[i], jours=len(q), jours_laser=int(a.sum()), moyenne=round(float(v.mean()), 1), photo=round(float(np.median(v[~a])), 1), laser=round(float(np.median(v[a])), 1), meme_cote=round(float((np.sign(v) == np.sign(np.median(v))).mean()), 2), voisine_1=round(float(q.b1.median()), 1), voisine_2=round(float(q.b2.median()), 1),
                 premier=min((d for d in q.jour.str[:4] if d.isdigit()), default=""), dernier=max((d for d in q.jour.str[:4] if d.isdigit()), default=""), nettete=round(seen[i], 1)) for i, (v, a, q) in sets.items() if seen[i] >= 3]
    pd.DataFrame(rows).sort_values("nettete", ascending=False).to_csv(LIST, index=False)
    out = dict(machines=len(sets), seuils=levels, retenues=len(rows))
    LIST.with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def invent(m, own, common, wind, seed=1, photos=14, lasers=4, noise=7):
    """Lectures inventées. ``own`` : écart durable ordinaire (écart type) ; ``common`` : part de machines faussées de 12° ; ``wind`` : écart durable du vent local, partagé entre voisines."""
    r, n = np.random.default_rng(seed), len(m)
    bad = r.random(n) < common
    fixed = r.normal(0, own, n) + bad * 12 * r.choice([-1, 1], n)
    mended_ones = bad & (r.random(n) < 0.5)  # la moitié des machines faussées est réparée en 2021
    f, ph = r.normal(0, 1, (40, 2)) / 1500, r.uniform(0, 6.28, 40)
    fixed += wind * np.sin(m[["x", "y"]].to_numpy() @ f.T + ph).sum(1) / np.sqrt(20)
    fixed = fixed + np.zeros(n)
    healed = np.where(mended_ones, 0.0, fixed)
    rows = []
    for k in range(photos + lasers):
        g = "photo" if k < photos else "laser"
        year = 2016 + k * 11 // photos if k < photos else (2016, 2018, 2023, 2026)[(k - photos) % 4]
        now = fixed if year < 2021 else healed
        seen = np.flatnonzero(r.random(n) < 0.8)
        rows.append(pd.DataFrame(dict(m=seen, jour=f"{year} d{k}", genre=g, source=g, groupe=f"d{k}", t=0.0, large=1, lu=(r.uniform(0, 360) + now + r.normal(0, noise, n))[seen] % 360)))
    return pd.concat(rows, ignore_index=True), bad, mended_ones


def simuler():
    m, out = pd.read_csv(MACHINES), {}
    for name, a in dict(rien=(0, 0, 0), petits_ecarts=(2, 0, 0), une_sur_cent=(2, 0.01, 0), vent_local_seul=(0, 0, 4)).items():
        r, bad, healed = invent(m, *a)
        o = juger(save=False, r=r, draws=20)
        named = [q["m"] for q in o["designees"]]
        fix = [q for q in o["reparations"]["reparees"] if q["laser"] and q["nettete"] >= o["reparations"]["seuil"]]
        out[name] = dict(faussees=int(bad.sum()), reparees_cachees=int(healed.sum()), reparees_prouvees=len(fix), dont_vraies=int(healed[[q["m"] for q in fix]].sum()), seuil=o["reparations"]["seuil"], hasard_sans_seuil=o["reparations"]["hasard_sans_seuil"], designees=len(named), dont_faussees=int(bad[named].sum())) | {k: o[k] for k in ("produit", "produit_voisine", "jugeables", "confirmees", "dementies", "droites_qui_passent", "au_dela_du_hasard", "criteres")}
    FAKE.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=("reunir", "simuler", "juger", "suspectes"))
    ap.add_argument("--work", type=Path)
    a = ap.parse_args()
    if a.etape == "reunir":
        reunir(a.work)
    else:
        print(json.dumps(dict(juger=juger, simuler=simuler, suspectes=suspectes)[a.etape](), ensure_ascii=False))
