"""Le défaut de Penmanshiel, année par année, face au parc témoin (docs/solutions.md). Fait depuis results/britanniques_annees.csv.

    pip install pandas matplotlib
    python scripts/103_penmanshiel_figure.py    # -> docs/penmanshiel_defaut.png

Capteurs : Penmanshiel et Kelmarsh, Cubico Sustainable Investments, CC BY 4.0.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE, INK, SOFT, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e1e0d9"


def main():
    t = pd.read_csv(ROOT / "results/britanniques_annees.csv")
    t = t[t.groupby(["parc", "annee"]).turbine.transform("size") >= 5]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
    fig, ax = plt.subplots(figsize=(11, 6), dpi=160)
    ax.axhline(0, color=SOFT, lw=1.2, zorder=1)
    for park, color, side, word in (("Kelmarsh", BLUE, -0.12, "Kelmarsh, parc témoin (6 machines)"), ("Penmanshiel", ORANGE, 0.12, "Penmanshiel (14 machines)")):
        g = t[t.parc == park]
        shift = g.groupby("annee").cumcount() / 14 * 0.12 - 0.06
        ax.plot(g.annee + side + shift, g.defaut, "o", color=color, ms=4.5, alpha=0.35, mew=0, zorder=2)
        m = g.groupby("annee").defaut.median()
        full = g.groupby("annee").size() >= 6
        ax.plot(m.index[~full] + side, m[~full], "o", color="white", ms=10, mec=color, mew=2, zorder=3)  # trop peu de machines : pas reliée
        m = m[full]
        ax.plot(m.index + side, m, "-o", color=color, lw=2, ms=10, mec="white", mew=1.5, zorder=3)
        ax.text(2016.55, 3.4 if park == "Kelmarsh" else -7.0, word, color=INK, fontsize=12.5, weight="bold", va="center")
        ax.plot([2016.42], [3.4 if park == "Kelmarsh" else -7.0], "o", color=color, ms=10)
    ax.set_xticks(sorted(t.annee.unique()))
    ax.set_xlim(2015.6, t.annee.max() + 0.5)
    ax.set_ylim(-8.2, 4)
    ticks = np.arange(-6, 3, 2)
    ax.set_yticks(ticks, ["0" if v == 0 else f"{v:+d}°".replace("-", "−") for v in ticks])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    ax.set_ylabel("À gauche (−) ou à droite (+) du vent")
    fig.suptitle("À Penmanshiel, les machines regardent 3 à 4° à gauche du vent depuis 2017", x=0.03, ha="left", fontsize=16, weight="bold")
    fig.text(0.03, 0.905, "Défaut mesuré par la puissance produite. Gros point : médiane du parc. Petits points : une machine.", color=SOFT, fontsize=12)
    fig.text(0.03, 0.02, "2016 : mise en service, une demi-année. Rond vide : cinq machines seulement. Capteurs : Cubico Sustainable Investments, CC BY 4.0.", color=SOFT, fontsize=10)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.87, bottom=0.12)
    fig.savefig(ROOT / "docs/penmanshiel_defaut.png")


if __name__ == "__main__":
    main()
