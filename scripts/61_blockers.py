"""Ce qui bloque, en chiffres (docs/blocages.md). Depuis les lectures et les mesures publiées, sans image et sans ouvrir la réserve.

    python scripts/61_blockers.py --out results/blocages.json

  ecart_naturel  machines voisines mesurées au laser au même moment : de combien diffèrent-elles, sans que l'outil y soit pour rien ?
  en_marche      lectures françaises par bon vent : ce qui change d'une date à l'autre, ce qui se répète, et ce que vaut le vent d'ERA5
  dates          dates nécessaires pour voir un défaut d'alignement, et dates offertes par les images gratuites déjà recensées
  refus          lectures refusées par la version livrée, jugées par le laser
  images_1m50    même liste de positions, années d'image différentes : une machine « absente » est-elle ratée, ou pas encore construite ?
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from eolien.fusion import diff
from eolien.offsets import MAX_DEVIATION, MIN_SUPPORT, dates_needed, scatter

ROOT = Path(__file__).resolve().parents[1]
RADIUS, APART, MINUTES, NEIGHBOURS = 3000, 60, 10, 3  # voisines : de 60 m à 3 km, à 10 minutes au plus, au moins trois
DRAWS = 2000


def centre(v):
    """Direction d'un groupe : celle de ses membres qui s'écarte le moins des autres. Une machine arrêtée ne la déplace pas."""
    v = np.asarray(v, float)
    return v[np.abs(diff(v[:, None], v)).sum(1).argmin()]


def gap(own, others):
    """Écart d'une machine à ses voisines ; rien si elles sont trop peu ou ne sont pas d'accord entre elles (mêmes seuils que ``eolien offsets``)."""
    if len(others) < NEIGHBOURS:
        return np.nan
    c = centre(others)
    return float(diff(own, c)) if np.mean(np.abs(diff(others, c)) <= MAX_DEVIATION) >= MIN_SUPPORT else np.nan


def spread(e):
    """Au-delà de 45°, la machine est arrêtée ou mal lue : comptée à part."""
    e = np.abs(np.asarray(e, float))
    k = e <= MAX_DEVIATION
    return dict(machines=len(e), plus_de_45_deg=int((~k).sum()), ecart_type=round(float(np.sqrt(np.mean(e[k] ** 2))), 1), mediane=round(float(np.median(e[k])), 1))


def laser():
    """Une orientation vraie par machine et par jour, avec la lecture de la version livrée quand elle est acceptée."""
    vraies = pd.read_csv(ROOT / "data/laser_points_orientations.csv")
    parts = [vraies[vraies.ecart_passages <= 10].assign(heure=vraies.vol_utc)]
    for name, version in (("laser_points", "complet"), ("laser_japon", "complet"), ("libre_laser_estonie", "v150_complet")):
        d = pd.read_csv(ROOT / f"results/{name}.csv")
        parts.append(d.assign(heure=d.photo_utc, lu=d[f"lu_{version}"].where(d[f"statut_{version}"] == "ok")))
    D = pd.concat([p.reindex(columns=["machine", "lon", "lat", "jour", "heure", "laser", "etalement", "lu"]) for p in parts], ignore_index=True)
    D = D[(D.etalement.fillna(0) <= 10) & D.laser.notna()]
    return D.sort_values("lu").drop_duplicates(["machine", "jour"]).reset_index(drop=True)  # la ligne qui porte une lecture passe devant


def ecart_naturel():
    D = laser()
    lat = np.radians(D.lat.to_numpy())
    X = 6371000 * np.c_[np.radians(D.lon.to_numpy()) * np.cos(lat), lat]
    day, hour, true, read = D.jour.to_numpy(), D.heure.to_numpy(float), D.laser.to_numpy(float), D.lu.to_numpy(float)
    rows = []
    for i, near in enumerate(cKDTree(X).query_ball_point(X, RADIUS)):
        n = np.array(near)
        n = n[(day[n] == day[i]) & (np.abs(hour[n] - hour[i]) <= MINUTES / 60) & (np.linalg.norm(X[n] - X[i], axis=1) > APART)]
        seen = n[~np.isnan(read[n])]
        rows.append((gap(true[i], true[n]), gap(read[i], read[seen]) if not np.isnan(read[i]) else np.nan))
    e, tool = np.transpose(rows)
    both = ~np.isnan(e) & ~np.isnan(tool)
    parfaite, outil = spread(e[both]), spread(tool[both])
    return dict(au_laser=spread(e[~np.isnan(e)]), memes_machines=dict(au_laser=parfaite, par_l_outil=outil),
                dates_pour_voir_5_deg=dict(lecture_parfaite=dates_needed(5, parfaite["ecart_type"]), outil=dates_needed(5, outil["ecart_type"])))


def en_marche():
    """Lectures de la 1.3.0, images SPOT de 1,5 m, vent d'au moins 5,5 m/s (docs/protocole_vent.md)."""
    D = pd.read_csv(ROOT / "results/vent_lectures.csv").query("rc3_ok")
    E, farms = [], []
    for _, g in D.groupby("scn"):
        a = g.rc3_lu.to_numpy(float)
        E += [(m, v, gap(a[i], np.delete(a, i))) for i, (m, v) in enumerate(zip(g.id, g.v))]
        if len(g) > NEIGHBOURS:
            farms.append(abs(float(diff(centre(a), g.vent.iloc[0]))))
    E = pd.DataFrame(E, columns=["machine", "vent", "ecart"]).dropna()
    K = E[E.ecart.abs() <= MAX_DEVIATION]
    seen = [g.to_numpy() for _, g in K.groupby("machine").ecart if len(g) > 1]
    pairs = np.array([len(v) * (len(v) - 1) / 2 for v in seen])
    products = np.array([(v.sum() ** 2 - (v ** 2).sum()) / 2 for v in seen])  # somme des produits de deux dates de la même machine
    drawn = np.random.default_rng(0).multinomial(len(seen), np.full(len(seen), 1 / len(seen)), DRAWS)
    root = lambda x: round(float(np.sign(x) * np.sqrt(abs(x))), 1)  # noqa: E731
    speed = {f"{a} à {b} m/s" if b else f"{a} m/s et plus": spread(K.ecart[(K.vent >= a) & (K.vent < (b or np.inf))]) for a, b in ((5.5, 7), (7, 9), (9, None))}
    return dict(ecart_au_parc=spread(E.ecart), selon_le_vent=speed, machines_revues=len(seen), d_une_date_a_l_autre=round(float(scatter(seen)), 1),
                part_qui_se_repete=root(products.sum() / pairs.sum()), intervalle_95=[root(x) for x in np.quantile(drawn @ products / (drawn @ pairs), [0.025, 0.975])],
                parc_contre_era5=dict(parcs_dates=len(farms), mediane=round(float(np.median(farms)), 1), neuf_sur_dix=round(float(np.quantile(farms, 0.9)), 1)))


