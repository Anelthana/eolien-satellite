"""Une grande éolienne est-elle à l'arrêt quand ses voisines du même modèle tournent ? Sentinel-2, mois par mois, face au registre danois (docs/protocole_solutions.md, essai 46)

    python scripts/121_sentinel_neighbours.py regler                                                                              # parcs britanniques, sans image -> results/sentinel_voisines_modele.json
    python scripts/121_sentinel_neighbours.py lire --lot rodage --data vinddata.xlsx --passe historique.xlsx --work T [--part 0/4]
    python scripts/121_sentinel_neighbours.py mesurer --lot rodage --data vinddata.xlsx --passe historique.xlsx --work T            # -> results/sentinel_voisines_rodage.csv
    python scripts/121_sentinel_neighbours.py pannes --arrets ShutdownDuration.csv --work T                                        # Hill of Towie, 2017 à 2024 -> results/sentinel_voisines_pannes.csv
    python scripts/121_sentinel_neighbours.py juger                                                                                # sans image -> results/sentinel_voisines_bilan.json

Lots : « rodage », les machines de 70 m ou plus de l'essai 43 ; « jugement », celles qu'aucun essai Sentinel-2 n'a regardées.
Pannes : le relevé des arrêts publié par l'exploitant de Hill of Towie (https://zenodo.org/records/25017004, CC BY 4.0), dans les mois que l'essai 44 n'a pas ouverts.
"""
import argparse
import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL, REPORT = (ROOT / "results" / f"sentinel_voisines_{n}.json" for n in ("modele", "bilan"))
ROTOR, NEAR, ALIKE, MOST = 70, 4000, 2, 6  # rotor (m) ; voisines : distance (m), écart de rotor (m), nombre
OPENED = {f"{y}-{m:02d}" for y, a, b in ((2018, 3, 9), (2019, 1, 7), (2020, 2, 8), (2022, 4, 11)) for m in range(a, b + 1)}  # mois de Hill of Towie déjà ouverts
LONG = 14  # une longue panne (jours)
SIZES = (80, 100)  # rotors (m) où la règle est jugée : ceux des parcs de réglage vont de 82 à 92
NONE, LITTLE, USUAL, MONTHS = 0.02, 0.2, (0.8, 1.25), range(2, 12)  # production rapportée à l'habitude ; décembre et janvier : soleil trop bas
AROUND, CLOUDS, PASSES, OTHERS, FALSE, SEED = 8, 50, 2, 2, 0.05, 46


def load(n):
    spec = importlib.util.spec_from_file_location(f"s{n[:3]}", ROOT / "scripts" / n)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def groups(a):
    """Par machine arrêtée : elle, ses voisines du même modèle, et un mois tiré au sort parmi ceux où deux voisines au moins produisent."""
    s118 = load("118_sentinel_stopped.py")
    s118.ROTOR = ROTOR
    m, months, share = s118.sheet(a.data, a.passe)
    old = set(pd.read_csv(s118.READ, dtype={"paire": str}).paire)
    x, y, r = (m[c].to_numpy(float) for c in ("x", "y", "rotor"))
    rng, out = np.random.default_rng(SEED), []
    for i in range(len(m)):
        if (m.index[i] in old) != (a.lot == "rodage"):
            continue
        far = np.hypot(x - x[i], y - y[i])
        near = [j for j in np.argsort(far) if j != i and far[j] < NEAR and abs(r[j] - r[i]) <= ALIKE][:MOST]
        limit = NONE if a.lot == "rodage" else LITTLE
        stops = [k for k, c in enumerate(months) if int(c[5:7]) in MONTHS and share[i, k] < limit and (share[i, k + 1:] > LITTLE).any() and sum(share[j, k] > 0.5 for j in near) >= OTHERS]
        if stops:
            out.append(([i, *near], months[int(rng.choice(stops))]))
    return m, pd.DataFrame(share, m.index, months), out


