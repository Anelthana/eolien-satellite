"""L'exemple complet de docs/exemple.md : images à télécharger, puis les quatre illustrations. Entre les deux, on lance les commandes de l'outil, comme un utilisateur.

    pip install pandas pillow
    python scripts/73_example.py photos --work exemple    # deux dossiers prêts à l'emploi, environ une minute
    python scripts/73_example.py images --work exemple    # après les commandes -> docs/exemple_*.jpg

Photos aériennes : Beeldmateriaal Nederland, par PDOK, CC BY 4.0. Satellite : Satellogic EarthView, CC BY 4.0. Rien ici ne sert à juger l'outil.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from rasterio.transform import Affine
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[1]
FARM, YEARS, SQUARE = "054_081", (2016, 2017, 2018, 2019, 2020, 2022, 2023, 2024, 2025), 500  # parc de l'essai 8, à la frontière allemande ; côté d'un carré de photo (m)
SPACE, TILE, TAKE, BOX = "https://satellogic-earthview.s3.us-west-2.amazonaws.com/data/", 384, ("20220730", "180116", "SN25", "14N"), (-96.8, 44.3, -96.4, 44.7)
SHEET = 688794, 4930830  # le carré dont on garde la fiche, au milieu du parc ; M46 y est
SHOWN, NORTHERN = ("M02", "M04", "M08", "M13", "M48", "M58"), ("E01", "E02", "E03", "E04", "E05", "E09", "E10", "E12", "E13", "E14", "E16", "E17", "E19", "E21")
YELLOW, RED, WHITE = (255, 221, 0), (255, 70, 50), (255, 255, 255)
AERIAL = "Beeldmateriaal Nederland, par PDOK, CC BY 4.0"


def write(path, a, epsg, x0, y1, gsd, **how):
    with rasterio.open(path, "w", driver="GTiff", width=a.shape[2], height=a.shape[1], count=3, dtype="uint8", crs=f"EPSG:{epsg}", transform=Affine(gsd, 0, x0, 0, -gsd, y1), tiled=True, **how) as f:
        f.write(a)


def aerial(out):
    """Neuf photos du même parc, et la liste de ses machines."""
    spec = importlib.util.spec_from_file_location("yearly", ROOT / "scripts/67_yearly_photos.py")
    yearly = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(yearly)
    (out / "photos").mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(ROOT / "results/annuel_lectures.csv").query("parc == @FARM").drop_duplicates("m").sort_values("m")
    pd.DataFrame(dict(id=[f"E{m + 1:02d}" for m in d.m], lon=d.lon.round(6), lat=d.lat.round(6))).to_csv(out / "parc.csv", index=False)
    pd.DataFrame(dict(scene=[f"photos/{y}.tif" for y in YEARS], positions="parc.csv")).to_csv(out / "lot.csv", index=False)
    url, epsg, _ = yearly.SOURCES["nl"]
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(d.lon.to_numpy(), d.lat.to_numpy())
    x0, y1 = np.floor(x.min() / 50) * 50 - 200, np.ceil(y.max() / 50) * 50 + 200
    spots = [(i, j) for i in range(int(np.ceil((x.max() + 200 - x0) / SQUARE))) for j in range(int(np.ceil((y1 - y.min() + 200) / SQUARE)))]
    n = round(SQUARE / yearly.GSD)
    with cf.ThreadPoolExecutor(12) as ex:
        for year in YEARS:
            a = np.zeros((3, n * (spots[-1][1] + 1), n * (spots[-1][0] + 1)), np.uint8)
            for (i, j), p in zip(spots, ex.map(lambda s, layer=f"{year}_ortho25": yearly.picture(url, layer, epsg, x0 + s[0] * SQUARE, y1 - s[1] * SQUARE, SQUARE), spots), strict=True):
                if p is not None:
                    a[:, j * n:(j + 1) * n, i * n:(i + 1) * n] = p.transpose(2, 0, 1)
            write(out / f"photos/{year}.tif", a, epsg, x0, y1, yearly.GSD, compress="jpeg", photometric="ycbcr", jpeg_quality=92)
            print(out / f"photos/{year}.tif", flush=True)


def space(out):
    """Un passage de satellite, 1 m par pixel, sur un parc du Dakota du Sud, avec la fiche du fournisseur (heure et angle de visée) : celle d'un des carrés assemblés."""
    out.mkdir(parents=True, exist_ok=True)
    day, hour, sat, zone = TAKE
    v = pd.read_csv(ROOT / "results/satellogic_vues.csv", dtype=dict(jour=str, heure=str))
    v = v[(v.jour == day) & (v.heure.str.zfill(6) == hour) & (v.satellite == sat) & v.lon.between(BOX[0], BOX[2]) & v.lat.between(BOX[1], BOX[3])]

    def fetch(q, kind, end):
        url = f"{SPACE}{kind}/zone={zone}/region={q[0]}_{q[1]}/date={day[:4]}-{day[4:6]}-{day[6:]}/{day}_{hour}_{sat}_{zone}_{q[0]}_{q[1]}_{end}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60) as r:
            return r.read()

    def tile(q):
        try:
            with rasterio.MemoryFile(fetch(q, "tif", "VISUAL.tif")) as m, m.open() as s:
                return q, s.read((1, 2, 3))
        except urllib.error.HTTPError:  # hors de la bande vue ce jour-là
            return None
    with cf.ThreadPoolExecutor(32) as ex:
        got = dict(filter(None, ex.map(tile, sorted({(r.est + i, r.nord + j) for r in v.itertuples() for i in (-TILE, 0, TILE) for j in (-TILE, 0, TILE)}))))
    c = np.array(list(got))
    x0, y1 = c[:, 0].min(), c[:, 1].max()
    a = np.zeros((3, *(np.ptp(c, 0) + TILE)[::-1]), np.uint8)
    for (e, n), p in got.items():
        a[:, y1 - n:y1 - n + TILE, e - x0:e - x0 + TILE] = p
    write(out / "2022-07-30.tif", a, 32600 + int(zone[:-1]), x0, y1, 1.0, compress="deflate")
    (out / "2022-07-30.json").write_bytes(fetch(SHEET, "json", "metadata.json"))
    d = pd.read_csv(ROOT / "results/moment_lectures.csv").query("passage == @sat and t.str.startswith('2022-07-30T18:01')", engine="python").sort_values(["lat", "lon"], ascending=[False, True])
    pd.DataFrame(dict(id=[f"M{i + 1:02d}" for i in range(len(d))], lon=d.lon.round(6).to_numpy(), lat=d.lat.round(6).to_numpy())).to_csv(out / "parc.csv", index=False)
    print(out / "2022-07-30.tif", len(d), "machines")


