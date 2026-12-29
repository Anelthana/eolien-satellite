"""Un parc chinois de 134 éoliennes, deux ans de capteurs publics : combien sont mal alignées ? (docs/protocole_solutions.md, essai 31)

    pip install pandas pyarrow
    python scripts/105_large_farm.py inventer                    # parc inventé, défauts connus -> results/grand_parc_simulation.json
    python scripts/105_large_farm.py juger --capteurs DOSSIER    # -> results/grand_parc_machines.csv et _bilan.json
    python scripts/105_large_farm.py trimestres --capteurs DOSSIER    # après coup -> results/grand_parc_trimestres.csv et .json

DOSSIER : ``complet.parquet`` et ``lieux.csv``, fichiers sdwpf_2001_2112_full.parquet et sdwpf_turb_location_elevation.csv de SDWPF (Zhou et al., Scientific Data, 2024, figshare 24798654).

Une machine produit le plus face au vent. On compare chaque machine à ses voisines, enregistrement par enregistrement : l'angle de girouette où elle produit le plus, moins celui où elle travaille en moyenne, est son défaut. Ni image, ni nord.
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
LOW, HIGH, VANE, STILL, PITCH = 150, 1200, 20, 5, 3  # kW ; angle de girouette ; virage permis d'un relevé à l'autre ; calage des pales, en degrés
NEAR, MATES, SECTOR, BLOCK, DRAWS = 1500, 8, 10, 7, 200  # voisines : mètres et nombre ; secteur de vent, en degrés ; blocs de tant de jours ; tirages
BIG, EACH, MANY = 4, 3, 10  # défaut retenu ; dans chaque année ; nombre de machines voulu


def cd(a, b):
    return (np.asarray(a) - np.asarray(b) + 180) % 360 - 180


def around(a, w=None):
    a = np.radians(a)
    return np.degrees(np.arctan2(np.nanmean(np.sin(a), axis=w), np.nanmean(np.cos(a), axis=w))) % 360


def mates(place):
    """Paires de voisines, chacune avec un numéro de moitié (0 ou 1) pour refaire le calcul avec d'autres voisines."""
    x, y = place.x.to_numpy(), place.y.to_numpy()
    far, out = np.hypot(x[:, None] - x, y[:, None] - y), {}
    for i in range(len(x)):
        for k, j in enumerate(np.argsort(far[i])[1:MATES + 1]):
            if far[i, j] <= NEAR:
                out.setdefault((min(i, j), max(i, j)), k % 2)
    return [(i, j, h) for (i, j), h in out.items()]


def farm_wind(Y):
    """Direction du parc à chaque instant : moyenne des nacelles, une fois retiré le décalage de chacune, recalculé chaque mois."""
    wind = around(Y, 1)
    month = np.arange(len(Y)) // 4320
    for _ in range(4):
        Z = np.full_like(Y, np.nan)
        for m in np.unique(month):
            k = month == m
            Z[k] = Y[k] - around(Y[k] - wind[k, None], 0)
        wind = around(Z, 1)
    return wind


