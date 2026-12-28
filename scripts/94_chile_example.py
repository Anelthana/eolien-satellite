"""L'exemple du Chili : une éolienne durablement tournée autrement que ses voisines, vue par deux jeux de satellites (docs/protocole_solutions.md, essai 23).

    python scripts/94_chile_example.py    # sans réseau -> docs/chili_ecarts.png

Lectures : images CBERS-4A, © INPE, CC BY-SA 3.0. Les images de Google Earth ont seulement été regardées à l'écran.
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SUSPECT, OTHERS = 9, [8, 10, 12, 13]
ORANGE, GREY, INK, SOFT, GRID = "#eb6834", "#8a8984", "#0b0b0b", "#52514e", "#e1e0d9"


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def cbers():
    """Lectures de CBERS-4A pour les cinq machines, au format de Google Earth."""
    d = pd.read_csv(ROOT / "results/cbers_lectures.csv")
    d = d[(d.parc == "atacama") & (d.statut == "ok") & d.lu.notna() & d.m.isin([SUSPECT, *OTHERS])]
    return d.rename(columns=dict(t="date", m="machine", lu="direction")).drop_duplicates(["date", "machine"]).assign(sur="oui")


def both():
    """{source: {machine: écarts, date par date}}, même calcul que le critère 43."""
    g = sibling("88_google_earth")
    earth = pd.read_csv(ROOT / "results/google_earth_chili_lectures.csv").merge(pd.read_csv(ROOT / "data/google_earth_cle_sud.csv")[["lettre", "machine"]], on="lettre")
    return {name: {m: [q["ecart"] for q in g.gaps(d, m) if q["ecart"] is not None] for m in (SUSPECT, *OTHERS)} for name, d in (("cbers", cbers()), ("google_earth", earth))}


def graphe():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
    e, rng = both(), np.random.default_rng(0)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), dpi=160, sharex=True, sharey=True)
    for ax, (name, title) in zip(axes, (("cbers", "Satellite CBERS-4A, lu par l'outil"), ("google_earth", "Autres satellites (Google Earth), lus à l'œil,\nsans savoir quelle machine était suspecte")), strict=True):
        ax.axvline(0, color=SOFT, lw=1.2, zorder=1)
        for y, m in enumerate([*OTHERS[::-1], SUSPECT]):
            v, color = np.array(e[name][m]), ORANGE if m == SUSPECT else GREY
            ax.scatter(v, y + rng.uniform(-0.13, 0.13, len(v)), s=46, color=color, alpha=0.6, edgecolor="white", lw=0.8, zorder=3)
            ax.vlines(np.median(v), y - 0.33, y + 0.33, color=color, lw=3.5, zorder=4)
            ax.text(60, y, (f"{np.median(v):+.0f}°" if abs(np.median(v)) >= 0.5 else "0°").replace("-", "−"), va="center", ha="right", color=INK, weight="bold" if m == SUSPECT else "normal")
        ax.set_title(title, loc="left", fontsize=12.5, color=INK)
        ax.set_yticks(range(5), [f"Voisine {k}" for k in (4, 3, 2, 1)] + ["La suspecte"])
        ax.set_xlim(-45, 60)
        ax.set_xticks([-40, -20, 0, 20, 40], ["40° à\ngauche", "20°", "comme\nles autres", "20°", "40° à\ndroite"])
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
    fig.text(0.02, 0.945, "Désert d'Atacama : la même éolienne est de travers sur les deux jeux d'images", fontsize=16, weight="bold")
    fig.text(0.02, 0.895, "Un point : une date. Trait : la médiane, écrite à droite. Écart entre la direction de la machine et celle des quatre autres.", fontsize=11.5, color=SOFT)
    fig.text(0.02, 0.02, f"{len(e['cbers'][SUSPECT])} dates CBERS-4A (2025-2026), {len(e['google_earth'][SUSPECT])} dates Google Earth (2017-2023). Cause inconnue : rien n'a été mesuré au sol. Essai 23 du projet Eolien.", fontsize=9.5, color=SOFT)
    fig.subplots_adjust(left=0.11, right=0.985, top=0.78, bottom=0.15, wspace=0.06)
    fig.savefig(ROOT / "docs/chili_ecarts.png")


if __name__ == "__main__":
    graphe()