def lire(a):
    from pyproj import Transformer
    s119, (part, parts) = load("119_sentinel_spinning.py"), map(int, a.part.split("/"))
    m, _, todo = groups(a)
    if part == 0:
        print(len(todo), "groupes")
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(m.x.to_numpy(), m.y.to_numpy())

    def plan(g):
        mid = pd.Period(g[1])
        cut = [(mid + k).start_time.strftime("%Y-%m-%d") for k in (-AROUND, 0)], [(mid + k).end_time.strftime("%Y-%m-%d") for k in (-1, AROUND)]
        return g, s119.search(lon[g[0][0]], lat[g[0][0]], list(zip(*cut)), CLOUDS)

    with ThreadPoolExecutor(4) as ex:
        jobs = [(g, q) for g, d in ex.map(plan, todo[part::parts]) for q in d.itertuples()]
    with ThreadPoolExecutor(20) as ex:
        got = list(ex.map(lambda j: s119.chips(j[1], lon[j[0][0]], lat[j[0][0]]), jobs))
    rows = [(m.index[g[0][0]], m.index[g[0][j]], q.scene, q.heure.to_datetime64(), im) for (g, q), h in zip(jobs, got) if not isinstance(h, str) for j, im in h]
    np.savez_compressed(a.work / f"voisines_{a.lot}_{part}.npz", **{c: [q[k] for q in rows] for k, c in enumerate(("groupe", "id", "scene", "heure", "im"))})
    print(a.lot, a.part, len(jobs), "passages", len(rows), "vignettes", sum(isinstance(h, str) for h in got), "erreurs")


def pannes(a):
    """Chaque passage sur Hill of Towie, avec l'état donné par l'exploitant : part des 40 minutes autour où la machine est déclarée arrêtée, et durée de l'arrêt en jours."""
    s119 = load("119_sentinel_spinning.py")
    o = pd.read_csv(a.arrets)
    o.columns = ["t", "id", "s"]
    o["t"], o["id"] = pd.to_datetime(o.t).dt.tz_localize(None).astype("datetime64[ns]"), "H" + o.id.str[1:]
    o = o.pivot(index="t", columns="id", values="s").sort_index() / 600
    m = s119.machines("towie")
    scenes = s119.search(m.lon.mean(), m.lat.mean(), [(f"{y}-{b}", f"{y}-{e}") for y in range(2017, 2025) for b, e in (("01-01", "06-30"), ("07-01", "12-31"))])
    scenes = scenes[scenes.heure < o.index[-1]]
    with ThreadPoolExecutor(20) as ex:
        got = list(ex.map(lambda q: s119.chips(q, m.lon.to_numpy(), m.lat.to_numpy()), scenes.itertuples()))
    rows = [("towie", m.id[j], q.scene, q.heure.to_datetime64(), im) for q, h in zip(scenes.itertuples(), got) if not isinstance(h, str) for j, im in h]
    f = a.work / "pannes.npz"
    np.savez(f, **{c: [q[k] for q in rows] for k, c in enumerate(("groupe", "id", "scene", "heure", "im"))})
    d = measure(f)
    days = o.resample("D").mean() > 0.9
    length = days.apply(lambda c: c.groupby((c != c.shift()).cumsum()).transform("size").where(c, 0))
    around = [o[i].loc[t - s119.BEFORE:t + s119.AFTER] for i, t in zip(d.id, d.heure)]
    d["arret"], d["jours"] = [round(float(q.mean()), 2) if len(q) else np.nan for q in around], [int(length.at[t.floor("D"), i]) for i, t in zip(d.id, d.heure)]
    d["mois"] = d.heure.dt.strftime("%Y-%m")
    d.sort_values(["heure", "id"]).to_csv(ROOT / "results" / "sentinel_voisines_pannes.csv", index=False)
    print(len(scenes), "passages", sum(isinstance(h, str) for h in got), "erreurs", len(d), "vues nettes")


def measure(file):
    s119, p = load("119_sentinel_spinning.py"), np.load(file)
    d = pd.DataFrame({c: p[c] for c in ("groupe", "id", "scene", "heure")})
    x, fond = s119.residues(d.drop(columns="id").assign(id=d.groupe + d.id), p["im"].astype("float32"))
    keep = np.flatnonzero(fond > s119.CLEAR)
    model = json.loads(MODEL.read_text("utf-8"))
    return d.iloc[keep].assign(note=s119.score(model, s119.inputs(pd.DataFrame([s119.features(x[i]) for i in keep]))).round(3))