def font(size, bold=True):
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' * bold}.ttf", size)


def arrow(g, x, y, azimuth, length, color, width):
    t = np.radians(azimuth)
    u, a, head = np.array([np.sin(t), -np.cos(t)]), np.array([x, y]), 4 * width
    b, side = a + length * u, np.array([np.cos(t), np.sin(t)])
    for c, more in (((0, 0, 0), 2), (color, 0)):
        g.line([*a, *(b - 0.6 * head * u)], fill=c, width=width + 2 * more)
        g.polygon([tuple(b + 2 * more * u), tuple(b - (head + more) * u + (head / 2 + 1.5 * more) * side), tuple(b - (head + more) * u - (head / 2 + 1.5 * more) * side)], fill=c)


def place(s, d):
    """Pixel du moyeu de chaque machine, et angle entre le nord vrai et le haut de l'image."""
    t = Transformer.from_crs(4326, s.crs, always_xy=True)
    (x, y), (x2, y2) = t.transform(d.lon.to_numpy(), d.lat.to_numpy()), t.transform(d.lon.to_numpy(), d.lat.to_numpy() + 1e-3)
    th, e, n = np.arctan2(x2 - x, y2 - y), d.hub_east_m.fillna(0).to_numpy(), d.hub_north_m.fillna(0).to_numpy()
    c, r = ~s.transform * (x + e * np.cos(th) + n * np.sin(th), y - e * np.sin(th) + n * np.cos(th))
    return c, r, np.degrees(th)


def whole(work, out, flagged, width=1800):
    """Le nord du parc en 2025, avec les directions lues."""
    d = pd.read_csv(work / "une_photo/2025.csv")
    with rasterio.open(work / "photos/2025.tif") as s:
        c, r, th = place(s, d)
        k = d.id.isin(NORTHERN).to_numpy()
        c0, r0, c1, r1 = c[k].min() - 420, r[k].min() - 420, c[k].max() + 760, r[k].max() + 420
        z = width / (c1 - c0)
        a = s.read(window=Window(int(c0), int(r0), int(c1 - c0), int(r1 - r0)), out_shape=(3, int((r1 - r0) * z), width), resampling=rasterio.enums.Resampling.average, boundless=True)
    im = Image.fromarray(a.transpose(1, 2, 0))
    g = ImageDraw.Draw(im)
    for q, u, v, t in zip(d.itertuples(), (c - c0) * z, (r - r0) * z, th, strict=True):
        if q.id in NORTHERN and q.status == "ok":
            color, w = RED if q.id in flagged else YELLOW, np.radians(q.yaw_deg + t)
            arrow(g, u + 16 * np.sin(w), v - 16 * np.cos(w), q.yaw_deg + t, 105, color, 7)
            g.text((u - 20, v - 74), f"{q.id}  {q.yaw_deg:.0f}°", fill=color, font=font(25), stroke_width=3, stroke_fill="black", anchor="lm")
    credit(g, im.size, f"Photo de 2025 : {AERIAL}")
    im.save(out, quality=85)


