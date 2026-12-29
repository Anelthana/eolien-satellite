"""L'exemple hollandais : une éolienne tournée d'une quinzaine de degrés face à ses voisines, sur deux photos prises en quelques secondes (docs/solutions.md, essai 28).

    pip install rasterio opencv-python pillow pandas
    python scripts/104_dutch_example.py    # réseau -> docs/pays_bas_exemple.jpg

Photos : Beeldmateriaal Nederland, CC BY 4.0. Appareils et angles : results/pays_bas_exemple.json. Directions : results/pays_bas_photos.csv.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
N, GSD, HUB, GAP, TOP = 460, 0.25, 85.0, 8, 50  # pixels et mètres par pixel d'une vignette ; hauteur de moyeu supposée


def look():
    spec = importlib.util.spec_from_file_location("s73", Path(__file__).with_name("73_example.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def picture(p, x, y):
    """Un carré de la photo autour de (x, y), nord de la grille en haut, à hauteur de moyeu."""
    import cv2
    import rasterio
    from rasterio.windows import Window
    g, t, s = (p["z"] - HUB) / p["fpx"], np.radians(p["bin"] - p["ka"]), (np.arange(N) - N / 2 + 0.5) * GSD
    east, south = np.meshgrid(x + s - p["x"], -(y - s - p["y"]))
    u, v = (np.cos(t) * east + np.sin(t) * south) / g, (-np.sin(t) * east + np.cos(t) * south) / g
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT="eolien-research/1.0"), rasterio.open(p["url"]) as f:
        u, v = u + f.width / 2, v + f.height / 2
        a, b, c, d = int(u.min()) - 4, int(v.min()) - 4, int(u.max()) + 5, int(v.max()) + 5
        q = max(1, int(GSD / g * 0.9))
        im = f.read((1, 2, 3), window=Window(a, b, c - a, d - b)).transpose(1, 2, 0)
    if q > 1:
        im = cv2.resize(im, ((c - a) // q, (d - b) // q), interpolation=cv2.INTER_AREA)
    kx, ky = (c - a) / im.shape[1], (d - b) / im.shape[0]
    return Image.fromarray(cv2.remap(np.ascontiguousarray(im), ((u - a + 0.5) / kx - 0.5).astype("float32"), ((v - b + 0.5) / ky - 0.5).astype("float32"), cv2.INTER_LINEAR))


def main():
    e, rows = look(), json.loads((ROOT / "results/pays_bas_exemple.json").read_text(encoding="utf-8"))
    read = pd.read_csv(ROOT / "results/pays_bas_photos.csv").set_index(["m", "nom"])
    spot = pd.read_csv(ROOT / "results/pays_bas_machines.csv").set_index("m")
    wide = max(len(r["vues"]) for r in rows)
    board = Image.new("RGB", (wide * N + (wide - 1) * GAP, len(rows) * (N + 2 * TOP) + 40))
    g = ImageDraw.Draw(board)
    for i, r in enumerate(rows):
        top = i * (N + 2 * TOP)
        g.text((8, top + 8), r["titre"], font=e.font(26), fill=e.WHITE)
        d = [read.loc[(v["m"], v["nom"])] for v in r["vues"]]
        others = float(np.median([q.lu for q, v in zip(d, r["vues"], strict=True) if v["m"] != r["suspecte"]]))
        for k, (q, v) in enumerate(zip(d, r["vues"], strict=True)):
            at, odd = k * (N + GAP), v["m"] == r["suspecte"]
            im = picture(v["photo"], spot.x[v["m"]] + q.est, spot.y[v["m"]] + q.nord)
            f = ImageDraw.Draw(im)
            if odd:
                e.arrow(f, N / 2, N / 2, others, 190, e.WHITE, 5)
            e.arrow(f, N / 2, N / 2, q.lu, 190, e.RED, 6)
            board.paste(im, (at, top + TOP))
            g.text((at + 8, top + TOP + N + 8), f"{'La suspecte' if odd else 'Une voisine'} : {q.lu:.0f}°", font=e.font(24), fill=e.RED if odd else e.WHITE)
    g.text((8, board.height - 34), "Rouge : où regarde l'éolienne. Blanc : où regardent ses voisines au même moment. Photos : Beeldmateriaal Nederland, CC BY 4.0.", font=e.font(20, False), fill=e.WHITE)
    board.save(ROOT / "docs/pays_bas_exemple.jpg", quality=90)


if __name__ == "__main__":
    main()