def mesurer(a):
    m, share, _ = groups(a)
    with ProcessPoolExecutor(4) as ex:
        d = pd.concat(ex.map(measure, sorted(a.work.glob(f"voisines_{a.lot}_*.npz"))))
    d["mois"] = d.heure.dt.strftime("%Y-%m")
    d["production"] = [round(share.at[g, k], 3) if k in share.columns else np.nan for g, k in zip(d.id, d.mois)]
    d["rotor"] = d.id.map(m.rotor)
    d.sort_values(["groupe", "id", "heure"]).to_csv(ROOT / "results" / f"sentinel_voisines_{a.lot}.csv", index=False)
    print(a.lot, len(d), "vues nettes")


def gaps(d):
    """Note d'une machine, moins la médiane des autres du groupe, dans la même image."""
    d = d.sort_values(["groupe", "scene"], ignore_index=True)
    out = np.full(len(d), np.nan)
    for w in d.groupby(["groupe", "scene"]).indices.values():
        v = d.note.to_numpy()[w]
        if len(v) > OTHERS:
            out[w] = [v[i] - np.median(np.delete(v, i)) for i in range(len(v))]
    return d.assign(ecart=out)


def broken(d, limit):
    """Mois jamais ouverts de Hill of Towie : arrêtée à tous les passages d'après l'exploitant, ou à aucun ; puis les longues pannes, une par une."""
    d = gaps(d)
    d = d[d.ecart.notna() & ~d.mois.isin(OPENED) & d.mois.str[5:].astype(int).isin(MONTHS)]
    q = d.groupby(["id", "mois"]).agg(vues=("ecart", "size"), ecart=("ecart", "median"), bas=("arret", "min"), haut=("arret", "max"), jours=("jours", "max")).reset_index()
    q = q[q.vues >= PASSES]
    down, up, hit = q.bas >= 0.99, q.haut <= 0, q.ecart > limit
    long = q[down & (q.jours >= LONG)].assign(vu=hit).groupby(["id", "jours"]).vu.agg(["size", "sum"]).reset_index()
    return dict(mois_en_panne=int(down.sum()), trouves=int((down & hit).sum()), mois_sans_arret=int(up.sum()), fausses=int((up & hit).sum()),
                longues_pannes=[dict(machine=r.id, jours=int(r.jours), mois_vus=int(r["size"]), mois_signales=int(r["sum"])) for _, r in long.iterrows()])


def afterwards(d, limit):
    """Hors critères, calculé après le verdict : chaque passage seul, les arrêts d'une semaine ou plus pris en entier, et les suites de passages sans arrêt."""
    s119, d = load("119_sentinel_spinning.py"), gaps(d)
    d = d[d.ecart.notna()]
    n = d[~d.mois.isin(OPENED) & d.mois.str[5:].astype(int).isin(MONTHS)]
    a, b = n[n.arret >= 0.99].ecart, n[n.arret <= 0].ecart
    out = dict(par_passage=dict(arrets=len(a), trouves=int((a > limit).sum()), sans_arret=len(b), fausses=int((b > limit).sum()), auc=round(float(s119.auc(a, b)), 3)))
    long = d[(d.arret >= 0.99) & (d.jours >= 7)]
    out["arrets_d_une_semaine"] = [dict(machine=i, jours=int(j), passages=len(g), ecart_median=round(float(g.ecart.median()), 2), signale=bool(g.ecart.median() > limit), mois_deja_ouvert=bool(g.mois.isin(OPENED).any())) for (i, j), g in long.groupby(["id", "jours"])]
    calm = d[d.arret <= 0].sort_values(["id", "heure"])
    out["suites_sans_arret"] = {}
    for k in (2, 3, 5):
        v = calm.groupby("id").ecart.transform(lambda q, k=k: q.rolling(k).median()).dropna()
        out["suites_sans_arret"][str(k)] = dict(suites=len(v), fausses=int((v > limit).sum()))
    return out


def monthly(d):
    d = gaps(d)
    q = d[d.ecart.notna()].groupby(["groupe", "id", "mois"]).agg(vues=("ecart", "size"), ecart=("ecart", "median"), production=("production", "first")).reset_index()
    q = q[(q.vues >= PASSES) & q.mois.str[5:].astype(int).isin(MONTHS)]
    # une machine vue dans deux groupes ne compte qu'une fois par mois
    q = q.sort_values("vues", ascending=False).drop_duplicates(["id", "mois"])
    p = q.production
    return q.assign(etat=np.where(p < NONE, "nul", np.where(p < LITTLE, "presque_nul", np.where(p.between(*USUAL), "normal", "autre"))))


