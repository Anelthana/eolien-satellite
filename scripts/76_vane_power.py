"""Les machines de La Haute Borne étaient-elles mal alignées ? La puissance selon l'angle de la girouette, sans image et sans nord (règle : docs/protocole_solutions.md, essai 13).

    python scripts/76_vane_power.py --scada scada.parquet     # table faite par scripts/33_north_by_wakes.py --build -> results/haute_borne_girouettes.json

Une machine produit le plus face au vent. Si son maximum de puissance ne tombe pas à l'angle moyen de sa girouette, elle regarde à côté du vent.
Le vent s'élimine en comparant les machines deux à deux, au même moment.
"""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "results/haute_borne_girouettes.json"
PERIODS = {"2014": ("2014-06-09", "2014-10-31"), "2016-2017": ("2015-12-10", "2018-01-12")}  # celles du critère 22
MORE = {"2013": ("2013-01-01", "2013-12-31"), "début 2014": ("2014-01-01", "2014-04-20"), "2015": ("2015-07-15", "2015-11-20"), "2016": ("2015-12-10", "2016-12-31"), "2017": ("2017-01-01", "2018-01-12")}  # pour information
RULE = dict(low=150, high=1500, vane=20.0, still=2.0, loss=0.01, bin=5)  # puissances (kW), girouette et rotation au plus (°), perte de sillage au plus, secteur (°)
OTHERS = (dict(low=300), dict(high=900), dict(low=600), dict(vane=12.0), dict(vane=30.0), dict(still=10.0), dict(loss=0.003), dict(bin=10), dict(bin=3))  # après coup : le résultat en dépend-il ?
HALVES = {"avant septembre 2014": ("2013-01-01", "2014-08-31"), "depuis le 15 novembre 2014": ("2014-11-15", "2018-01-12")}
DRAWS = 400


