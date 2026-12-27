"""Comptes du catalogue de données (docs/donnees.md) : combien d'éoliennes connues chaque source gratuite couvre-t-elle, et qu'y voit-on ?

Il faut turbines.parquet, les positions du monde entier (53_open_satellite.py machines --work catalogue). Relancé plus tard, le script trouve les nouveaux relevés.

  laser       tous les relevés du miroir ouvert de Flai : éoliennes couvertes, puis machines tirées au sort (points sur la machine, heure, photo du même instant)
              -> results/donnees_laser.csv
  satellite   images fines et gratuites : catastrophes suivies par Maxar puis Vantor, OpenAerialMap -> results/donnees_satellite.csv
"""

import argparse
import importlib
import io
import json
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from multiprocessing import get_context
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
L, E = importlib.import_module("59_laser_points"), importlib.import_module("49_laser_us_exam")
MAXAR = "https://codeload.github.com/opengeos/maxar-open-data/zip/refs/heads/master"
PROJECTIONS = {"epsg25829": 25829, "epsg25830": 25830, "epsg25831": 25831, "epsg4083": 4083, "BE/SPW": 3812, "BE/EODaS": 31370, "/CH/": 2056, "DE/LVGL": 25832, "/DE/": 25833,
               "/DK/": 25832, "/EE/": 3301, "/FI/": 3067, "/FR/": 2154, "/IE/": 29902, "/LT/": 3346, "/LU/": 2169, "/LV/": 3059, "/NL/": 28992, "PL/.*2018": 2177, "/PL/": 2180,
               "/SI/": 3794, "/UK/": 27700, "Coastal_VA": 32618, "/US/": 32617}  # les fichiers eux-mêmes ne la donnent pas
VANTOR = "https://vantor-opendata.s3.amazonaws.com/events/catalog.json"
OAM = "https://oin-hotosm-prod.s3.us-east-1.amazonaws.com/"
FIN = 0.75  # finesse demandée aux images satellite (m)


def dossiers(prefixe, niveaux):
    """Sous-dossiers d'un dossier du miroir, sur plusieurs niveaux."""
    if not niveaux:
        return [prefixe]
    r = L.us().get(L.SEAU, params={"list-type": 2, "delimiter": "/", "prefix": prefixe}).text
    return [q for p in re.findall(r"<CommonPrefixes><Prefix>([^<]+)", r) for q in dossiers(p, niveaux - 1)]