def credit(g, size, text):
    f = font(21, False)
    g.rectangle([size[0] - g.textlength(text, font=f) - 24, size[1] - 40, *size], fill="black")
    g.text((size[0] - 12, size[1] - 20), text, fill="white", font=f, anchor="rm")


def years(work, out, who, half=62, n=420, gap=8):
    """La machine signalée sur chaque photo, avec la direction du reste du parc le même jour."""
    files = sorted((work / "resultats").glob("*.csv"))
    sheet = Image.new("RGB", (3 * (n + gap) - gap, -(-len(files) // 3) * (n + gap) + 38), "black")
    for k, f in enumerate(files):
        d = pd.read_csv(f).query("id == @who")
        with rasterio.open(work / f"photos/{f.stem}.tif") as s:
            (c,), (r,), (th,) = place(s, d)
            p = round(half / s.res[0])
            a = s.read(window=Window(int(c) - p, int(r) - p, 2 * p, 2 * p), boundless=True)
        q, im = d.iloc[0], Image.fromarray(a.transpose(1, 2, 0)).resize((n, n), Image.LANCZOS)
        g = ImageDraw.Draw(im)
        arrow(g, n / 2, n / 2, q.site_direction_deg + th, 165, WHITE, 5)
        arrow(g, n / 2, n / 2, q.yaw_deg + th, 165, RED, 7)
        g.rectangle([0, 0, n, 44], fill="black")
        g.text((12, 22), f.stem, fill="white", font=font(25), anchor="lm")
        g.text((n - 12, 22), f"{q.deviation_deg:+.0f}°", fill=RED, font=font(27), anchor="rm")
        sheet.paste(im, ((k % 3) * (n + gap), (k // 3) * (n + gap)))
    ImageDraw.Draw(sheet).text((12, sheet.size[1] - 23), f"Rouge : {who}. Blanc : le reste du parc, le même jour. Photos : {AERIAL}", fill="white", font=font(21, False), anchor="lm")
    sheet.save(out, quality=85)


def upright(work, out, cols=16, n=112, half=34):
    """Toutes les lectures acceptées, chaque machine tournée pour que la direction lue soit en haut : une lecture fausse saute aux yeux."""
    tiles = []
    for f in sorted((work / "resultats").glob("*.csv")):
        d = pd.read_csv(f)
        with rasterio.open(work / f"photos/{f.stem}.tif") as s:
            p = round(half / s.res[0])
            for q, c, r, th in zip(d.itertuples(), *place(s, d), strict=True):
                if q.status == "ok":
                    a = s.read(window=Window(int(c) - 2 * p, int(r) - 2 * p, 4 * p, 4 * p), boundless=True)
                    tiles.append(Image.fromarray(a.transpose(1, 2, 0)).rotate(q.yaw_deg + th, Image.BICUBIC).crop((p, p, 3 * p, 3 * p)).resize((n, n), Image.LANCZOS))
    sheet = Image.new("RGB", (cols * n, -(-len(tiles) // cols) * n + 40), "black")
    for k, t in enumerate(tiles):
        sheet.paste(t, (k % cols * n, k // cols * n))
    credit(ImageDraw.Draw(sheet), sheet.size, f"{len(tiles)} lectures, de 2016 à 2025. Photos : {AERIAL}")
    sheet.save(out, quality=82, optimize=True)


def pairs(work, out):
    """Six machines prises dans les planches de ``eolien sheet`` : à gauche la machine, à droite son ombre redressée."""
    rows, (w, h) = pd.read_csv(work / "lectures/2022-07-30.csv").query("status == 'ok'").id.tolist(), (608, 352)
    sheet = Image.new("RGB", (3 * w, 2 * h + 40), "black")
    for k, who in enumerate(SHOWN):
        page, i = divmod(rows.index(who), 18)
        sheet.paste(Image.open(work / f"lectures/2022-07-30.planche_{page + 1:02d}.jpg").crop(((i % 3) * w, (i // 3) * h, (i % 3 + 1) * w, (i // 3 + 1) * h)), ((k % 3) * w, (k // 3) * h))
    credit(ImageDraw.Draw(sheet), sheet.size, "Satellite Satellogic, 1 m par pixel, 30 juillet 2022, CC BY 4.0")
    sheet.save(out, quality=88)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["photos", "images"])
    ap.add_argument("--work", type=Path, default=Path("exemple"))
    a = ap.parse_args()
    if a.etape == "photos":
        space(a.work / "satellite")
        aerial(a.work / "avion")
    else:
        alerts = pd.read_csv(a.work / "avion/ecarts.csv").query("verdict == 'écart persistant'").id.tolist()
        pairs(a.work / "satellite", ROOT / "docs/exemple_satellite.jpg")
        whole(a.work / "avion", ROOT / "docs/exemple_parc.jpg", alerts)
        upright(a.work / "avion", ROOT / "docs/exemple_redressees.jpg")
        years(a.work / "avion", ROOT / "docs/exemple_alerte.jpg", alerts[0])
