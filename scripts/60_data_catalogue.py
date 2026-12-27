"""Comptes du catalogue de données (docs/donnees.md) : combien d'éoliennes connues chaque source gratuite couvre-t-elle, et qu'y voit-on ?

Il faut turbines.parquet, les positions du monde entier (53_open_satellite.py machines --work catalogue). Relancé plus tard, le script trouve les nouveaux relevés.

  laser       tous les relevés du miroir ouvert de Flai : éoliennes couvertes, puis machines tirées au sort (points sur la machine, heure, photo du même instant)
              -> results/donnees_laser.csv
  canada      même chose pour le dépôt laser du Canada -> results/donnees_laser_canada.csv
  satellite   images fines et gratuites : catastrophes suivies par Maxar puis Vantor, OpenAerialMap. Un passage du satellite ne compte qu'une fois par machine, et
              seulement si l'image montre vraiment quelque chose à cet endroit -> results/donnees_satellite.csv
              Les vues satellite d'une machine déjà construite ce jour-là, d'après Global Renewables Watch -> data/satellite_vues.csv
"""

import argparse
import importlib
import io
import json
import re
import sqlite3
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
CANADA = "https://canelevation-lidar-point-clouds.s3.ca-central-1.amazonaws.com/pointclouds_nuagespoints/"
VANTOR = "https://vantor-opendata.s3.amazonaws.com/events/catalog.json"
OAM = "https://oin-hotosm-prod.s3.us-east-1.amazonaws.com/"
GRW = "https://github.com/microsoft/global-renewables-watch/releases/download/v1.0/wind_all_2024q2_v1.gpkg"
FIN = 0.75  # finesse demandée aux images satellite (m)
EXAMENS = ["data/real_labels_satellite.csv", "data/real_labels_oblique.csv", "data/gros_plan_jugements.csv", "results/monde_lectures.csv"]  # machines déjà annotées ou examinées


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


def resume(R, J, a, nom):
    """Sonde les machines tirées au sort, puis écrit une ligne par relevé."""
    for q in ("pts", "ph"):
        (a.work / q).mkdir(exist_ok=True)
    with ProcessPoolExecutor(a.processus, mp_context=get_context("fork")) as ex:  # les processus héritent de SOURCES
        S = pd.DataFrame(ex.map(sonde, J))
    S.to_csv(a.work / f"sondes_{nom}.csv", index=False)
    g = S.groupby("releve")
    R = pd.DataFrame(R).set_index("releve").join(g.size().rename("sondees")).join(g[["densite"]].median().round(1)).join((g[["datee", "couleur", "mesurable", "simultanee"]].mean() * 100).round())
    R[R.eoliennes > 0].sort_values("eoliennes", ascending=False).to_csv(E.RESULTS / f"donnees_{nom}.csv")
    print(len(R), "relevés ;", R[R.eoliennes >= a.seuil].sort_values("eoliennes", ascending=False).to_string())


