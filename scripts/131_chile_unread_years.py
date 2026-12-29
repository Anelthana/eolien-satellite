"""L'éolienne du Chili sur cinq ans d'images jamais lues (docs/protocole_solutions.md, essai 56).

    pip install rasterio pandas opencv-python shapely
    python scripts/131_chile_unread_years.py lire --turbines turbines.parquet   # images de l'INPE, 2020 à janvier 2025 -> results/chili_2020_lectures.csv
    python scripts/131_chile_unread_years.py juger                              # sans image -> results/chili_2020_bilan.json
    python scripts/131_chile_unread_years.py figure                             # sans image -> docs/chili_neuf.png
    python scripts/131_chile_unread_years.py superposer                         # après « lire » -> docs/chili_superposition.png

  Images : CBERS-4A WPM, bande panchromatique à 2 m, INPE, CC BY 4.0, https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L4-DN-1. Non redistribuées ici.
  turbines.parquet : positions d'OpenStreetMap, par Overture Maps (id, lon, lat) : étape « machines » de 53_open_satellite.py.
"""
import argparse
import importlib
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
READINGS, REPORT, KNOWN, WIND = (ROOT / "results" / f for f in ("chili_2020_lectures.csv", "chili_2020_bilan.json", "cbers_lectures.csv", "chili_vent.csv"))
STAC, DATA = "https://data.inpe.br/bdc/stac/v1/search", "https://data.inpe.br/bdc/data/CB4A-WPM-L4-DN/"
AT, UNTIL = (-68.96, -22.89), "2025-02-01"  # le parc ; tout ce qui suit a déjà été lu à l'essai 3
TARGET = (-68.960987, -22.884789)  # désignée le 27 décembre 2026
AGREE, FAR, NEEDED = 20, 45, 3  # voisines d'accord à tant de degrés ; au-delà, la date ne compte pas ; voisines d'accord qu'il faut (sur 4)
DRAWS = 20000


def diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


def middle(a):
    m = np.degrees(np.angle(np.exp(1j * np.radians(a)).mean()))
    return (m + np.median(diff(a, m))) % 360


class Catalogue:
    """Remplace l'archive d'Amazon de 63_cbers.py par le catalogue de l'INPE, plus complet."""

    def __init__(self, lon, lat):
        q = json.dumps(dict(collections=["CB4A-WPM-L4-DN-1"], intersects=dict(type="Point", coordinates=[lon, lat]), limit=500)).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request(STAC, data=q, headers={"User-Agent": "eolien-research/1.0", "Content-Type": "application/json"}), timeout=60))
        self.scenes = {(f["properties"]["datetime"][:19], f["assets"]["BAND0"]["href"].removeprefix(DATA).removesuffix("_BAND0.tif")) for f in r["features"] if f["properties"]["datetime"] < UNTIL}

    def over(self, lon, lat):
        return self.scenes


def lire(a):
    import rasterio
    sys.path.insert(0, str(ROOT / "scripts"))  # les processus de lecture doivent retrouver ce module par son nom
    c = importlib.import_module("63_cbers")
    c.BUCKET, download = DATA, c.chip

    def chip(path, lon, lat, half):  # chaque morceau est gardé : 150 Mo à relire sinon
        f = a.work / "morceaux" / (path.rsplit("/", 1)[1] + ".npz")
        if not f.exists():
            got = download(path, lon, lat, half)
            if got is None:
                return None
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(f, im=got[0], tr=np.array(got[1])[:6], epsg=got[2])
        z = np.load(f)
        return z["im"], rasterio.Affine(*z["tr"]), int(z["epsg"])
    c.chip = chip

    def save(path, image, corner, epsg):  # comme l'original, mais compressé
        path.parent.mkdir(parents=True, exist_ok=True)
        with rasterio.open(path, "w", driver="GTiff", width=image.shape[1], height=image.shape[0], count=1, dtype="uint16", crs=f"EPSG:{epsg}", compress="deflate", predictor=2, transform=rasterio.Affine(c.GSD, 0, corner[0], 0, -c.GSD, corner[1])) as f:
            f.write(np.clip(image, 0, 65535).astype(np.uint16), 1)
        return str(path)
    c.save = save
    A = Catalogue(*AT)
    print(len(A.scenes), "scènes")
    c.read_farm("atacama", *AT, A, pd.read_parquet(a.turbines), a).to_csv(READINGS, index=False)