def dates(sigma):
    """Pour chaque lot d'images gratuites : jours différents par machine."""
    lots = dict(satellite_fin=("data/satellite_vues.csv", "machine", lambda d: d.date.str[:10]), archive_mondiale=("results/monde_lectures.csv", "id", lambda d: d.timestamp.str[:10]),
                spot_france=("data/spot_dates.csv", "id", lambda d: d.utc.str[:10]), satellogic_1m=("results/satellogic_vues.csv", "id", lambda d: d.jour))
    enough, offered = dates_needed(5, sigma), {}
    for name, (f, key, day) in lots.items():
        d = pd.read_csv(ROOT / f)
        n = day(d).groupby(d[key]).nunique()
        offered[name] = dict(machines=len(n), mediane=int(n.median()), maximum=int(n.max()), machines_avec_assez_de_dates=int((n >= enough).sum()))
    return dict(necessaires={f"{o} deg": dict(une_machine=dates_needed(o, sigma), parc_de_50=dates_needed(o, sigma, 50)) for o in (5, 10)}, offertes=offered)


def refus():
    files = dict(estonie=("libre_laser_estonie", "v150_complet"), californie=("libre_laser_us", "v150_complet"), cinquieme_essai=("laser_points", "complet"))
    D = pd.concat([pd.read_csv(ROOT / f"results/{f}.csv").rename(columns={f"{c}_{v}": c for c in ("statut", "lu", "ecart")})[["rayon", "statut", "lu", "ecart"]].assign(essai=k)
                   for k, (f, v) in files.items()], ignore_index=True)

    def one(d):
        r = d[d.statut != "ok"]
        e = r.ecart.abs()
        return dict(machines=len(d), refusees=len(r), sans_lecture=int(r.lu.isna().sum()), justes_a_10_deg=int((e <= 10).sum()), fausses_de_plus_de_30_deg=int((e > 30).sum()))

    return dict(ensemble=one(D), pales_de_moins_de_15_m=one(D[D.rayon < 15]), autres=one(D[D.rayon >= 15]), **{k: one(g) for k, g in D.groupby("essai")})


def images_1m50():
    """Lectures de la 1.2.0 sur 1 004 positions tirées d'une liste récente, puis suite des dates pour une machine déjà lue (1.3.0)."""
    D = pd.read_csv(ROOT / "results/images_reelles_test2_lectures.csv")
    years = {f"{a}-{b}": D[D.annee.between(a, b)] for a, b in ((2014, 2016), (2017, 2019), (2020, 2022), (2023, 2025))}
    S = pd.read_csv(ROOT / "results/vent_lectures.csv").sort_values("utc")
    first = S[S.rc3_ok].groupby("id").utc.min()
    again = S[S.utc > S.id.map(first)]
    return dict(par_annee={k: dict(positions=len(g), acceptees=round(float(g.acc_candidat.mean()), 2), absentes=round(float((g.pres_candidat < 0.2).mean()), 2)) for k, g in years.items()},
                machine_deja_lue=dict(positions=len(again), acceptees=round(float(again.rc3_ok.mean()), 2), absentes=round(float((again.rc3_statut == "no_turbine").mean()), 2)))


def bilan():
    marche = en_marche()
    return dict(ecart_naturel=ecart_naturel(), en_marche=marche, dates=dates(marche["d_une_date_a_l_autre"]), refus=refus(), images_1m50=images_1m50())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "results/blocages.json")
    a = ap.parse_args()
    text = json.dumps(bilan(), ensure_ascii=False, indent=1)
    a.out.write_text(text + "\n")
    print(text)