def canada(a):
    """Le Canada a son propre dépôt, avec un plan unique de tous ses fichiers, en longitude et latitude."""
    import laspy
    import shapely

    z, n = zipfile.ZipFile(io.BytesIO(L.us().get(CANADA + "Index_LiDARtiles_tuileslidar.zip").content)), "Index_LiDARtiles_tuileslidar."
    debut, shp = np.frombuffer(z.read(n + "shx"), ">i4", offset=100).reshape(-1, 2)[:, 0].astype(int) * 2 + 8, np.frombuffer(z.read(n + "shp"), np.uint8)
    B = np.frombuffer(shp[(debut + 4)[:, None] + np.arange(32)].tobytes(), "<f8").reshape(-1, 4)
    dbf = np.frombuffer(z.read(n + "dbf"), np.uint8)
    h, t = (int.from_bytes(dbf[k : k + 2].tobytes(), "little") for k in (8, 10))
    T = pd.read_parquet(a.work / "turbines.parquet")
    T = T[T.lon.between(B[:, 0].min(), B[:, 2].max()) & T.lat.between(B[:, 1].min(), B[:, 3].max())]
    d = np.c_[L.COTE / 2 / 111320 / np.cos(np.radians(T.lat)), np.full(len(T), L.COTE / 2 / 111320)]  # demi-côté de la photo, en degrés
    X, arbre = T[["lon", "lat"]].to_numpy(), shapely.STRtree(shapely.box(*B.T))
    F = pd.DataFrame(arbre.query(shapely.box(*(X - d).T, *(X + d).T), predicate="intersects").T, columns=["w", "f"])  # tous les fichiers que touche la photo
    F["url"] = [re.search(r"https:\S+", dbf[h + k * t : h + (k + 1) * t].tobytes().decode("latin1"))[0] for k in F.f]
    F["releve"], F["dedans"] = "CA/" + F.url.str.split("/").str[-3:-1].str.join("/"), shapely.contains_xy(shapely.box(*B[F.f].T), X[F.w])
    F["dedans"] = F.groupby(["releve", "w"]).dedans.transform("any")
    F = F[F.dedans]
    R, J = [dict(releve=r, fichiers=g.f.nunique(), eoliennes=g.w.nunique()) for r, g in F.groupby("releve")], []
    print(F.w.nunique(), "éoliennes différentes", flush=True)
    for r in R:
        g = F[F.releve == r["releve"]].groupby("w").url.agg(" ".join)
        g = g[[L.role(*X[k])[1] == "apprentissage" for k in g.index]]  # ni examen, ni réserve
        if r["eoliennes"] < a.seuil or g.empty:
            continue
        with laspy.CopcReader.open(g.iloc[0].split()[0]) as f:
            c = f.header.parse_crs()
        L.SOURCES[r["releve"]] = (r["releve"], (c.sub_crs_list or [c])[0].to_epsg())
        V = np.c_[Transformer.from_crs(4326, L.SOURCES[r["releve"]][1], always_xy=True).transform(*X.T)]
        for k, u in g.sample(min(a.sonde, len(g)), random_state=0).items():
            v = V - V[k]
            v = v[(np.hypot(*v.T) > 8) & (np.hypot(*v.T) < 2 * L.NEAR)]
            J.append((a.work, SimpleNamespace(**T.iloc[k].to_dict() | dict(x=V[k, 0], y=V[k, 1], source=r["releve"], case="", fichiers=u)), v))
    resume(R, J, a, "laser_canada")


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
    L.SOURCES |= {d[5:-1]: (d[5:-1], j[0]) for d, j in zip(D, J) if j}
    resume(R, [q for j in J if j for q in j[1]], a, "laser")


def voisin(lon, lat, X, Y):
    """Distance (m) et rang de la position (lon, lat) la plus proche de chaque position (X, Y), partout sur Terre."""
    from scipy.spatial import cKDTree

    def espace(a, b):
        a, b = np.radians(np.asarray(a, float)), np.radians(np.asarray(b, float))
        return 6371000 * np.c_[np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)]

    return cKDTree(espace(lon, lat)).query(espace(X, Y))


def construites(V, work):
    """Dernier mois du trimestre de construction, ou rien si Global Renewables Watch ne connaît pas la machine. « 2017-12 » veut dire : déjà là fin 2017."""
    f = work / GRW.rsplit("/", 1)[1]
    if not f.exists():
        f.write_bytes(L.us().get(GRW).content)
    with sqlite3.connect(f"file:{f}?mode=ro", uri=True) as c:
        G = pd.read_sql("select construction_year an, construction_quarter trimestre, geom from wind_all_2024q2", c)
    X = np.frombuffer(b"".join(g[-16:] for g in G.geom), "<f8").reshape(-1, 2)
    d, i = voisin(*Transformer.from_crs(3857, 4326, always_xy=True).transform(*X.T), V.lon, V.lat)
    return [f"{a:.0f}-{3 * q:02.0f}" if e < 150 else "" for e, a, q in zip(d, G.an.to_numpy()[i], G.trimestre.to_numpy()[i])]