def gaps(d, m, near=4):
    """Écart d'une machine à la médiane de ses quatre plus proches voisines, date par date : (heure, écart, vent des voisines)."""
    p = d.drop_duplicates("m").set_index("m")[["lon", "lat"]]
    r = np.hypot((p.lon - p.lon[m]) * np.cos(np.radians(p.lat[m])), p.lat - p.lat[m]).drop(m).nsmallest(near).index
    y, out = d[d.statut == "ok"].pivot(index="t", columns="m", values="lu").reindex(columns=p.index), []
    for t, q in y.iterrows():
        v = q[r].dropna().to_numpy()
        if np.isnan(q[m]) or len(v) < NEEDED:
            continue
        w = middle(v)
        e = float(diff(q[m], w))
        if (np.abs(diff(v, w)) <= AGREE).sum() >= NEEDED and abs(e) <= FAR:
            out.append((t, e, w))
    return pd.DataFrame(out, columns=["t", "ecart", "vent"]), list(r)


def summary(e):
    n = len(e)
    return dict(dates=n, mediane=round(float(e.ecart.median()), 1) if n else None, a_gauche=int((e.ecart < 0).sum()))


def everything():
    """Les années neuves et celles déjà lues à l'essai 3."""
    o = pd.read_csv(KNOWN)
    return pd.concat([pd.read_csv(READINGS), o[o.parc == "atacama"]])


def afterwards(d, m):
    """Contrôles choisis après avoir vu le résultat ; le vent est celui d'ERA5, à 100 m, à l'heure du passage (open-meteo.com)."""
    a = everything()
    e = gaps(a, m)[0].merge(pd.read_csv(WIND), on="t", how="left")
    cross = e[(e.vent >= 275) & (e.vent < 345)]
    rng, v = np.random.default_rng(0), gaps(d, m)[0].ecart.to_numpy()
    lo, hi = np.percentile(np.median(rng.choice(v, (4000, len(v))), 1), [2.5, 97.5])
    return dict(marge_95=[round(float(lo), 1), round(float(hi), 1)], rotor_seul=summary(gaps(d.assign(lu=d.rotor), m)[0]), ombre_seule=summary(gaps(d.assign(lu=d.ombre), m)[0]), toutes_annees=summary(e),
                vent_en_travers=summary(cross), vent_fort=summary(e[e.vent_ms >= 5]), vent_faible=summary(e[e.vent_ms < 3]), toutes_les_machines={int(k): summary(gaps(a, k)[0]) for k in sorted(a.m.unique())})


def judge():
    d = pd.read_csv(READINGS)
    p = d.drop_duplicates("m").set_index("m")
    m = int(np.hypot(p.lon - TARGET[0], p.lat - TARGET[1]).idxmin())
    e, near = gaps(d, m)
    s = summary(e)
    east, west = e[(e.vent < 135)], e[(e.vent >= 180) & (e.vent < 315)]
    y = d[d.statut == "ok"].pivot(index="t", columns="m", values="lu")
    pairs = {int(k): summary(pd.DataFrame(dict(ecart=[x for x in diff(y.loc[e.t, m], y.loc[e.t, k]) if abs(x) <= FAR]))) for k in near}
    rest = {int(k): summary(gaps(d, k)[0]) for k in p.index if k != m}
    rng, z = np.random.default_rng(56), [y.loc[t, [m, *near]].dropna().to_numpy() for t in e.t]
    draws = np.empty((DRAWS, len(z)))  # hasard : à chaque date, n'importe laquelle des cinq tient le rôle de la suspecte
    for j, v in enumerate(z):
        g = np.array([diff(v[i], middle(np.delete(v, i))) for i in range(len(v))])
        draws[:, j] = rng.choice(g, DRAWS)
    b = dict(machine=m, voisines=[int(k) for k in near], jours_nets=int(d.t.nunique()), du=str(d.t.min())[:10], au=str(d.t.max())[:10], **s, vent_est=summary(east), vent_ouest=summary(west), face_a_chaque_voisine=pairs, autres_machines=rest,
             hasard=round(float((np.median(draws, 1) <= s["mediane"]).mean()), 5))
    b["132"] = s["dates"] >= 20 and s["mediane"] <= -8 and s["a_gauche"] >= 0.8 * s["dates"]
    b["133"] = all(q["dates"] >= 5 and q["mediane"] <= -5 for q in (b["vent_est"], b["vent_ouest"]))
    b["134"] = b["hasard"] <= 0.001 and all(abs(q["mediane"]) < abs(s["mediane"]) for q in rest.values() if q["dates"] >= 10)
    b["135"] = all(q["dates"] >= 10 and q["mediane"] <= -5 for q in pairs.values())
    b["apres_coup"] = afterwards(d, m)
    REPORT.write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return b


