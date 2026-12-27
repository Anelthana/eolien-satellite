"""Troisième essai laser (docs/protocole_laser.md) : azimut laser, heure de la photo, lecture par eolien, comparaison.

Suite de 48_laser_us_data.py, dans le même dossier --work :

python scripts/49_laser_us_exam.py mesurer --work us                 # azimut de chaque passage laser -> results/laser_us_passages.csv
python scripts/49_laser_us_exam.py heure --work us                   # heure de la photo d'après l'ombre des mâts -> heures.csv
python scripts/49_laser_us_exam.py lire --work us --essai seule      # seule | complet | monde
python scripts/49_laser_us_exam.py comparer --work us                # -> results/laser_us.csv et tableau
"""

import argparse
import importlib
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, UTC
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
PART, MARGE, JEU = 0.6, 0.1, 4  # passage gardé ; avant et arrière jugés ; azimut stable (degrés), quand il a été vérifié
# réseaux, puis heure donnée à l'outil. Depuis le cinquième essai, « utc_vol » est l'heure exacte du passage de l'avion, et « utc » celle que donne l'ombre
ESSAIS = {"seule": (None, None), "complet": (None, "utc_vol"), "monde": ("models/monde", None), "ombre": (None, "utc"), "monde_complet": ("models/monde", "utc_vol"),
          "v140": ("runs/poids140", "utc_vol")}  # réseaux de la 1.4.0, à sortir de git comme indiqué dans PASSATION.md
RAYONS = [0, 15, 30, 99]
RESULTS = Path("results")
OLD = importlib.import_module("58_margins").OLD  # marges des versions 1.4.0 et 1.5.0


def turn(a, b):
    return (a - b + 180) % 360 - 180


def clean(P, sol):
    """Points de la machine : au-dessus de la mi-hauteur du moyeu et reliés à lui de proche en proche. Rend aussi l'altitude du moyeu."""
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    c = P[np.hypot(P[:, 0], P[:, 1]) < 12]
    if len(c) < 10:
        return P[:0], 0
    top = max(c[:, 2].max() + 2, c[:, 2].min() + 3.5)  # quatre tranches au moins, même si tous les points sont à la même hauteur
    n, e = np.histogram(c[:, 2], np.arange(c[:, 2].min() - 1, top, 1.0))
    zh = e[(np.convolve(n, np.ones(4), "same") * (e[:-1] - sol) ** 2).argmax()]
    Q = P[P[:, 2] - sol > 0.5 * (zh - sol)]
    if len(Q) > 3000:
        Q = Q[np.random.default_rng(0).choice(len(Q), 3000, replace=False)]
    T = cKDTree(Q[:, :3])
    part = connected_components(T.sparse_distance_matrix(T, max(3.0, 0.07 * (zh - sol) + 0.5)), False)[1]
    hub = (np.hypot(Q[:, 0], Q[:, 1]) < 12) & (abs(Q[:, 2] - zh) < 4)
    return (Q[part == np.bincount(part[hub]).argmax()], zh) if hub.any() else (P[:0], 0)


