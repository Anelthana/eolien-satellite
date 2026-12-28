"""L'exemple de La Haute Borne : quatre éoliennes mal alignées jusqu'à l'automne 2014 (docs/solutions.md). Deux illustrations, faites depuis les résultats publiés de l'essai 13.

    pip install pandas pillow matplotlib
    python scripts/90_haute_borne_example.py    # réseau pour les images -> docs/haute_borne_images.jpg et docs/haute_borne_correction.png

Images : IGN – ORTHO-SAT, Licence Ouverte. Capteurs : données ouvertes d'ENGIE, La Haute Borne.
"""
import importlib.util
import io
import json
import math
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
POS = dict(R80711=(5.58484, 48.45693), R80790=(5.58752, 48.45359))
HALF, N, GAP, TOP, FOOT = 60.0, 460, 8, 46, 62  # demi-côté montré (m) ; pixels
BLUE, ORANGE, INK, SOFT, GRID = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e1e0d9"


def look():
    spec = importlib.util.spec_from_file_location("s73", Path(__file__).with_name("73_example.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def picture(layer, lon, lat, half=HALF, n=N):
    """Un carré de l'image de l'IGN, nord en haut (Mercator)."""
    r, k = 6378137.0, half / math.cos(math.radians(lat))
    x, y = math.radians(lon) * r, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * r
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="ORTHOIMAGERY.ORTHO-SAT." + layer, STYLES="", CRS="EPSG:3857", BBOX=f"{x - k},{y - k},{x + k},{y + k}", WIDTH=n, HEIGHT=n, FORMAT="image/jpeg")
    with urllib.request.urlopen(urllib.request.Request("https://data.geopf.fr/wms-r?" + urllib.parse.urlencode(q), headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as f:
        return Image.open(io.BytesIO(f.read())).convert("RGB")


def images(out):
    """Les deux machines immobiles en 2014, et les mêmes en 2016 : la direction lue, et celle des capteurs de la nacelle, calée sur le vent par les sillages."""
    e = look()
    d = pd.read_csv(ROOT / "results/scada_haute_borne_ecarts.csv").set_index(["scene", "turbine"])
    W, H = 4 * N + 3 * GAP, 2 * TOP + N + FOOT
    board = Image.new("RGB", (W, H))
    g = ImageDraw.Draw(board)
    for k, (scene, who, title) in enumerate([("SPOT.2014", "R80711", "2 juillet 2014, avant"), ("SPOT.2014", "R80790", ""), ("SPOT.2016", "R80711", "17 mars 2016, après"), ("SPOT.2016", "R80790", "")]):
        r, x = d.loc[(scene, who)], k * (N + GAP)
        im = picture(scene, *POS[who])
        q = ImageDraw.Draw(im)
        e.arrow(q, N / 2, N / 2, r.lu - r.ecart, 170, e.WHITE, 5)
        e.arrow(q, N / 2, N / 2, r.lu, 170, e.RED, 6)
        board.paste(im, (x, 2 * TOP))
        g.text((x + 4, 8), title, font=e.font(26), fill=e.WHITE)
        g.text((x + 4, TOP + 8), who, font=e.font(22), fill=e.WHITE)
        g.text((x + N - 6, TOP + 6), f"{r.ecart:+.0f}°".replace("-", "−"), font=e.font(26), fill=e.RED, anchor="ra")
    g.text((4, H - FOOT + 6), "Rouge : où regarde l'éolienne, lu sur l'image. Blanc : où elle croit regarder, d'après ses capteurs, calés sur le vent. En haut à droite : l'écart (− = à gauche).\nUne lecture seule se trompe de 5 à 11° au plus, 9 fois sur 10 : ces images donnent un indice, pas la preuve. Images : IGN – ORTHO-SAT (SPOT 6-7), Licence Ouverte.", font=e.font(18, False), fill=e.WHITE)
    board.save(out, quality=92)


def graph(out):
    """Le défaut de deux mois en deux mois, par la puissance."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as md
    import matplotlib.pyplot as plt
    b = json.loads((ROOT / "results/haute_borne_girouettes.json").read_text(encoding="utf-8"))
    p = [(pd.Timestamp(k + "-01") + pd.Timedelta(days=30), v["moyenne"], *v["intervalle_95"]) for k, v in b["par_deux_mois"].items()]
    whole, turn = b["reglages_essayes"][0], pd.Timestamp("2014-11-01")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
    fig, ax = plt.subplots(figsize=(11, 5.6), dpi=160)
    ax.axhline(0, color=SOFT, lw=1.2, zorder=1)
    for color, some in ((ORANGE, [q for q in p if q[0] < turn]), (BLUE, [q for q in p if q[0] >= turn])):
        t, m, lo, hi = (np.array(v) for v in zip(*some, strict=True))
        ax.vlines(t, lo, hi, color=color, lw=2, alpha=0.45, zorder=2)
        ax.plot(t, m, "o", color=color, ms=9, mec="white", mew=1.5, zorder=3)
    ax.axvline(turn, color=SOFT, lw=1.2, ls=(0, (4, 3)), zorder=1)
    ax.text(turn + pd.Timedelta(days=14), -5.0, "Automne 2014 :\nle défaut disparaît", va="center", color=SOFT, fontsize=12)
    say = lambda v: f"{abs(v):.1f}".replace(".", ",")  # noqa: E731
    a, z = whole["avant septembre 2014"]["moyenne"], whole["depuis le 15 novembre 2014"]["moyenne"]
    ax.text(pd.Timestamp("2013-10-05"), 1.0, f"Avant : {say(a)}° à gauche du vent", ha="center", fontsize=13, weight="bold")
    ax.text(pd.Timestamp("2016-01-15"), 3.4, f"Après : presque face au vent ({say(z)}°)", ha="center", fontsize=13, weight="bold")
    ax.set_ylim(-10, 5)
    ax.set_yticks([-8, -6, -4, -2, 0, 2, 4], ["8° à gauche", "6°", "4°", "2°", "face au vent", "2°", "4° à droite"])
    ax.xaxis.set_major_locator(md.YearLocator())
    ax.xaxis.set_major_formatter(md.DateFormatter("%Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(0.02, 0.955, "La Haute Borne : quatre éoliennes de travers jusqu'à l'automne 2014", fontsize=16, weight="bold")
    fig.text(0.02, 0.905, "Moyenne des quatre machines, de deux mois en deux mois. Trait : intervalle à 95 %.", fontsize=11.5, color=SOFT)
    fig.text(0.02, 0.02, "Calculé depuis la puissance et les girouettes, sans image. Taille du défaut incertaine : 4 à 10° selon la méthode. Mois absents : calcul impossible.\nDonnées ouvertes ENGIE. Essai 13 du projet Eolien.", fontsize=9.5, color=SOFT)
    fig.subplots_adjust(left=0.115, right=0.98, top=0.86, bottom=0.14)
    fig.savefig(out)


if __name__ == "__main__":
    images(ROOT / "docs/haute_borne_images.jpg")
    graph(ROOT / "docs/haute_borne_correction.png")
