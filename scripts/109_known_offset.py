"""Le calcul par la puissance retrouve-t-il un défaut imposé exprès ? Éolienne d'essai suisse OST (docs/protocole_solutions.md, essai 33)

    pip install pandas pyarrow
    python scripts/109_known_offset.py lire --data train.parquet --out DOSSIER   # 10 millions de secondes -> DOSSIER/ost.parquet, moyennes de 30 s
    python scripts/109_known_offset.py regler --out DOSSIER                      # période sans décalage seulement
    python scripts/109_known_offset.py juger --out DOSSIER                       # -> results/suisse_defaut_impose.json

Données : IET-OST, https://zenodo.org/records/17362783, CC BY 4.0. Une machine seule : pas de voisine, la puissance est comparée à la vitesse du vent lue sur la nacelle.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

RESULTS = Path(__file__).resolve().parents[1] / "results"
COLUMNS = ["datetime", "wind_speed", "power_output", "relative_wind_direction", "blade_pitch_deg", "turbine_status", "yaw_offset"]
WIND, WIDE, PITCH = (2.5, 5.0), 25, 14.3  # vent où la machine suit sa courbe (m/s) ; écart gardé autour de l'angle courant ; pales pas encore tournées
DRAWS = 300


def lire(data, out):
    d = pd.read_parquet(data, columns=COLUMNS)
    g = d.groupby(d.datetime.dt.floor("30s"))
    m = g.mean(numeric_only=True)
    m["n"], m["stable"] = g.size(), g.yaw_offset.min() == g.yaw_offset.max()
    m[(m.n >= 20) & m.stable].to_parquet(out / "ost.parquet")


def useful(m):
    m = m[m.turbine_status.between(9.99, 10.01) & m.wind_speed.between(*WIND) & (m.blade_pitch_deg < PITCH) & (m.power_output > 0.1)]
    mid = m.relative_wind_direction.median()
    return m[(m.relative_wind_direction - mid).abs() <= WIDE]


def defect(m):
    """(angle courant, angle de meilleure puissance, défaut) en degrés. ln P = palier de vent + parabole de l'angle."""
    a = m.relative_wind_direction.to_numpy()
    mean = a.mean()
    x, y = (a - mean) / 10, np.log(m.power_output.to_numpy())
    b = np.floor((m.wind_speed.to_numpy() - WIND[0]) / 0.1).astype(int)
    A = np.c_[x, x ** 2, (m.wind_speed.to_numpy() - WIND[0]) % 0.1]
    n = np.bincount(b)
    def inside(v):  # écart à la moyenne du palier de vent
        return v - (np.bincount(b, v) / np.maximum(n, 1))[b]
    c = np.linalg.lstsq(np.stack([inside(v) for v in A.T], 1), inside(y), rcond=None)[0]
    best = mean - 10 * c[0] / (2 * c[1])
    return mean, best, mean - best, c[1]


def spread(m, draws=DRAWS):
    """Tirage de journées entières."""
    days = [g for _, g in m.groupby(m.index.floor("D"))]
    rng = np.random.default_rng(33)
    r = np.array([defect(pd.concat([days[k] for k in rng.integers(len(days), size=len(days))])) for _ in range(draws)])
    return r, len(days)


def regler(out):
    m = useful(pd.read_parquet(out / "ost.parquet").query("yaw_offset == 0"))
    print(len(m), "moyennes", [round(float(v), 2) for v in defect(m)])
    for k, g in m.groupby(m.index.month):
        r, n = spread(g, 60)
        print(k, n, "jours", len(g), [round(float(v), 2) for v in defect(g)], "±", r.std(0).round(2)[:3])


def juger(out):
    m, R = useful_by_period(pd.read_parquet(out / "ost.parquet")), {}
    draws = {}
    for name, g in m.items():
        r, n = spread(g)
        draws[name] = r
        v = defect(g)
        R[name] = dict(jours=n, moyennes=len(g), angle_courant=round(float(v[0]), 2), meilleur_angle=round(float(v[1]), 2), defaut=round(float(v[2]), 2), defaut_95=[round(float(q), 2) for q in np.quantile(r[:, 2], (0.025, 0.975))])
    zero = R["0"]["defaut"]
    for name in ("4", "6", "0, seconde moitié"):
        ref = "0, première moitié" if "moitié" in name else "0"
        R[name]["change"] = round(R[name]["defaut"] - R[ref]["defaut"], 2)
        R[name]["change_95"] = [round(float(q), 2) for q in np.quantile(draws[name][:, 2] - draws[ref][:, 2], (0.025, 0.975))]
    four, six, rest = (R[k]["change"] for k in ("4", "6", "0, seconde moitié"))
    out_ = dict(defaut_sans_decalage=zero, periodes=R, critere_69=bool(four * six > 0 and abs(abs(four) - 4) <= 2 and abs(abs(six) - 6) <= 2), critere_70=bool(abs(rest) <= 2), critere_71=bool(abs(six) > abs(four)))
    (RESULTS / "suisse_defaut_impose.json").write_text(json.dumps(out_, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out_, ensure_ascii=False, indent=1))


def useful_by_period(m):
    p = {str(k): useful(m[m.yaw_offset == k]) for k in (0, 4, 6)}
    days = p["0"].index.floor("D")
    cut = days.unique()[len(days.unique()) // 2]
    return p | {"0, première moitié": p["0"][days < cut], "0, seconde moitié": p["0"][days >= cut]}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("etape", choices=["lire", "regler", "juger"])
    a.add_argument("--data", type=Path)
    a.add_argument("--out", type=Path, required=True)
    a = a.parse_args()
    lire(a.data, a.out) if a.etape == "lire" else regler(a.out) if a.etape == "regler" else juger(a.out)