def fit(P, zh):
    """Plan des pales (azimut à 180° près, inclinaison comprise), puis arrière : le côté où la nacelle dépasse le plus de ce plan."""
    from scipy.optimize import minimize

    X = P if len(P) <= 1500 else P[np.random.default_rng(0).choice(len(P), 1500, replace=False)]
    dz = X[:, 2] - zh
    m = np.median(X[abs(dz) < 4][:, :2], 0)
    d = X[:, :2] - m
    r = np.hypot(np.hypot(*d.T), dz)
    L = np.percentile(r, 98)
    e = max(0.35, 0.03 * L)
    mast = (np.hypot(*d.T) < 0.12 * L) & (dz < -0.08 * L)
    w = np.clip(r / L - 0.12, 0, 1) * ~mast  # les bouts de pale pèsent le plus
    if (w > 0).sum() < 12:
        return None

    def loss(p):
        u = d @ np.array([np.sin(p[0]), np.cos(p[0])]) - p[1] + np.tan(p[2]) * dz
        return 20 * max(0, abs(p[2]) - 0.16) - (w * np.exp(-((u / e) ** 2))).sum() / w.sum()

    G = sorted((loss((a, o, t)), a, o, t) for a in np.radians(np.arange(0, 180, 4)) for o in np.arange(-0.3 * L, 0.31 * L, e) for t in (-0.09, 0, 0.09))
    step = np.array([[0, 0, 0], [0.05, 0, 0], [0, e, 0], [0, 0, 0.05]])
    opt = dict(xatol=1e-4, fatol=1e-5, maxiter=250)
    z = min((minimize(loss, q[1:], method="Nelder-Mead", options=dict(initial_simplex=np.array(q[1:]) + step, **opt)) for q in G[:4]), key=lambda z: z.fun)
    a, o, t = z.x
    u, y = d @ np.array([np.sin(a), np.cos(a)]) - o, d @ np.array([np.cos(a), -np.sin(a)])
    flat = abs(dz) < 0.08 * L
    j = flat & (abs(u) > 0.05 * L) & (abs(y) < 0.4 * L)
    axis = np.median(y[j if j.sum() >= 5 else flat]) if flat.any() else 0
    n = u[(abs(y - axis) < 0.09 * L) & (dz > -0.06 * L) & (dz < 0.1 * L)]
    if len(n) < 8:
        return None
    back, front = -np.percentile(n, 4), np.percentile(n, 96)
    if front > back:
        a, o, t, back, front = a + np.pi, -o, -t, front, back
    out = dict(azimut=np.degrees(a) % 360, part=-z.fun, marge=(back - max(front, 0)) / L, bascule=np.degrees(t), rayon=L, cx=m[0] + o * np.sin(a), cy=m[1] + o * np.cos(a))
    return {k: round(float(v), 2 if k in ("part", "marge") else 1) for k, v in out.items()}


def valables(p):
    return p[(p.part >= PART) & (p.marge >= MARGE) & (p.get("jeu", 0) <= JEU)]


def passages(f, tirages=0):
    """``jeu`` : de combien l'azimut bouge (écart quadratique) quand il est refait sur des points retirés au sort."""
    X, rng = np.load(f), np.random.default_rng(0)
    (sol, _, _, j0), X = X[0], X[1:][np.argsort(X[1:, 3])]
    L = []
    for p in np.split(X, np.where(np.diff(X[:, 3]) > 10)[0] + 1):
        Q, zh = clean(p, sol) if len(p) >= 25 else (p[:0], 0)
        r = fit(Q, zh) if len(Q) >= 25 else None
        if r:
            L.append(dict(id=f.stem, utc=round((p[:, 3].mean() - j0) / 3600, 3), points=len(Q), moyeu=round(zh - sol, 1), **r))
            if tirages and r["part"] >= PART and r["marge"] >= MARGE:
                b = [fit(Q[rng.integers(0, len(Q), len(Q))], zh) for _ in range(tirages)]
                L[-1]["jeu"] = round(float(np.sqrt(np.mean([turn(q["azimut"], r["azimut"]) ** 2 if q else 180**2 for q in b]))), 2)
    return L


def mesurer(a):
    with ProcessPoolExecutor() as p:
        L = [r for q in p.map(partial(passages, tirages=a.jeu), sorted((a.work / "pts").glob("*.npy")), chunksize=8) for r in q]
    pd.DataFrame(L).to_csv(RESULTS / f"{a.nom}_passages.csv", index=False)


def shadow_scores(f, lon, lat, moyeu, bx, by, times):
    """Pour chaque instant : contraste entre l'ombre calculée du mât et le sol de part et d'autre."""
    import rasterio
    from pyproj import Transformer
    from scipy.ndimage import map_coordinates

    from eolien.sun import sun

    with rasterio.open(f) as s:
        im, T, inv = s.read().astype(float).mean(0), Transformer.from_crs(4326, s.crs, always_xy=True), ~s.transform
    x0, y0 = T.transform(lon, lat)
    xn, yn = T.transform(lon, lat + 1e-3)
    g = np.arctan2(xn - x0, yn - y0)  # le nord de la grille n'est pas tout à fait le nord vrai
    S = []
    for t in times:
        az, el = sun(t, lon, lat)[:2]
        if el < 8:
            S.append(-99.0)
            continue
        b, length = np.radians(az + 180), min(moyeu / np.tan(np.radians(el)), 130)
        u = np.arange(0.25 * length, 0.95 * length, 0.6)

        def grey(k, b=b, u=u):
            e, n = bx + u * np.sin(b) + k * np.cos(b), by + u * np.cos(b) - k * np.sin(b)
            c, r = inv * (x0 + e * np.cos(g) + n * np.sin(g), y0 - e * np.sin(g) + n * np.cos(g))
            return map_coordinates(im, [r - 0.5, c - 0.5], order=1, mode="nearest")

        S.append(np.clip(np.minimum(grey(4), grey(-4)) - grey(0), -15, 25).mean())
    return S


