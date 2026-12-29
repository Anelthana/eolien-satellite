"""Une vraie machine mise de travers exprès au milieu de son parc : l'écart aux voisines donne-t-il son défaut, et « eolien offsets » la signalerait-il ? (docs/protocole_solutions.md, essai 35)

    pip install pandas
    python scripts/111_steered_machine.py --data SMARTEOLE-WFC-open-dataset    # -> results/smarteole_defaut_impose.json

Données : SMARTEOLE, https://zenodo.org/records/7342466, Etalab 2.0. Aucune image : on prend la vraie direction des sept nacelles, minute par minute, et on y ajoute les erreurs de lecture de l'outil mesurées face au laser.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff
from eolien.offsets import MAX_DEVIATION, judge

RESULTS = Path(__file__).resolve().parents[1] / "results"
SECTOR, RUNNING, STEERED = (200, 245), 100, 6  # vent des essais (degrés) ; puissance minimale (kW) ; machine tournée exprès
STRATA = {"2,5 à 7,5": (2.5, 7.5), "7,5 à 12,5": (7.5, 12.5), "plus de 12,5": (12.5, 25)}
BIG, DATES, TRIALS = 10, (10, 15, 20), 1000


def load(folder):
    c = pd.read_csv(folder / "SMARTEOLE_WakeSteering_ControlLog_1minData.csv", usecols=["time", "control_log_offset_avg", "control_log_offset_active_avg"])
    s = pd.read_csv(folder / "SMARTEOLE_WakeSteering_SCADA_1minData.csv")
    d = c.merge(s, on="time")
    N, P = (d[[f"{k}_{i}_avg" for i in range(1, 8)]].to_numpy(float) for k in ("nacelle_position", "active_power"))
    others = [i for i in range(7) if i != STEERED - 1]
    way = np.degrees(np.angle(np.exp(1j * np.radians(N[:, others])).sum(1))) % 360
    ok = (P.min(1) > RUNNING) & (way >= SECTOR[0]) & (way <= SECTOR[1])
    return N[ok], d.control_log_offset_avg.to_numpy()[ok], d.control_log_offset_active_avg.to_numpy()[ok], d.time.str[:10].to_numpy()[ok], d.wind_vane_6_avg.to_numpy()[ok]


def gaps(N):
    """Écart de chaque machine à la médiane des autres (minutes, machines)."""
    G = diff(N, N[:, :1])
    return np.stack([diff(G[:, i], np.median(np.delete(G, i, 1), 1)) for i in range(N.shape[1])], 1)


def trial(N, day, errors, dates, rng):
    """Un essai : ``dates`` jours différents, une minute chacun, lectures bruitées, verdict de l'outil. Renvoie les machines signalées."""
    k = [rng.choice(np.flatnonzero(day == u)) for u in rng.choice(np.unique(day), dates, replace=False)]
    g = gaps((N[k] + rng.choice(errors, (dates, N.shape[1]))) % 360)
    seen = {i + 1: [float(v) for v in g[:, i] if abs(v) <= MAX_DEVIATION] for i in range(N.shape[1])}
    return {r["id"] for r in judge(seen, {i: dates for i in seen})[0] if r["verdict"] == "écart persistant"}


def main(folder):
    N, asked, active, day, vane = load(folder)
    rest, mine = (np.abs(asked) < 0.01) & (active < 0.01), gaps(N)[:, STEERED - 1]
    table = {"0": dict(minutes=int(rest.sum()), jours=len(np.unique(day[rest])), ecart_voisines=round(float(mine[rest].mean()), 1), girouette=round(float(vane[rest].mean()), 1))}
    for name, (lo, hi) in STRATA.items():
        k = (asked >= lo) & (asked < hi) & (active > 0.99)
        table[name] = dict(minutes=int(k.sum()), jours=len(np.unique(day[k])), demande=round(float(asked[k].mean()), 1), ecart_voisines=round(float(mine[k].mean()), 1), change=round(float(mine[k].mean() - mine[rest].mean()), 1), girouette=round(float(vane[k].mean()), 1))
    k = rest | ((asked >= 2.5) & (active > 0.99))
    days, rng = [np.flatnonzero(k & (day == u)) for u in np.unique(day[k])], np.random.default_rng(35)
    def slope(i):
        return float(np.polyfit(asked[i], mine[i], 1)[0])
    boot = [slope(np.concatenate([days[j] for j in rng.integers(len(days), size=len(days))])) for _ in range(500)]
    e = pd.read_csv(RESULTS / "laser_points.csv")
    errors = e.ecart_complet[e.statut_complet == "ok"].dropna().to_numpy()
    side, big, tests = np.sign(slope(np.flatnonzero(k))), (asked >= BIG) & (active > 0.99), {}
    for n in DATES:
        a, b = ([trial(N[s], day[s], errors, n, rng) for _ in range(TRIALS)] for s in (big, rest))
        tests[str(n)] = dict(signalee_decalee=round(np.mean([STEERED in v for v in a]), 3), voisines_signalees_par_essai=round(np.mean([len(v - {STEERED}) for v in a]), 3), signalee_droite=round(np.mean([STEERED in v for v in b]), 3), voisines_signalees_parc_droit=round(np.mean([len(v - {STEERED}) for v in b]), 3))
    s = slope(np.flatnonzero(k))
    out = dict(par_decalage=table, pente=round(s, 2), pente_95=[round(float(v), 2) for v in np.quantile(boot, (0.025, 0.975))], sens=int(side), decalage_moyen_des_essais=round(float(asked[big].mean()), 1), jours_des_essais=[len(np.unique(day[big])), len(np.unique(day[rest]))],
               erreurs_de_lecture=dict(nombre=len(errors), mediane=round(float(np.median(np.abs(errors))), 1), plus_de_45=int((np.abs(errors) > 45).sum())), essais=tests,
               critere_76=bool(0.7 <= abs(s) <= 1.3), critere_77=bool(tests["15"]["signalee_decalee"] >= 0.8), critere_78=bool(tests["15"]["signalee_droite"] <= 0.05))
    (RESULTS / "smarteole_defaut_impose.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--data", type=Path, required=True)
    main(a.parse_args().data)