ORANGE, GREY, INK, SOFT, GRID = "#eb6834", "#8a8984", "#0b0b0b", "#52514e", "#e1e0d9"


def figure():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
    a = everything()
    e = gaps(a, 9)[0]
    x, new = pd.to_datetime(e.t), e.t < UNTIL
    fig, (one, two) = plt.subplots(1, 2, figsize=(13, 5.8), dpi=160, sharey=True, width_ratios=(1.9, 1))
    for ax in (one, two):
        ax.axhline(0, color=SOFT, lw=1.2, zorder=1)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
    one.scatter(x[new], e.ecart[new], s=56, color=ORANGE, edgecolor="white", lw=0.9, zorder=3, label=f"images neuves, {int(new.sum())} dates")
    one.scatter(x[~new], e.ecart[~new], s=50, facecolor="white", edgecolor=ORANGE, lw=1.8, zorder=3, label=f"images qui l'avaient désignée, {int((~new).sum())} dates")
    mid = float(e.ecart[new].median())
    one.hlines(mid, x[new].min(), x[new].max(), color=ORANGE, lw=2.5, zorder=2)
    one.legend(loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2, frameon=False, fontsize=11)
    one.set_title("La suspecte, date par date", loc="left", fontsize=13)
    rows = sorted(((k, gaps(a, k)[0].ecart.median()) for k in a.m.unique()), key=lambda r: r[1])
    for i, (k, v) in enumerate(rows):
        two.scatter(i, v, s=95, color=ORANGE if k == 9 else GREY, edgecolor="white", lw=0.9, zorder=3)
    two.text(0.6, rows[0][1], f"la suspecte\n{rows[0][1]:.0f}°".replace("-", "−"), va="center", weight="bold")
    two.set_xticks([])
    two.set_title("Les 17 machines du secteur, médiane", loc="left", fontsize=13)
    one.set_yticks([-40, -20, 0, 20, 40], ["40° à gauche", "20°", "comme\nles voisines", "20°", "40° à droite"])
    one.set_ylim(-48, 48)
    fig.text(0.02, 0.945, "Désert d'Atacama : cette éolienne est de travers depuis des années", fontsize=17, weight="bold")
    fig.text(0.02, 0.895, f"Écart avec ses quatre plus proches voisines. Trait : médiane des images neuves, {mid:.1f}°, du même côté {int((e.ecart[new] < 0).sum())} dates sur {int(new.sum())}.".replace("-", "−").replace(".5°", ",5°"), fontsize=12, color=SOFT)
    fig.text(0.02, 0.02, "Images CBERS-4A, INPE, CC BY 4.0, lues par l'outil. Règle écrite avant de lire les images neuves (essai 56 du projet Eolien). Rien n'a été mesuré au sol.", fontsize=9.5, color=SOFT)
    fig.subplots_adjust(left=0.105, right=0.985, top=0.81, bottom=0.17, wspace=0.05)
    fig.savefig(ROOT / "docs" / "chili_neuf.png")