def heure(a):
    """Heure commune aux machines voisines (1,2 km), pesées par leur hauteur."""
    from scipy.spatial import cKDTree

    d, t, L, S = pd.read_csv(RESULTS / f"{a.nom}_passages.csv"), pd.read_csv(a.work / "couples.csv").drop_duplicates("id").set_index("id"), [], []
    for i, g in d.groupby("id"):
        if not (a.work / "ph" / f"{i}.tif").exists():
            continue
        q = valables(g)
        q = q if len(q) else g
        az, over = np.radians(q.azimut), 0.035 * q.rayon.median() + 1  # le mât est un peu en arrière du rotor
        base = np.median(q.cx - over * np.sin(az)), np.median(q.cy - over * np.cos(az))
        w = t.loc[i]
        t0 = datetime.fromisoformat(w.jour).replace(tzinfo=UTC) + timedelta(hours=a.debut)
        S.append(shadow_scores(a.work / "ph" / f"{i}.tif", w.lon, w.lat, q.moyeu.median(), *base, [t0 + timedelta(minutes=3 * k) for k in range(220)]))
        L.append((i, w.lon, w.lat, w.jour, q.moyeu.median()))
    m, S = pd.DataFrame(L, columns=["id", "lon", "lat", "jour", "moyeu"]), np.array(S)
    xy = np.c_[m.lon * np.cos(np.radians(m.lat)), m.lat] * 111.2
    near = [[k for k in n if m.jour[k] == j] for j, n in zip(m.jour, cKDTree(xy).query_ball_point(xy, 1.2))]
    m["utc"] = [round(a.debut + 0.05 * (S[n] * m.moyeu.to_numpy()[n, None]).sum(0).argmax(), 2) for n in near]
    for q in a.fixe:  # jour=heure : relevée à l'œil quand les ombres se perdent dans la forêt
        m.loc[m.jour == q.split("=")[0], "utc"] = float(q.split("=")[1])
    if a.vol:
        proche = [p[abs(p - u).argmin()] for u, p in ((u, d.utc[d.id == i].to_numpy()) for i, u in zip(m.id, m.utc))]
        m["utc_vol"] = np.where(abs(proche - m.utc) <= 1 / 6, proche, m.utc)
    m.to_csv(a.work / "heures.csv", index=False)


def ouvrir(models):
    from eolien.engine import Engine

    global ENGINE
    ENGINE = Engine(models, threads=1) if models else Engine(threads=1)