def emprises(d):
    """Projection, rectangle et nom de chaque fichier d'un relevé : lus dans son plan de masse, ou à défaut dans les noms de fichiers."""
    if d == f"data/{L.SOURCES['espagne'][0]}/":  # ce relevé n'a pas de plan de masse
        D, c = L.dalles("espagne"), L.SOURCES["espagne"][4]
        noms = [q.rsplit("/", 1)[1] for k in D.values() for q in k]
        return L.SOURCES["espagne"][1], np.array([(x, y, x + c, y + c) for (x, y), k in D.items() for _ in k], float), noms.__getitem__
    n, epsg = {k.rsplit(".", 1)[-1]: k for k in L.liste(d + "shp/")}, [e for p, e in PROJECTIONS.items() if re.search(p, d)]
    if not {"shp", "dbf"} <= set(n) or not epsg:
        return print("à compléter (projection ou plan de masse inconnu) :", d[5:-1], flush=True)
    shp, dbf = (L.us().get(L.SEAU + n[e]).content for e in ("shp", "dbf"))
    a = np.frombuffer(shp, np.uint8, offset=100)
    B = np.frombuffer(a[: len(a) // 136 * 136].reshape(-1, 136)[:, 12:44].tobytes(), "<f8").reshape(-1, 4)  # un rectangle de cinq points par fichier
    h, t = int.from_bytes(dbf[8:10], "little"), int.from_bytes(dbf[10:12], "little")

    def nom(i):
        m = re.search(r"[\w./()+ -]+?\.la[sz]", dbf[h + i * t : h + (i + 1) * t].decode("latin1"))
        return re.sub(r"(\.copc)?\.la[sz]$", ".copc.laz", m[0].strip().split("/")[-1]) if m else ""

    return epsg[0], B, nom


def couvertes(T, epsg, B):
    """Éoliennes à l'intérieur d'un fichier au moins, avec tous les fichiers que touche leur photo."""
    from scipy.spatial import cKDTree

    x0, y0, x1, y1 = *B[:, :2].min(0), *B[:, 2:].max(0)
    lon, lat = Transformer.from_crs(epsg, 4326, always_xy=True).transform([x0, x0, x1, x1, (x0 + x1) / 2, (x0 + x1) / 2], [y0, y1, y0, y1, y0, y1])
    T = T[T.lon.between(min(lon) - 0.5, max(lon) + 0.5) & T.lat.between(min(lat) - 0.5, max(lat) + 0.5)]
    if T.empty:
        return T.assign(x=0.0, y=0.0, fichiers=0)
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(T.lon.to_numpy(), T.lat.to_numpy())
    T = T.assign(x=x, y=y)
    c, h, X = (B[:, :2] + B[:, 2:]) / 2, (B[:, 2:] - B[:, :2]) / 2, T[["x", "y"]].to_numpy()
    F = []
    for p, v in zip(X, cKDTree(c).query_ball_point(X, h.max() + L.COTE / 2, p=np.inf)):
        e = np.abs(p - c[v]) - h[v]
        F.append([q for q, k in zip(v, (e <= L.COTE / 2).all(1)) if k] if (e <= 0).all(1).any() else [])
    return T.assign(fichiers=F)[[len(q) > 0 for q in F]]


def sonde(job):
    """Une machine tirée au sort : est-elle mesurable au laser, l'heure est-elle complète, et la photo cachée dans les couleurs est-elle du même instant ?"""
    work, w, voisines = job
    try:
        P = L.lire_dalles(w, L.SOURCES[w.source][1], w.source)
    except Exception as e:
        return dict(releve=w.source, erreur=repr(e)[:80])
    r = dict(releve=w.source, densite=len(P) / L.COTE**2)
    if len(P) < 1000:
        return r
    r |= dict(datee=float(P[:, 3].max() > 1e7), couleur=float(P[:, 4].std() > 0), mesurable=0.0)
    for c in L.couples(work, w, voisines, P):
        p = [q for q in E.passages(work / "pts" / f"{c['id']}.npy") if q["part"] >= E.PART and q["marge"] >= E.MARGE]
        if not p:
            continue
        r["mesurable"], az, j = 1.0, np.radians(p[0]["azimut"]), datetime.fromisoformat(c["jour"]).replace(tzinfo=UTC)
        if r["couleur"]:
            base = p[0]["cx"] - 2 * np.sin(az), p[0]["cy"] - 2 * np.cos(az)  # le mât, un peu en arrière du rotor
            t = [j + timedelta(minutes=3 * k) for k in range(80, 400)]
            h = 4 + 0.05 * int(np.argmax(E.shadow_scores(work / "ph" / f"{c['id']}.tif", w.lon, w.lat, p[0]["moyeu"], *base, t)))
            r["simultanee"] = max(r.get("simultanee", 0.0), float(min(abs(q["utc"] - h) for q in p) <= 1 / 6))
    return r


def laser(a):
    T = pd.read_parquet(a.work / "turbines.parquet")

    def compte(d):
        p = emprises(d)
        if p is None or not len(p[1]):
            return dict(releve=d[5:-1], fichiers=0, eoliennes=0), None
        epsg, B, nom = p
        V = couvertes(T, epsg, B)
        S = V[[L.role(x, y)[1] == "apprentissage" for x, y in zip(V.lon, V.lat)]] if len(V) >= a.seuil else V[:0]  # ni examen, ni réserve
        S = S.sample(min(a.sonde, len(S)), random_state=0)
        J, X = [], V[["x", "y"]].to_numpy()
        for w in S.to_dict("records"):
            v = X - [w["x"], w["y"]]
            v = v[(np.hypot(*v.T) > 8) & (np.hypot(*v.T) < 2 * L.NEAR)]
            J.append((a.work, SimpleNamespace(**w | dict(source=d[5:-1], case="", fichiers=" ".join(map(nom, w["fichiers"])))), v))
        return dict(releve=d[5:-1], fichiers=len(B), eoliennes=len(V)), (epsg, J)

    with ThreadPoolExecutor(8) as ex:
        D = [d for q in ex.map(lambda p: dossiers(p, 2), dossiers("data/", 1)) for d in q if not re.search(r"_(dem|slope|hillshade|classification)/$", d)]  # sans les produits dérivés
        R, J = zip(*ex.map(compte, D))
    for q in ("pts", "ph"):
        (a.work / q).mkdir(exist_ok=True)
    L.SOURCES |= {d[5:-1]: (d[5:-1], j[0]) for d, j in zip(D, J) if j}
    with ProcessPoolExecutor(a.processus, mp_context=get_context("fork")) as ex:  # les processus héritent de SOURCES
        S = pd.DataFrame(ex.map(sonde, [q for j in J if j for q in j[1]]))
    S.to_csv(a.work / "sondes.csv", index=False)
    g = S.groupby("releve")
    R = pd.DataFrame(R).set_index("releve").join(g.size().rename("sondees")).join(g[["densite"]].median().round(1)).join((g[["datee", "couleur", "mesurable", "simultanee"]].mean() * 100).round())
    R[R.eoliennes > 0].sort_values("eoliennes", ascending=False).to_csv(E.RESULTS / "donnees_laser.csv")
    print(len(R), "relevés ;", R[R.eoliennes >= a.seuil].sort_values("eoliennes", ascending=False).to_string())


def satellite(a):
    """Une ligne par lot d'images fines : vues d'une éolienne connue, machines différentes, finesse, dates et licence déclarée."""
    import shapely

    T = pd.read_parquet(a.work / "turbines.parquet")
    P, V = shapely.points(T.lon, T.lat), []

    def lire(u):
        r = L.us().get(u)
        try:
            return r and r.json()
        except ValueError:  # quelques fiches sont vides
            return None

    def ajouter(source, F):
        """F : (contour, lot, licence, finesse en m, date, image) de chaque image."""
        F = [f for f in F if f]
        i, j = shapely.STRtree([f[0] for f in F]).query(P, predicate="intersects")
        V.extend((source, T.id.iloc[p], *F[q][1:]) for p, q in zip(i, j))
        print(source, len(F), "images", flush=True)

    def contour(d, lot, licence):
        p = d["properties"]
        return shapely.from_geojson(json.dumps(d["geometry"])), lot, licence, p.get("gsd") or p.get("pan_gsd"), p.get("datetime"), p.get("catalog_id") or d.get("id")

    z = zipfile.ZipFile(io.BytesIO(L.us().get(MAXAR).content))
    ajouter("Maxar Open Data", [contour(d, Path(n).stem, "CC BY-NC 4.0") for n in z.namelist() if re.search(r"/datasets/[^/]+(?<!_union)\.geojson$", n)
                                for d in json.loads(z.read(n))["features"]])  # un fichier par catastrophe
    with ThreadPoolExecutor(32) as ex:
        C = [c for c in ex.map(lire, [k["href"] for k in lire(VANTOR)["links"] if k["rel"] == "child"]) if c]
        I = [(k["href"], c["id"], c["license"]) for c in C for k in c["links"] if k["rel"] == "item"]
        ajouter("Vantor Open Data", [contour(d, lot, lic) for d, (_, lot, lic) in zip(ex.map(lire, [q[0] for q in I]), I) if d])

        def oam(k):
            d = lire(OAM + L.quote(k))
            b, p = (d or {}).get("bbox"), (d or {}).get("properties") or {}
            if isinstance(b, list) and len(b) == 4:
                return shapely.box(*map(float, b)), f"{d.get('platform')}, {d.get('provider')}", p.get("license") or "non dite", d.get("gsd"), d.get("acquisition_start"), k

        seau, L.SEAU = L.SEAU, OAM  # même lecture page à page, autre dépôt
        K = [k for k in L.liste("") if k.endswith("_meta.json")]
        L.SEAU = seau
        ajouter("OpenAerialMap", ex.map(oam, K))
    V = pd.DataFrame(V, columns=["source", "machine", "lot", "licence", "finesse", "date", "image"]).drop_duplicates(["source", "machine", "image"])
    V["finesse"] = pd.to_numeric(V.finesse, errors="coerce")
    V["licence"] = V.licence.str.replace("CC-BY", "CC BY").str.replace("-4.0", " 4.0")
    V[V.finesse <= FIN].to_parquet(a.work / "vues_satellite.parquet", index=False)
    g = V[V.finesse <= FIN].groupby(["source", "lot", "licence"])
    R = g.agg(vues=("machine", "size"), eoliennes=("machine", "nunique"), finesse=("finesse", "median"), debut=("date", "min"), fin=("date", "max")).round(2).sort_values("vues", ascending=False)
    R.assign(debut=R.debut.str[:10], fin=R.fin.str[:10]).to_csv(E.RESULTS / "donnees_satellite.csv")
    print(R.head(30).to_string(), V[V.finesse <= FIN].groupby(["source", "licence"]).machine.agg(["size", "nunique"]).to_string(), sep="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["laser", "satellite"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--sonde", type=int, default=12, help="machines tirées au sort par relevé")
    ap.add_argument("--seuil", type=int, default=20, help="éoliennes couvertes au-dessous desquelles un relevé n'est pas sondé")
    ap.add_argument("--processus", type=int, default=8)
    a = ap.parse_args()
    globals()[a.etape](a)