def superposer(a):
    """Après coup, sans réseau pour la machine regardée : ses dates superposées, le vent des voisines mis en haut ; ce qui ne bouge jamais (le sol) est retiré."""
    import cv2
    import rasterio
    from rasterio.warp import transform
    d = pd.read_csv(READINGS)
    files, p, k, R = sorted((a.work / "atacama").glob("[0-9]*.tif")), d.drop_duplicates("m").set_index("m"), 5, 50
    times = sorted(d.t.unique())
    if len(files) != len(times):
        raise SystemExit("images incomplètes : relancer « lire »")
    pick, tiles = dict(zip(times, files, strict=True)), []
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    for m, name in ((9, "LA SUSPECTE"), (10, "voisine 1"), (13, "voisine 2"), (8, "voisine 3"), (12, "voisine 4")):
        wind, cut, out = gaps(d, m)[0].set_index("t").vent, [], []
        for t in wind.index:
            with rasterio.open(pick[t]) as s:
                (x,), (y,) = transform("EPSG:4326", s.crs, [p.lon[m]], [p.lat[m]])
                c, r = ~s.transform * (x, y)
                z = np.log(np.maximum(cv2.getRectSubPix(s.read(1).astype(np.float32), (2 * R + 1, 2 * R + 1), (float(c) - 0.5, float(r) - 0.5)), 1))
            cut.append((z - np.median(z)) / (1.48 * np.median(np.abs(z - np.median(z)))))
        cut = np.array(cut) - np.median(cut, 0)
        for z, w in zip(cut, wind, strict=True):
            g = cv2.GaussianBlur(z, (0, 0), 1.2)
            g[np.hypot(xx, yy) > 14] = -9
            j, i = np.unravel_index(g.argmax(), g.shape)  # le moyeu : le point le plus clair près du mât
            M = cv2.getRotationMatrix2D((float(i), float(j)), w if w < 180 else w - 180, k)
            M[:, 2] += [R * k * 0.8 - i, R * k * 0.8 - j]
            out.append(cv2.warpAffine(np.clip(z, 0, 4), M, (int(R * k * 1.6),) * 2, flags=cv2.INTER_CUBIC))
        z = np.mean(out, 0)[80:320, 80:320]
        z = cv2.resize((np.clip(z / np.percentile(z, 98.5), 0, 1) * 255).astype(np.uint8), (480, 480), interpolation=cv2.INTER_CUBIC)
        tiles.append((name, len(out), z))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK})
    fig, axes = plt.subplots(1, 5, figsize=(13, 3.9), dpi=160)
    for ax, (name, n, z) in zip(axes, tiles, strict=True):
        ax.imshow(z, cmap="gray", vmin=0, vmax=255)
        ax.axhline(240, xmin=0, xmax=0.16, color=ORANGE, lw=1.6)
        ax.axhline(240, xmin=0.84, xmax=1, color=ORANGE, lw=1.6)
        ax.set_title(f"{name}, {n} dates", fontsize=11, loc="left", weight="bold" if name.isupper() else "normal")
        ax.axis("off")
    fig.text(0.02, 0.93, "Des dizaines de dates superposées, le vent toujours en haut : le rotor de la suspecte penche", fontsize=15, weight="bold")
    fig.text(0.02, 0.03, "Repères orange : un rotor bien face au vent. Le sol, qui ne bouge pas, a été retiré. La direction du vent est celle des machines voisines.\nImages CBERS-4A, INPE, CC BY 4.0, modifiées. Vérification faite après coup (essai 56 du projet Eolien).", fontsize=9.5, color=SOFT)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.81, bottom=0.15, wspace=0.04)
    fig.savefig(ROOT / "docs" / "chili_superposition.png")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("lire", "juger", "figure", "superposer"))
    p.add_argument("--turbines", type=Path)
    p.add_argument("--work", type=Path, default=Path("cbers_chili"))
    p.add_argument("--processus", type=int, default=4)
    a = p.parse_args()
    if a.quoi == "lire":
        lire(a)
    elif a.quoi == "figure":
        figure()
    elif a.quoi == "superposer":
        superposer(a)
    else:
        print(json.dumps(judge(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