def lecture(q):
    """Une photo lue seule. ``ancienne`` : la marge qu'elle aurait eue avant la refonte de décembre 2026 (docs/protocole_marges.md)."""
    from eolien.fusion import Interval
    from eolien.pipeline import Settings, _apart, process_scene

    f, w, shadow = q
    u = w.get(shadow or "utc", w["utc"])
    j, h = datetime.fromisoformat(w["jour"]) + timedelta(days=u // 24), u % 24  # au Japon, la matinée commence la veille en UTC
    s = Settings(use_context=False, use_shadow=bool(shadow), **(dict(acquired=f"{j:%Y-%m-%d}T{int(h):02d}:{int(h % 1 * 60):02d}:00Z") if shadow else {}))
    r = process_scene(str(f), [dict(id="0", lon=w["lon"], lat=w["lat"])], ENGINE, s)[0][0]
    if r["confidence"] is None:
        return w["id"], r["status"], r["yaw_deg"], r["half_width_90_deg"], r["reasons"], None, None
    old = OLD["seule" if r["read_from"] != "machine+ombre" or _apart(r, s) else "double"]
    return w["id"], r["status"], r["yaw_deg"], r["half_width_90_deg"], r["reasons"], float(Interval(*old)(r["confidence"])), round(r["confidence"], 5)


def lire(a):
    (models, shadow), tags = ESSAIS[a.essai], pd.read_csv(a.work / "eoliennes.csv").set_index("id").tags
    J = [(a.work / "ph" / f"{w['id']}.tif", w, shadow) for w in pd.read_csv(a.work / "heures.csv").to_dict("records") if "vertical_axis" not in str(tags[w["id"]])]
    with ProcessPoolExecutor(initializer=ouvrir, initargs=(models,)) as p:
        L = list(p.map(lecture, J, chunksize=4))
    pd.DataFrame(L, columns=["id", "statut", "lu", "marge90", "motifs", "ancienne", "nettete"]).to_csv(a.work / f"lu_{a.essai}.csv", index=False)


def resume(d, e):
    ok = d[d[f"statut_{e}"] == "ok"]
    x = ok[f"ecart_{e}"].abs()
    return dict(machines=len(d), acceptees=len(ok), mediane=round(x.median(), 1), plus_de_30=(x > 30).sum(), plus_de_60=(x > 60).sum(), inversions=(x > 90).sum(),
                sous_marge=round((x <= ok[f"marge90_{e}"]).mean(), 2))


def comparer(a):
    p, h, L = pd.read_csv(RESULTS / f"{a.nom}_passages.csv"), pd.read_csv(a.work / "heures.csv").set_index("id"), []
    p = valables(p)
    for i, g in p[p.id.isin(h.index)].groupby("id"):
        dt = abs(g.utc - h.utc[i]) * 60
        q = g[dt <= dt.min() + 3]  # le ou les passages les plus proches de la photo
        m = np.degrees(np.angle(np.exp(1j * np.radians(q.azimut)).mean())) % 360
        L.append(dict(id=i, jour=h.jour[i], lon=h.lon[i], lat=h.lat[i], rayon=g.rayon.median(), moyeu=g.moyeu.median(), photo_utc=h.utc[i],
                      minutes=round(dt.min()), laser=round(m, 1), etalement=round(np.abs(turn(q.azimut, m)).max(), 1)))
    d = pd.DataFrame(L)
    faits = [e for e in ESSAIS if (a.work / f"lu_{e}.csv").exists()]
    for e in faits:
        r = pd.read_csv(a.work / f"lu_{e}.csv")[["id", "statut", "lu", "marge90"]]
        d = d.merge(r.rename(columns=lambda c, e=e: c if c == "id" else f"{c}_{e}"), on="id")
        d[f"ecart_{e}"] = turn(d[f"lu_{e}"], d.laser).round(1)
        d[f"lu_{e}"] = d[f"lu_{e}"].round(1)
    d.to_csv(RESULTS / f"{a.nom}.csv", index=False)
    d = d[d.etalement <= 10]
    for e in faits:
        T = {f"{j} rayon {k}": resume(g, e) for (j, k), g in d.groupby(["jour", pd.cut(d.rayon, RAYONS, right=False)], observed=True)}
        T |= {f"{j} {k} min": resume(g, e) for (j, k), g in d.groupby(["jour", pd.cut(d.minutes, [0, 10, 60, 120, 999], right=False)], observed=True)}
        print(e, pd.DataFrame(T).T.to_string(), sep="\n")
    q = p.merge(p, on="id").query("utc_y > utc_x")
    e = turn(q.azimut_x, q.azimut_y).abs()
    print("laser contre laser", e.groupby(pd.cut((q.utc_y - q.utc_x) * 60, [0, 1, 10, 20, 40]), observed=True).describe(percentiles=[0.5, 0.9]).round(1).to_string(), sep="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["mesurer", "heure", "lire", "comparer"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--essai", choices=list(ESSAIS), default="seule")
    ap.add_argument("--fixe", nargs="*", default=[], help="jour=heure UTC décimale, relevée à l'œil")
    ap.add_argument("--nom", default="laser_us", help="début du nom des fichiers écrits dans results/ (laser_estonie : quatrième essai)")
    ap.add_argument("--vol", action="store_true", help="heure : photo et laser du même avion ; à 10 minutes au plus, l'heure exacte du passage remplace celle de l'ombre")
    ap.add_argument("--jeu", type=int, default=0, help="mesurer : nombre de tirages pour vérifier la stabilité de l'azimut (8 au cinquième essai)")
    ap.add_argument("--debut", type=float, default=14, help="première heure UTC essayée pour la photo ; les 11 suivantes le sont aussi")
    a = ap.parse_args()
    globals()[a.etape](a)
