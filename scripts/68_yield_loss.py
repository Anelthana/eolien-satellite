"""Ce que coûte un défaut d'alignement sur une année, d'après des lois publiées (docs/solutions.md, point 1). Estimation, pas une mesure.

    python scripts/68_yield_loss.py   # -> results/perte_annuelle.json

Éolienne type : 100 m de diamètre, 3 MW, puissance proportionnelle au cube du vent jusqu'à la puissance nominale. Vent : loi de Weibull de forme 2.
Un défaut de γ degrés multiplie la puissance disponible par cos(γ)^p. Exposants relevés par Tamaro et al., Wind Energ. Sci. 9, 1547-1575, 2024 (https://doi.org/10.5194/wes-9-1547-2024) :
de 1,3 à 5,1 selon les études, le plus souvent de 1,4 à 3. Au-delà du vent nominal, la machine compense et ne perd rien : la perte annuelle est donc plus petite que la perte de puissance.
"""
import json
from pathlib import Path

import numpy as np

REPORT = Path(__file__).resolve().parents[1] / "results" / "perte_annuelle.json"
AREA, RATED, CP, RHO = np.pi * 50**2, 3e6, 0.44, 1.225  # m², W, rendement du rotor, kg/m³
TURBULENCE = 0.12  # le vent varie pendant les dix minutes d'une mesure : la courbe de puissance s'arrondit
V = np.arange(0.05, 40, 0.1)


def power(factor=1.0):
    """Puissance moyenne (W) pour chaque vent de ``V``, quand le défaut multiplie la puissance disponible par ``factor``."""
    raw = np.minimum(0.5 * RHO * AREA * CP * V**3 * factor, RATED) * ((V >= 3) & (V <= 25))
    near = np.exp(-0.5 * ((V[None] - V[:, None]) / (TURBULENCE * V[:, None])) ** 2)
    return near @ raw / near.sum(1)


def year(mean, factor=1.0):
    """Production d'une année (MWh) pour un vent moyen à hauteur de moyeu."""
    c = mean / 0.8862  # Weibull de forme 2
    p = 2 * V / c**2 * np.exp(-((V / c) ** 2))
    return float((power(factor) * p).sum() / p.sum() * 8766 / 1e6)


def bilan():
    out = {}
    for mean in (6, 7, 8):
        full = year(mean)
        out[f"vent moyen {mean} m/s"] = dict(production_mwh=round(full, -1), perte={
            f"{g}°": {f"p = {p}": dict(puissance=round(100 * (1 - np.cos(np.radians(g)) ** p), 1), annee=round(100 * (1 - year(mean, np.cos(np.radians(g)) ** p) / full), 1), mwh=round(full - year(mean, np.cos(np.radians(g)) ** p))) for p in (1.4, 2, 3)}
            for g in (5, 10, 15, 20)})
    return out


if __name__ == "__main__":
    B = bilan()
    REPORT.write_text(json.dumps(B, indent=1, ensure_ascii=False) + "\n")
    for k, v in B.items():
        print(k, v["production_mwh"], "MWh par an")
        for g, q in v["perte"].items():
            print("  ", g, {p: tuple(x.values()) for p, x in q.items()})