def regler():
    """La note : essai 45. Le seuil : chaque parc britannique noté par les deux autres, mois où la machine marche à tous les passages."""
    s119 = load("119_sentinel_spinning.py")
    model = json.loads((ROOT / "results" / "sentinel_mois_modele.json").read_text("utf-8"))
    d = s119.clear(pd.concat([s119.table(k).assign(parc=k) for k in s119.FARMS])).reset_index(drop=True)
    learn, x = (d.etat == "marche") | (d.pale >= 50), s119.inputs(d)
    d["note"] = 0.0
    for k in s119.FARMS:
        t = (learn & (d.parc != k)).to_numpy()
        d.loc[d.parc == k, "note"] = s119.score(s119.fit(x[t], (d.etat[t] == "arret").to_numpy(), 30), x[d.parc == k])
    q = gaps(d.assign(groupe=d.parc))
    q = q[q.ecart.notna()].assign(mois=q.heure.dt.strftime("%Y-%m"), marche=q.etat == "marche")
    q = q.groupby(["parc", "id", "mois"]).agg(vues=("ecart", "size"), ecart=("ecart", "median"), marche=("marche", "all")).query("vues >= @PASSES and marche")
    model["seuil"] = float(q.ecart.quantile(1 - FALSE))
    model["mois_en_marche"] = len(q)
    model["par_parc"] = {k: round(float((g.ecart > model["seuil"]).mean()), 3) for k, g in q.groupby("parc")}
    MODEL.write_text(json.dumps(model, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(model["seuil"], len(q), model["par_parc"])


def juger():
    model, out, seen = json.loads(MODEL.read_text("utf-8")), {}, set()
    for lot in ("rodage", "jugement"):
        f = ROOT / "results" / f"sentinel_voisines_{lot}.csv"
        if f.exists():
            d = pd.read_csv(f, dtype={"id": str, "groupe": str})
            q = monthly(d).merge(d.drop_duplicates("id")[["id", "rotor"]], on="id")
            q = q[~q.id.isin(seen)]  # une voisine déjà vue au rodage n'est pas neuve
            seen |= set(d.id)
            out[lot] = {}
            for name, w in (("80_a_100_m", q.rotor.between(*SIZES)), ("autres_tailles", ~q.rotor.between(*SIZES))):
                r = {e: dict(mois=len(g), machines=g.id.nunique(), signales=int((g.ecart > model["seuil"]).sum())) for e, g in q[w].groupby("etat") if e != "autre"}
                out[lot][name] = r
    f = ROOT / "results" / "sentinel_voisines_pannes.csv"
    if f.exists():
        q = out["pannes"] = broken(pd.read_csv(f), model["seuil"])
        out["apres_coup"] = afterwards(pd.read_csv(f), model["seuil"])
        found = sum(x["mois_signales"] > 0 for x in q["longues_pannes"])
        out["critere_102"] = bool(q["mois_en_panne"] >= 8 and q["trouves"] >= 0.6 * q["mois_en_panne"])
        out["critere_103"] = bool(q["mois_sans_arret"] >= 200 and q["fausses"] <= 0.05 * q["mois_sans_arret"])
        out["critere_104"] = bool(len(q["longues_pannes"]) >= 4 and found >= 0.75 * len(q["longues_pannes"]))
    if "jugement" in out:
        q = out["jugement"]["80_a_100_m"]["normal"]
        out["critere_105"] = bool(q["mois"] >= 100 and q["signales"] <= 0.06 * q["mois"])
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "mesurer", "regler", "pannes", "juger"])
    ap.add_argument("--lot", choices=["rodage", "jugement"])
    ap.add_argument("--data", type=Path)
    ap.add_argument("--passe", type=Path)
    ap.add_argument("--arrets", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--part", default="0/1")
    o = ap.parse_args()
    if o.etape in ("lire", "mesurer", "pannes"):
        dict(lire=lire, mesurer=mesurer, pannes=pannes)[o.etape](o)
    else:
        dict(regler=regler, juger=juger)[o.etape]()