def equations(P, V, wind, pairs):
    """Équations normales par bloc de jours : ln(P1/P2) selon les deux girouettes, niveau libre par paire et par secteur de vent."""
    n, blocks = P.shape[1], np.arange(len(P)) // (144 * BLOCK)
    H, R = np.zeros((blocks[-1] + 1, n + 1, n + 1)), np.zeros((blocks[-1] + 1, n + 1))
    sector, L = (np.nan_to_num(wind) // SECTOR).astype(int), np.log(P)
    count = np.zeros(n, int)
    for i, j, _ in pairs:
        k = np.flatnonzero(np.isfinite(L[:, i] + L[:, j] + V[:, i] + V[:, j] + wind))
        if len(k) < 500:
            continue
        a, b, g = V[k, i], V[k, j], sector[k]
        X = np.c_[a, -b, b ** 2 - a ** 2, L[k, i] - L[k, j]]
        size = np.maximum(np.bincount(g), 1)
        X -= np.stack([np.bincount(g, c) / size for c in X.T], 1)[g]
        X = X[(np.abs(X[:, 3]) < 0.7)]  # une des deux machines bridée ou à l'arrêt
        z = blocks[k][(np.abs((L[k, i] - L[k, j]) - (np.bincount(g, L[k, i] - L[k, j]) / size)[g]) < 0.7)]
        at = np.array([i, j, n])
        for p in range(3):
            np.add.at(R[:, at[p]], z, X[:, p] * X[:, 3])
            for q in range(3):
                np.add.at(H[:, at[p], at[q]], z, X[:, p] * X[:, q])
        count[[i, j]] += len(X)
    return H, R, count


def solve(H, R, average):
    ok = np.diag(H)[:-1] > 0
    k = np.r_[np.flatnonzero(ok), len(ok)]
    b, out = np.linalg.solve(H[np.ix_(k, k)], R[k]), np.full(len(ok), np.nan)
    out[ok] = b[:-1] / (2 * b[-1])
    return out - average, b[-1]


def defects(P, V, wind, pairs, times=DRAWS):
    H, R, count = equations(P, V, wind, pairs)
    average, rng = np.nanmean(np.where(np.isfinite(P), V, np.nan), 0), np.random.default_rng(31)
    best, curve = solve(H.sum(0), R.sum(0), average)
    draws = []
    for _ in range(times):
        w = np.bincount(rng.integers(len(H), size=len(H)), minlength=len(H)).astype(float)
        draws.append(solve(np.tensordot(w, H, 1), np.tensordot(w, R, 1), average)[0])
    low, high = np.nanquantile(draws, (0.025, 0.975), axis=0)
    return pd.DataFrame(dict(defaut=best, bas_95=low, haut_95=high, girouette_moyenne=average, comparaisons=count)).round(2), round(float(curve * (180 / np.pi) ** 2), 2)


def follow(Y, V):
    """De combien la nacelle tourne ensuite pour 1° lu à la girouette. Positif : une girouette positive veut dire que le vent vient de la droite. Proche de 1 : la girouette dit vrai."""
    turn = cd(np.roll(Y, -1, 0), Y)[:-1]
    out = []
    for a, v in zip(turn.T, V[:-1].T, strict=True):
        k = (np.abs(a) > 3) & (np.abs(a) < 40) & (np.abs(v) < 40)
        if k.sum() > 200:
            out.append(np.polyfit(v[k], a[k], 1)[0])
    return round(float(np.median(out)), 2) if out else float("nan")


def keep(P, V, Y):
    turned = np.maximum(np.abs(cd(np.roll(Y, 1, 0), Y)), np.abs(cd(np.roll(Y, -1, 0), Y)))
    good = (P >= LOW) & (P <= HIGH) & (np.abs(V) <= VANE) & (turned <= STILL)
    return np.where(good, P, np.nan), np.where(good, V, np.nan)


def judge(P, V, Y, year, place):
    """P, V, Y : un relevé par ligne, une machine par colonne. ``year`` : l'année de chaque ligne."""
    wind, pairs, slope = farm_wind(Y), mates(place), follow(Y, V)
    P, V = keep(P, V, Y)
    years = sorted(np.unique(year))
    t, curve = defects(P, V, wind, pairs)
    t.insert(0, "machine", place.TurbID.to_numpy())
    for y in years:
        q, _ = defects(P[year == y], V[year == y], wind[year == y], pairs)
        t[[f"defaut_{y}", f"bas_{y}", f"haut_{y}"]] = q[["defaut", "bas_95", "haut_95"]]
    for h in (0, 1):
        t[f"moitie_{h}"] = defects(P, V, wind, [q for q in pairs if q[2] == h])[0].defaut
    if slope < 0:  # convention inverse : on veut + = la machine regarde à droite du vent
        c = [c for c in t if c.startswith(("defaut", "moitie", "girouette"))]
        t[c] = -t[c]
        for y in ("95", *years):
            t[f"bas_{y}"], t[f"haut_{y}"] = -t[f"haut_{y}"], -t[f"bas_{y}"]
    return t, report(t, years, curve, slope)


def chosen(t, years):
    s = np.sign(t.defaut)
    ok = t.defaut.abs() >= BIG
    for y in years:
        ok &= (s * t[f"defaut_{y}"] >= EACH) & ((t[f"bas_{y}"] > 0) | (t[f"haut_{y}"] < 0))
    return ok


def report(t, years, curve, slope):
    a, b = (t[f"defaut_{y}"] for y in years)
    k, rng = a.notna() & b.notna(), np.random.default_rng(3)
    same = dict(machines=int(k.sum()), correlation=round(float(np.corrcoef(a[k], b[k])[0, 1]), 2), ecart_median=round(float((a - b)[k].abs().median()), 1))
    ok, luck = chosen(t, years), []
    for _ in range(500):  # hasard : les machines de la seconde année sont mélangées
        q, o = t.copy(), rng.permutation(len(t))
        for c in (f"defaut_{years[1]}", f"bas_{years[1]}", f"haut_{years[1]}"):
            q[c] = t[c].to_numpy()[o]
        q["defaut"] = (q[f"defaut_{years[0]}"] + q[f"defaut_{years[1]}"]) / 2
        luck.append(int(chosen(q, years).sum()))
    s = np.sign(t.defaut[ok])
    halves = float(((s * t.moitie_0[ok] >= EACH) & (s * t.moitie_1[ok] >= EACH)).mean()) if ok.any() else 0.0
    share = {str(h): round(float((t.defaut.abs() >= h).mean()), 3) for h in (2, 3, 4, 5, 8, 10)}
    return dict(machines=len(t), courbure=curve, girouette_pente=slope, mediane_du_parc=round(float(t.defaut.median()), 1), ecart_type=round(float(t.defaut.std()), 1), parts=share, deux_annees=same,
                retenues=[int(m) for m in t.machine[ok]], hasard=round(float(np.mean(luck)), 2), deux_moities=round(halves, 2),
                criteres={"62": bool(same["correlation"] >= 0.7 and same["ecart_median"] <= 1.5), "63": bool(ok.sum() - np.mean(luck) >= MANY), "64": bool(ok.any() and halves >= 0.8)})


def inventer():
    """Parc inventé : 40 machines, vent commun, sillages oubliés, girouettes bruitées, douze défauts de 3 à 12°."""
    rng, n, T = np.random.default_rng(5), 40, 52560
    place = pd.DataFrame(dict(TurbID=range(1, n + 1), x=(np.arange(n) % 8) * 500.0, y=(np.arange(n) // 8) * 600.0))
    true = np.zeros(n)
    true[:12] = [12, -10, 8, -8, 6, -6, 5, -5, 4, -4, 3, -3]
    wind = np.cumsum(rng.normal(0, 3, T)) % 360
    speed = 7 + 2.5 * np.sin(np.cumsum(rng.normal(0, 0.03, T)))
    turn = rng.normal(0, 5, (T, n))  # écart du moment entre nacelle et vent
    P = 1.6 * speed[:, None] ** 3 * np.exp(rng.normal(0, 0.12, (T, n))) * np.cos(np.radians(turn + true)) ** 2 * (1 + rng.normal(0, 0.03, n))
    V, Y = -turn + rng.normal(0, 1, (T, n)), (wind[:, None] + rng.uniform(0, 360, n) + true + np.round(turn / 50)) % 360
    t, r = judge(P, V, Y, np.repeat([2020, 2021], T // 2), place)
    # + = la machine regarde à droite du vent, comme ``true``
    r = dict(vrais_defauts=true[:12].tolist(), trouves=t.defaut[:12].round(1).tolist(), erreur_mediane=round(float((t.defaut * (1 if np.corrcoef(t.defaut, true)[0, 1] > 0 else -1) - true).abs().median()), 2), sens=round(float(np.corrcoef(t.defaut, true)[0, 1]), 2), droites_retenues=int(sum(m > 12 for m in r["retenues"])), **{k: r[k] for k in ("retenues", "hasard", "deux_annees", "courbure", "criteres")})
    (RESULTS / "grand_parc_simulation.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))


def steady(t):
    """Machines au moins à ``EACH`` degrés du même côté à chaque trimestre depuis juillet 2020."""
    q = t[[c for c in t if c >= "2020Q3"]].to_numpy()
    return (np.abs(q) >= EACH).all(1) & (np.abs(np.sign(q).sum(1)) == q.shape[1])


def lasting(t, curves):
    late, rng = [c for c in t if c >= "2020Q3"], np.random.default_rng(3)
    luck = [int(steady(pd.DataFrame({c: rng.permutation(t[c].to_numpy()) for c in late})).sum()) for _ in range(2000)]
    follows = {f"{a} et {b}": round(float(t[a].corr(t[b])), 2) for a, b in itertools.pairwise(t.columns)}
    return dict(courbure=curves, correlation_d_un_trimestre_au_suivant=follows, stables=[int(m) for m in t.index[steady(t)]], hasard=round(float(np.mean(luck)), 2))


def trimestres(folder):
    """Après coup : le défaut de chaque machine, trimestre par trimestre."""
    place, when, P, V, Y = read(folder)
    wind, pairs, when = farm_wind(Y), mates(place), when.to_period("Q").astype(str).to_numpy()
    P, V = keep(P, V, Y)
    done = {q: defects(P[when == q], V[when == q], wind[when == q], pairs, 2) for q in np.unique(when)}
    t = pd.DataFrame({q: d.defaut.to_numpy() for q, (d, _) in done.items()}, index=pd.Index(place.TurbID, name="machine"))
    t.to_csv(RESULTS / "grand_parc_trimestres.csv")
    r = lasting(t, {q: c for q, (_, c) in done.items()})
    (RESULTS / "grand_parc_trimestres.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False), t[steady(t)].to_string(), sep="\n")


def read(folder):
    place = pd.read_csv(folder / "lieux.csv")
    d = pd.read_parquet(folder / "complet.parquet", columns=["TurbID", "Tmstamp", "Wdir", "Ndir", "Pab1", "Patv"])
    d = d[(d.Pab1 <= PITCH) & (d.Ndir.abs() <= 720) & (d.Wdir.abs() <= 180)]
    when = pd.DatetimeIndex(np.sort(d.Tmstamp.unique()))  # une partie de 2020 est relevée toutes les 30 minutes
    d = d.drop_duplicates(["TurbID", "Tmstamp"])
    when = when[when.year < 2022]
    P, V, Y = (d.pivot(index="Tmstamp", columns="TurbID", values=c).reindex(index=when, columns=place.TurbID).to_numpy() for c in ("Patv", "Wdir", "Ndir"))
    return place, when, P, V, Y % 360


def juger(folder):
    place, when, P, V, Y = read(folder)
    t, r = judge(P, V, Y, when.year.to_numpy(), place)
    t.to_csv(RESULTS / "grand_parc_machines.csv", index=False)
    (RESULTS / "grand_parc_bilan.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["inventer", "juger", "trimestres"])
    ap.add_argument("--capteurs", type=Path)
    a = ap.parse_args()
    inventer() if a.etape == "inventer" else dict(juger=juger, trimestres=trimestres)[a.etape](a.capteurs)