def wakes():
    spec = importlib.util.spec_from_file_location("sillages", HERE / "33_north_by_wakes.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pairs(d, wake, north, rule):
    """Une ligne par paire et par enregistrement : jour, paire et secteur, ln(P1/P2), girouettes."""
    ids = list(wake.POS)
    d = d[d.P_avg.between(rule["low"], rule["high"]) & (d.Va_avg.abs() <= rule["vane"]) & (((d.Ya_max - d.Ya_min) % 360) <= rule["still"])]
    P, V, Y = (d.pivot(index="t", columns="Wind_turbine_name", values=c) for c in ("P_avg", "Va_avg", "Ya_avg"))
    true = pd.concat([Y[i] - north[i] for i in ids], axis=1)
    wind = np.degrees(np.arctan2(np.sin(np.radians(true)).mean(axis=1), np.cos(np.radians(true)).mean(axis=1))) % 360  # vent du parc, calé par les sillages
    loss = {i: np.interp(wind, wake.FINE, -wake.MODEL[i], period=360) for i in ids}
    out = []
    for n, (i, j) in enumerate(itertools.combinations(ids, 2)):
        k = (P[i].notna() & P[j].notna()).to_numpy() & (loss[i] < rule["loss"]) & (loss[j] < rule["loss"])
        g = pd.DataFrame(dict(jour=P.index[k].normalize(), groupe=n * 1000 + (wind[k] // rule["bin"]).astype(int), y=np.log(P[i][k] / P[j][k])))
        for m, q in enumerate(ids):
            sign = 1 if q == i else -1 if q == j else 0
            g[f"g{m}"], g[f"c{m}"] = (sign * V[q][k], sign * V[q][k] ** 2) if sign else (0.0, 0.0)
        out.append(g)
    return pd.concat(out, ignore_index=True), {i: float(V[i].mean()) for i in ids}, {i: int(V[i].notna().sum()) for i in ids}


def fit(day, y, A, group, weight):
    """Angle de girouette du maximum de puissance, par machine, et courbure commune. ``weight`` : nombre de fois que chaque jour est tiré."""
    w = weight[day]
    size = np.bincount(group, w)
    size[size == 0] = 1
    X = np.c_[A, y]
    X = X - np.stack([np.bincount(group, w * c) / size for c in X.T], 1)[group]  # niveau libre par paire et par secteur
    H = (X[:, :-1] * w[:, None]).T @ X[:, :-1]
    b = np.linalg.solve(H, (X[:, :-1] * w[:, None]).T @ X[:, -1])
    return b[:4] / (2 * b[4]), b[4]


def misaligned(scada, start, end, wake, north, rule=RULE, times=DRAWS):
    d = scada[scada.t.between(start, pd.Timestamp(end) + pd.Timedelta("1D"))]
    t, mean, count = pairs(d, wake, north, rule)
    day, group = np.unique(t.jour, return_inverse=True)[1], np.unique(t.groupe, return_inverse=True)[1]
    A = np.c_[t[[f"g{m}" for m in range(4)]].to_numpy(), -t[[f"c{m}" for m in range(4)]].sum(axis=1).to_numpy()]
    y, rng, days = t.y.to_numpy(), np.random.default_rng(0), day.max() + 1
    ids, average = list(wake.POS), np.array(list(mean.values()))
    best, k = fit(day, y, A, group, np.ones(days))
    own = best - average
    draws = np.array([fit(day, y, A, group, np.bincount(rng.integers(days, size=days), minlength=days).astype(float))[0] - average for _ in range(times)])
    return dict(debut=start, fin=end, jours=int(days), comparaisons=len(t), courbure=round(float(k * (180 / np.pi) ** 2), 2), moyenne=round(float(own.mean()), 1), intervalle_95=[round(float(v), 1) for v in np.quantile(draws.mean(1), (0.025, 0.975))],
                machines={i: dict(defaut=round(float(own[m]), 1), intervalle_95=[round(float(v), 1) for v in np.quantile(draws[:, m], (0.025, 0.975))], girouette_moyenne=round(float(average[m]), 1), maximum=round(float(best[m]), 1),
                                  enregistrements=count[i]) for m, i in enumerate(ids)}), draws.mean(1)


def main(path):
    wake = wakes()
    scada = pd.read_parquet(path)
    published = json.loads((HERE.parent / "results/scada_haute_borne_nord.json").read_text()) + json.loads((HERE.parent / "results/pleiades_haute_borne_nord.json").read_text())

    def north(start):  # calage publié de la période qui contient ce début, ou le plus proche
        of = {}
        for i in wake.POS:
            rows = [r for r in published if r["turbine"] == i and r["scene"] != "avant l'arrêt"]
            of[i] = min(rows, key=lambda r: (not r["debut"] <= start <= r["fin"], abs((pd.Timestamp(r["debut"]) - pd.Timestamp(start)).days)))["decalage"]
        return of
    out, draws = {}, {}
    for name, (start, end) in (PERIODS | MORE).items():
        out[name], draws[name] = misaligned(scada, start, end, wake, north(start))
        print(name, json.dumps(out[name], ensure_ascii=False))
    a, b = out["2014"], out["2016-2017"]
    change = draws["2016-2017"] - draws["2014"]
    span = [round(float(v), 1) for v in np.quantile(change, (0.025, 0.975))]
    out["critere_22"] = dict(a=bool(a["intervalle_95"][1] < 0 and -15 <= a["moyenne"] <= -3), changement=round(b["moyenne"] - a["moyenne"], 1), changement_95=span, b=bool(abs(a["moyenne"]) - abs(b["moyenne"]) >= 3 and span[0] * span[1] > 0))
    short = ("comparaisons", "moyenne", "intervalle_95")
    out["reglages_essayes"] = [dict(reglage=other, **{name: {k: r[k] for k in short} for name, dates in HALVES.items() for r in [misaligned(scada, *dates, wake, north(dates[0]), RULE | other, 100)[0]]}) for other in ({}, *OTHERS)]
    out["par_deux_mois"] = {}
    for a in pd.date_range("2013-01-01", "2017-03-01", freq="2MS"):
        start, end = str(a)[:10], str(a + pd.DateOffset(months=2) - pd.Timedelta("1D"))[:10]
        try:
            r = misaligned(scada, start, end, wake, north(start), RULE, 100)[0]
        except KeyError:  # une machine à l'arrêt pendant ces deux mois
            continue
        out["par_deux_mois"][start[:7]] = {k: r[k] for k in short} | dict(machines={i: v["defaut"] for i, v in r["machines"].items()})
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out["critere_22"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scada", required=True)
    main(ap.parse_args().scada)