def montre(u, X):
    """L'image montre-t-elle quelque chose dans les 80 m autour de chaque position (lon, lat) ? Son cadre est souvent plus grand que son contenu."""
    import rasterio
    from rasterio.warp import transform
    from rasterio.windows import from_bounds

    options = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="25", GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="1")
    try:
        with rasterio.Env(**options), rasterio.open("/vsicurl/" + u) as d:
            n, c, r = min(d.count, 3), 40 if d.crs.is_projected else 40 / 111320, []
            for x, y in zip(*transform("EPSG:4326", d.crs, *np.transpose(X))):
                q = d.read(list(range(1, n + 1)), window=from_bounds(x - c, y - c, x + c, y + c, d.transform), out_shape=(n, 40, 40), boundless=True, fill_value=0)
                r.append(bool(((q > 0) & (q != d.nodata)).any(0).mean() > 0.9 and q.std() > 3))  # ni vide, ni aplat
            return r
    except Exception as e:
        print("image illisible :", u[-60:], repr(e)[:80], flush=True)
        return [None] * len(X)


def satellite(a):
    """Une ligne par lot d'images fines : passages au-dessus d'une éolienne connue, machines différentes, finesse, heure, dates et licence déclarée."""
    from urllib.parse import urljoin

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
        """F : (contour, lot, licence, finesse en m, date, passage, adresse) de chaque image."""
        F = [f for f in F if f]
        i, j = shapely.STRtree([f[0] for f in F]).query(P, predicate="intersects")
        V.extend((source, T.id.iloc[p], T.lon.iloc[p], T.lat.iloc[p], *F[q][1:]) for p, q in zip(i, j))
        print(source, len(F), "images", flush=True)

    def contour(d, lot, licence, u):
        p = d["properties"]
        return shapely.from_geojson(json.dumps(d["geometry"])), lot, licence, p.get("gsd") or p.get("pan_gsd"), p.get("datetime"), p.get("catalog_id") or d["id"], u

    z = zipfile.ZipFile(io.BytesIO(L.us().get(MAXAR).content))
    ajouter("Maxar Open Data", [contour(d, Path(n).stem, "CC BY-NC 4.0", d["properties"]["visual"]) for n in z.namelist() if re.search(r"/datasets/[^/]+(?<!_union)\.geojson$", n)
                                for d in json.loads(z.read(n))["features"]])  # un fichier par catastrophe
    with ThreadPoolExecutor(32) as ex:
        C = [c for c in ex.map(lire, [k["href"] for k in lire(VANTOR)["links"] if k["rel"] == "child"]) if c]
        I = [(k["href"], c["id"], c["license"]) for c in C for k in c["links"] if k["rel"] == "item"]
        ajouter("Vantor Open Data", [contour(d, lot, lic, urljoin(u, d["assets"]["visual"]["href"])) for d, (u, lot, lic) in zip(ex.map(lire, [q[0] for q in I]), I) if d])

        def oam(k):
            d = lire(OAM + L.quote(k))
            b, p = (d or {}).get("bbox"), (d or {}).get("properties") or {}
            if isinstance(b, list) and len(b) == 4:
                n = re.search(r"\b10[1-6]\w{13}\b", str(d.get("title")))  # numéro de passage Maxar : la même image est souvent déposée plusieurs fois
                return shapely.box(*map(float, b)), f"{d.get('platform')}, {d.get('provider')}", p.get("license") or "non dite", d.get("gsd"), d.get("acquisition_start"), \
                    n[0] if n else k, OAM + L.quote(k.replace("_meta.json", ".tif"))

        seau, L.SEAU = L.SEAU, OAM  # même lecture page à page, autre dépôt
        K = [k for k in L.liste("") if k.endswith("_meta.json")]
        L.SEAU = seau
        ajouter("OpenAerialMap", ex.map(oam, K))
        V = pd.DataFrame(V, columns=["source", "machine", "lon", "lat", "lot", "licence", "finesse", "date", "passage", "image"]).drop_duplicates(["machine", "image"])
        V["finesse"] = pd.to_numeric(V.finesse, errors="coerce")
        V = V[V.finesse <= FIN].reset_index(drop=True)
        G = [g for _, g in V.groupby("image")]
        V.loc[np.concatenate([g.index for g in G]), "pleine"] = pd.array([x for q in ex.map(lambda g: montre(g.image.iloc[0], g[["lon", "lat"]].to_numpy()), G) for x in q], "boolean")
    print(f"{len(V)} vues d'après le cadre des images ; {int((V.pleine == False).sum())} vides à l'endroit de la machine, {int(V.pleine.isna().sum())} illisibles", flush=True)  # noqa: E712
    V = V[V.pleine.fillna(False)].drop_duplicates(["machine", "passage"])  # Maxar et Vantor d'abord : eux donnent l'heure
    listes(V.drop(columns="pleine"), a.work)


