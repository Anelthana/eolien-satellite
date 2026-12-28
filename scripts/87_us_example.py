"""Les illustrations d'une machine trouvée aux États-Unis (docs/protocole_solutions.md, essai 17) : elle sur chaque photo, puis elle et ses voisines au laser.

    pip install pandas pillow opencv-python-headless
    python scripts/87_us_example.py --machine 3001234 --work us --out docs/usa_exemple    # après 85_united_states.py et 86_us_suspects.py -> usa_exemple_photos.jpg et usa_exemple_laser.jpg

Photos : USDA, National Agriculture Imagery Program, domaine public. Laser : USGS 3D Elevation Program, domaine public.
"""
import argparse
import importlib.util
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

HALF, N, GAP, COLS = 62.0, 420, 8, 4  # demi-côté montré (m) ; côté d'une vignette, marge (pixels) ; vignettes par ligne


def sibling(name):
    spec = importlib.util.spec_from_file_location("s" + name, Path(__file__).with_name(name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def board(tiles, title, note, out, cols=COLS):
    """Une planche : un titre, les vignettes, une ligne de sources."""
    e = sibling("73_example")
    cols = min(cols, len(tiles))
    sheet = Image.new("RGB", (cols * (N + GAP) - GAP, 56 + -(-len(tiles) // cols) * (N + GAP) + 34), "black")
    g = ImageDraw.Draw(sheet)
    g.text((12, 28), title, fill="white", font=e.font(24), anchor="lm")
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % cols) * (N + GAP), 56 + (k // cols) * (N + GAP)))
    g.text((12, sheet.size[1] - 19), note, fill="white", font=e.font(18, False), anchor="lm")
    sheet.save(out, quality=86)
    print(out, sheet.size)


def head(im, left, right, color):
    e, g = sibling("73_example"), ImageDraw.Draw(im)
    g.rectangle([0, 0, N, 44], fill="black")
    g.text((12, 22), left, fill="white", font=e.font(25), anchor="lm")
    g.text((N - 12, 22), right, fill=color, font=e.font(27), anchor="rm")
    return im


def photos(who, sheet, d, urls, out):
    """La machine à chaque date utile : en rouge sa direction, en blanc celle du reste de la feuille le même jour."""
    e, eye, tiles = sibling("73_example"), sibling("80_blind_eye"), []
    i, at = int(np.searchsorted(sheet.ids, who)), sheet.at.loc[who]
    for r in d[d.id == who].sort_values("jour").itertuples():
        k = int(np.searchsorted(sheet.days, r.jour))
        if k == len(sheet.days) or sheet.days[k] != r.jour or not np.isfinite(sheet.gaps[i, k]):
            continue
        gap = sheet.gaps[i, k]
        a = eye.naip(urls[r.feuille, r.jour], at.lon, at.lat, HALF, N)
        im = Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB))
        g, x, y = ImageDraw.Draw(im), N / 2 * (1 + r.est / HALF), N / 2 * (1 - r.nord / HALF)
        size = min(room(x, y, r.lu), room(x, y, r.lu - gap))
        e.arrow(g, x, y, r.lu - gap, size, e.WHITE, 5)
        e.arrow(g, x, y, r.lu, size, e.RED, 7)
        tiles.append(head(im, r.jour, f"{gap:+.0f}°", e.RED))
    board(tiles, "En rouge : la machine. En blanc : la direction de ses voisines, le même jour.", "Photos : USDA, National Agriculture Imagery Program, domaine public.", f"{out}_photos.jpg")


def room(x, y, facing):
    """Longueur d'une flèche qui reste dans l'image."""
    a = np.radians(facing)
    return min([150.0] + [((N if s > 0 else 0) - p) / s - 6 for p, s in ((x, np.sin(a)), (y, -np.cos(a))) if abs(s) > 1e-6])


def laser(who, passes, work, t, out, beside=3):
    """La machine et ses plus proches voisines de même hauteur vues du dessus par le laser, le jour où l'écart est mesuré."""
    e, tiles = sibling("73_example"), []
    s = sibling("86_us_suspects")
    p = passes.assign(when=pd.to_datetime(passes.utc, format="ISO8601"))
    for (survey, day), g in p.groupby(["projet", p.utc.str[:10]]):
        if who not in set(g.id):
            continue
        own = g[g.id == who].iloc[0]
        g = g[(g.when - own.when).abs() <= pd.Timedelta(minutes=s.SOON)]
        near = g.assign(wait=(g.when - own.when).abs()).sort_values("wait").drop_duplicates("id").set_index("id")
        far = np.hypot((t.lon.loc[near.index] - t.lon[who]) * np.cos(np.radians(t.lat[who])), t.lat.loc[near.index] - t.lat[who]).sort_values()
        near = near.loc[far.index[(far * 111320 < s.AROUND) & ((t.moyeu.loc[far.index] - t.moyeu[who]).abs() <= s.LEVEL)]]
        others = near.drop(who)
        if len(others) < 4:
            continue
        farm = s.around(others.azimut)
        for i in (who, *others.index[:beside]):
            r = near.loc[i]
            q = np.load(work / "mesures" / f"{survey}__{r.feuille}.npz")[f"{i}_{r.passage}"]
            c, scale = np.median(q[np.abs(q[:, 2]) < 4][:, :2], 0), N / 2 / (1.15 * max(near.rayon.max(), 30))
            im = np.zeros((N, N, 3), np.uint8)
            for (x, y), h in zip((q[:, :2] - c) * scale, q[:, 2], strict=True):
                shade = int(np.clip(150 + 2.5 * h, 90, 255))
                cv2.circle(im, (round(N / 2 + x), round(N / 2 - y)), 2, (shade, shade, 255), -1, cv2.LINE_AA)
            im = Image.fromarray(im)
            g2, gap = ImageDraw.Draw(im), float(s.diff(r.azimut, farm))
            e.arrow(g2, N / 2, N / 2, farm, 150, e.WHITE, 5)
            e.arrow(g2, N / 2, N / 2, r.azimut, 150, e.RED if i == who else e.YELLOW, 7)
            tiles.append(head(im, "la machine" if i == who else f"voisine à {far[i] * 111320 / 1000:.1f} km", f"{gap:+.0f}°", e.RED if i == who else e.YELLOW))
        when = own.when.strftime("%Y-%m-%d, %H h %M UTC")
        board(tiles, f"Au laser, vues du dessus, {when}. En blanc : les machines de même hauteur.", f"Laser : USGS 3D Elevation Program, relevé {survey}, domaine public.", f"{out}_laser_{day}.jpg")
        tiles = []


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", type=int, required=True)
    ap.add_argument("--work", type=Path, default=Path("us"), help="dossier de 85_united_states.py (prises.csv)")
    ap.add_argument("--laser", type=Path, help="dossier de 86_us_suspects.py (mesures/, passages.csv) ; par défaut --work")
    ap.add_argument("--lectures", type=Path, help="par défaut results/usa_lectures.csv.gz")
    ap.add_argument("--prises", type=Path, help="par défaut prises.csv dans --work")
    ap.add_argument("--out", type=Path, default=Path("usa_exemple"))
    A = ap.parse_args()
    S = sibling("86_us_suspects")
    T, D = pd.read_csv(S.MACHINES).set_index("id"), pd.read_csv(A.lectures or S.READINGS)
    F = T.feuille[A.machine]
    D = D[D.feuille == F]
    URL = pd.read_csv(A.prises or A.work / "prises.csv").set_index(["feuille", "jour"]).url
    photos(A.machine, S.Sheet(F, S.usable(D), T), D, URL, A.out)
    laser(A.machine, pd.read_csv((A.laser or A.work) / "passages.csv"), A.laser or A.work, T, A.out)