def listes(V, work):
    """Écrit la liste des vues utiles et le bilan par lot."""
    V["heure"] = np.where(V.source == "OpenAerialMap", "jour seulement", "à la seconde")  # OpenAerialMap écrit une heure ronde, sans rapport avec le passage
    V["licence"] = V.licence.str.replace("CC-BY", "CC BY").str.replace("-4.0", " 4.0")
    V["date"] = V.date.str[:19].where(V.source != "OpenAerialMap", V.date.str[:10])
    V["construite"] = construites(V, work)
    X = pd.concat([pd.read_csv(f, usecols=["lon", "lat"]) for f in EXAMENS])
    V["deja_examinee"] = (voisin(X.lon, X.lat, V.lon, V.lat)[0] < 300).astype(int)
    V.to_parquet(work / "vues_satellite.parquet", index=False)
    U = V[(V.construite != "") & (V.date.str[:7] > V.construite) & ~V.lot.str.match("uav|aircraft")].round({"lon": 6, "lat": 6}).sort_values(["source", "date", "machine"])
    U[["machine", "lon", "lat", "source", "passage", "date", "heure", "finesse", "licence", "construite", "deja_examinee", "image"]].to_csv("data/satellite_vues.csv", index=False)
    g = ["source", "lot", "licence", "heure"]
    R = V.groupby(g).agg(vues=("machine", "size"), finesse=("finesse", "median"), debut=("date", "min"), fin=("date", "max"))
    R = R.join(U.groupby(g).machine.agg(vues_construite="size", eoliennes="nunique")).fillna(0).astype({"vues_construite": int, "eoliennes": int})
    R = R.round(2).sort_values(["vues_construite", "vues"], ascending=False)[["vues", "vues_construite", "eoliennes", "finesse", "debut", "fin"]]
    R.assign(debut=R.debut.str[:10], fin=R.fin.str[:10]).to_csv(E.RESULTS / "donnees_satellite.csv")
    print(R.head(30).to_string(), U.groupby(["heure", "licence"]).machine.agg(["size", "nunique"]).to_string(), sep="\n")
    print(f"{len(V)} passages, {V.machine.nunique()} machines ; déjà construites : {len(U)} passages, {U.machine.nunique()} machines, dont {U[U.deja_examinee == 1].machine.nunique()} déjà examinées")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["laser", "canada", "satellite"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--sonde", type=int, default=12, help="machines tirées au sort par relevé")
    ap.add_argument("--seuil", type=int, default=20, help="éoliennes couvertes au-dessous desquelles un relevé n'est pas sondé")
    ap.add_argument("--processus", type=int, default=8)
    a = ap.parse_args()
    globals()[a.etape](a)
