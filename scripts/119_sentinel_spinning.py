"""Une éolienne tourne-t-elle quand Sentinel-2 passe ? Un seul passage, face aux capteurs de trois parcs britanniques (docs/protocole_solutions.md, essai 44)

    python scripts/119_sentinel_spinning.py passages --capteurs D --work T                    # passages de Sentinel-2 et état de chaque machine à cette minute
    python scripts/119_sentinel_spinning.py lire --parc pen --work T [--part 0/4]             # vignettes ; pen, kel ou towie
    python scripts/119_sentinel_spinning.py mesurer --parc pen --work T                       # 21 mesures par passage -> results/sentinel_tourne_pen.csv
    python scripts/119_sentinel_spinning.py regler                                            # Penmanshiel seul, sans image -> results/sentinel_tourne_modele.json
    python scripts/119_sentinel_spinning.py juger                                             # Kelmarsh et Hill of Towie, sans image -> results/sentinel_tourne_bilan.json

Capteurs : les fichiers de scripts/101_farm_sensors.py (CC BY 4.0). Images : Sentinel-2 L2A, Copernicus, copie ouverte d'Amazon, sans compte.
L'idée : les couleurs de Sentinel-2 sont prises à une seconde d'écart au plus. Des pales immobiles y sont au même endroit, donc blanches ; des pales qui tournent, non.
"""
import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODEL, REPORT = (ROOT / "results" / f"sentinel_tourne_{n}.json" for n in ("modele", "bilan"))
STAC = "https://earth-search.aws.element84.com/v1/search"
FARMS = dict(kel=("Kelmarsh", 2050), pen=("Penmanshiel", 2050), towie=("Hill of Towie", 2300))  # nom, puissance (kW)
YEARS, CLOUDS, HALF = range(2016, 2027), 70, 16  # nuages de l'image entière (%) ; demi-côté d'une vignette (pixels de 10 m)
BEFORE, AFTER = pd.Timedelta("25min"), pd.Timedelta("15min")
OFF, RUN, WIND = 5, 0.03, 5  # arrêt : 5 kW au plus ; marche : 3 % de la puissance au moins ; vent (m/s) où un arrêt est anormal
BAD = (0, 1, 3, 8, 9, 10)  # classes de sol de Sentinel-2 : vide, défaut, ombre de nuage, nuages
BANDS = ("blue", "green", "red", "nir")
DATES, CLEAR = 16, 0.7  # dates du même lieu qui font le fond ; ressemblance minimale au fond, sinon la vue est voilée
FALSE = 0.05  # part de passages en marche au-dessus du seuil, à Penmanshiel
COLS = ["pic3", "pic8", "max3", "blanc", "snr", "tb", "tg", "tr", "tn", "b_r", "g_n", "c01", "c12", "c02", "c03", "c23", "allonge", "etendue", "dec_br", "sombre", "surface"]
SOFT = ["pic3", "pic8", "max3", "snr", "tb", "tg", "tr", "tn", "sombre"]  # éclats : en logarithme


def machines(k):
    m = pd.read_csv(ROOT / "data" / "parcs_britanniques.csv")
    return m[m.parc == FARMS[k][0]].reset_index(drop=True)


def table(k):
    return pd.read_csv(ROOT / "results" / f"sentinel_tourne_{k}.csv", parse_dates=["heure"])


def search(lon, lat, spans, clouds=CLOUDS):
    """Passages de Sentinel-2 sur un point, un seul par survol ; « spans » : couples (début, fin) de dates."""
    import requests

    def ask(span):
        q = dict(collections=["sentinel-2-l2a"], intersects=dict(type="Point", coordinates=[lon, lat]), datetime=f"{span[0]}T00:00:00Z/{span[1]}T23:59:59Z", limit=250, query={"eo:cloud_cover": {"lt": clouds}})
        for wait in (3, 10, 30, None):
            try:
                r = requests.post(STAC, json=q, timeout=60, headers={"User-Agent": "eolien-research/1.0"})
                r.raise_for_status()
                return [dict(scene=f["id"], heure=f["properties"]["datetime"], soleil=f["properties"]["view:sun_elevation"], **{b: f["assets"][b]["href"] for b in (*BANDS, "scl")}) for f in r.json()["features"]]
            except requests.RequestException:
                if wait is None:
                    raise
                time.sleep(wait)

    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(ask, spans))
    d = pd.DataFrame([r for p in parts for r in p])
    d["heure"] = pd.to_datetime(d.heure, format="ISO8601").dt.tz_localize(None).astype("datetime64[ns]")
    d = d.sort_values("heure", ignore_index=True)
    return d[~(d.heure.diff() < pd.Timedelta("2min"))].reset_index(drop=True)  # même passage livré en deux carreaux


def scenes(k):
    m = machines(k)
    return search(m.lon.mean(), m.lat.mean(), [(f"{y}-{a}", f"{y}-{b}") for y in YEARS for a, b in (("01-01", "06-30"), ("07-01", "12-31"))])


def passages(a):
    """L'état d'une machine : tous les relevés de 10 minutes, de 25 minutes avant à 15 minutes après le passage."""
    for k, (_, power) in FARMS.items():
        s = scenes(k)
        s.to_parquet(a.work / f"passages_{k}.parquet")
        d = pd.concat([pd.read_parquet(f, columns=["id", "t", "ws", "p", "pitch"]) for f in sorted(a.capteurs.glob(f"{k}_*.parquet"))])
        d["t"] = pd.to_datetime(d.t).astype("datetime64[ns]")
        d = d.dropna(subset=["p"]).drop_duplicates(["id", "t"]).set_index("t").sort_index()
        out = []
        for name, g in d.groupby("id"):
            for r in s.itertuples():
                w = g.loc[r.heure - BEFORE:r.heure + AFTER]
                if len(w) >= 3:
                    past = g.loc[r.heure - pd.Timedelta("30D"):r.heure]
                    on = past.index[(past.p > OFF).to_numpy()]
                    state = "arret" if w.p.max() <= OFF else "marche" if w.p.min() >= RUN * power else "entre"
                    out.append(dict(id=name, scene=r.scene, heure=r.heure, soleil=round(r.soleil, 1), etat=state, vent=round(w.ws.mean(), 2), pale=round(w.pitch.median(), 1), arret_h=round((r.heure - on.max()).total_seconds() / 3600, 1) if len(on) else 720.0))
        e = pd.DataFrame(out)
        e.to_parquet(a.work / f"etats_{k}.parquet")
        print(k, len(s), "passages", e.etat.value_counts().to_dict(), flush=True)


def crop(d, c, w, r):
    """Un seul morceau pour toutes les machines, puis une vignette pour chacune."""
    from rasterio.windows import Window
    c, w = np.floor(c).astype(int), np.floor(w).astype(int)
    q = d.read(1, window=Window(c.min() - r, w.min() - r, np.ptp(c) + 2 * r + 1, np.ptp(w) + 2 * r + 1), boundless=True)
    c, w = c - c.min(), w - w.min()
    return np.stack([q[j:j + 2 * r + 1, i:i + 2 * r + 1] for i, j in zip(c, w)])


def chips(r, lon, lat):
    """Vignettes d'un passage : (rang de la machine, image à quatre bandes), ou le texte de l'erreur."""
    import rasterio
    from pyproj import Transformer
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", GDAL_CACHEMAX="256")
    try:
        with rasterio.open(r.scl) as d:
            x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(lon, lat)
            ok = np.flatnonzero(~np.isin(crop(d, *(~d.transform * (x, y)), 1), BAD).any((1, 2)))
        if not len(ok):
            return []
        im = []
        for b in BANDS:
            with rasterio.open(getattr(r, b)) as d:
                im.append(crop(d, *(~d.transform * (x, y)), HALF))
        im = np.stack(im, 1)
        return [(j, im[j]) for j in ok if (im[j] > 0).all()]
    except rasterio.errors.RasterioError as e:
        return str(e)


def lire(a):
    part, parts = map(int, a.part.split("/"))
    m, seen = machines(a.parc), set(pd.read_parquet(a.work / f"etats_{a.parc}.parquet").scene)
    s = pd.read_parquet(a.work / f"passages_{a.parc}.parquet")
    s = s[s.scene.isin(seen)].iloc[part::parts]
    with ThreadPoolExecutor(16) as ex:
        got = list(ex.map(lambda r: chips(r, m.lon.to_numpy(), m.lat.to_numpy()), s.itertuples()))
    rows = [(m.id[j], r.scene, im) for r, g in zip(s.itertuples(), got) if not isinstance(g, str) for j, im in g]
    np.savez_compressed(a.work / f"vignettes_{a.parc}_{part}.npz", id=[q[0] for q in rows], scene=[q[1] for q in rows], im=[q[2] for q in rows])
    print(a.parc, a.part, len(s), "passages", len(rows), "vignettes", sum(isinstance(g, str) for g in got), "erreurs")


YY, XX = np.mgrid[-HALF:HALF + 1, -HALF:HALF + 1]
FAR = np.hypot(XX, YY)
CORE, LAND, MID = FAR <= 5.5, FAR > 7, FAR <= 4


def residues(d, im, never=None):
    """Chaque vignette, moins le même lieu aux dates voisines (médiane de 16, jamais celles marquées ``never``), ajusté bande par bande sur le sol autour. Rend aussi la ressemblance au fond."""
    out, like = np.zeros_like(im), np.zeros(len(im))
    for w in d.groupby("id").indices.values():
        day, year = d.heure.to_numpy()[w].astype("datetime64[D]").astype(int), d.heure.dt.day_of_year.to_numpy()[w]
        flat = im[w][:, :, LAND]
        mean, sd = flat.mean(2)[..., None, None], flat.std(2)[..., None, None] + 1
        norm = (im[w] - mean) / sd
        usual = np.median(norm[:, :, LAND], 0)
        fine = (norm[:, :, LAND] * usual).mean((1, 2)) / (usual ** 2).mean() >= 0.3
        if never is not None:
            fine &= ~never[w]
        for i in range(len(w)):
            gap = np.abs((year - year[i] + 182) % 365 - 182) + np.abs(day - day[i]) / 12
            gap[(np.arange(len(w)) == i) | ~fine] = 1e9
            back, r = np.median(norm[np.argsort(gap)[:DATES]], 0), []
            for k in range(len(BANDS)):
                x = np.c_[back[k][LAND], np.ones(LAND.sum())]
                a, b = np.linalg.lstsq(x, im[w[i], k][LAND], rcond=None)[0]
                out[w[i], k] = im[w[i], k] - a * back[k] - b
                r.append(np.corrcoef(back[k][LAND], im[w[i], k][LAND])[0, 1])
            like[w[i]] = np.mean(r)
    return out, like


def top(q, n):
    return np.sort(q[CORE])[-n:].mean()


def features(x):
    f, low, high = {}, x[:3].min(0), x[:3].max(0)
    f["pic3"], f["pic8"], f["max3"] = top(low, 3), top(low, 8), top(high, 3)
    f["blanc"] = f["pic3"] / max(f["max3"], 50)
    f["snr"] = f["pic3"] / (1.48 * np.median(np.abs(x[:3, LAND]), 1) + 1).mean()
    f["tb"], f["tg"], f["tr"], f["tn"] = (top(q, 4) for q in x)
    f["b_r"] = (f["tb"] - f["tr"]) / (abs(f["tb"]) + abs(f["tr"]) + 50)
    f["g_n"] = (f["tg"] - f["tn"]) / (abs(f["tg"]) + abs(f["tn"]) + 50)
    for i, j in ((0, 1), (1, 2), (0, 2), (0, 3), (2, 3)):
        f[f"c{i}{j}"] = np.corrcoef(x[i][CORE], x[j][CORE])[0, 1]
    p = np.clip(low, 0, None) * CORE
    s = p.sum() + 1
    cx, cy = (p * XX).sum() / s, (p * YY).sum() / s
    a, b, c = (p * (XX - cx) ** 2).sum() / s, (p * (YY - cy) ** 2).sum() / s, (p * (XX - cx) * (YY - cy)).sum() / s
    f["allonge"], f["etendue"] = np.hypot(a - b, 2 * c) / (a + b + 0.1), a + b
    u = [np.clip(x[k], 0, None) * MID for k in (0, 2)]
    (bx, by), (rx, ry) = (((q * XX).sum() / (q.sum() + 1), (q * YY).sum() / (q.sum() + 1)) for q in u)
    f["dec_br"] = np.hypot(bx - rx, by - ry)
    f["sombre"], f["surface"] = -np.sort(high[CORE])[:4].mean(), (low[CORE] > 0.5 * f["pic3"]).sum()
    return f


def mesurer(a):
    parts = [np.load(f) for f in sorted(a.work.glob(f"vignettes_{a.parc}_*.npz"))]
    d = pd.DataFrame({c: np.concatenate([p[c] for p in parts]) for c in ("id", "scene")})
    im = np.concatenate([p["im"] for p in parts]).astype("float32")
    d = d.merge(pd.read_parquet(a.work / f"etats_{a.parc}.parquet"), on=["id", "scene"], how="left")
    d["heure"] = pd.to_datetime(d.scene.str.split("_").str[2]).where(d.heure.isna(), d.heure)  # sans capteur ce jour-là : sert seulement de fond
    x, d["fond"] = residues(d, im)
    d = pd.concat([d, pd.DataFrame([features(q) for q in x])], axis=1)
    d = d[d.etat.notna()].sort_values(["heure", "id"])
    for c in ["fond", *COLS]:
        d[c] = [float(f"{v:.4g}") for v in d[c]]
    d["heure"] = d.heure.dt.strftime("%Y-%m-%dT%H:%M:%S")
    d.to_csv(ROOT / "results" / f"sentinel_tourne_{a.parc}.csv", index=False)
    print(a.parc, len(d), "vues,", int((d.fond > CLEAR).sum()), "nettes")


def inputs(d):
    x = d[COLS].to_numpy(float)
    for c in SOFT:
        j = COLS.index(c)
        x[:, j] = np.sign(x[:, j]) * np.log1p(np.abs(x[:, j]))
    return x


def fit(x, y, ridge=1.0):
    """Régression logistique, les deux états pesant autant, par la méthode de Newton."""
    mu, sd = x.mean(0), x.std(0) + 1e-6
    z, w = np.c_[(x - mu) / sd, np.ones(len(x))], np.zeros(x.shape[1] + 1)
    load = np.where(y, (~y).sum() / y.sum(), 1.0) / len(y)
    pull = np.r_[np.full(x.shape[1], 2 * ridge / len(y)), 1e-9]
    for _ in range(50):
        p = 1 / (1 + np.exp(-z @ w))
        step = np.linalg.solve((z * (load * p * (1 - p))[:, None]).T @ z + np.diag(pull), z.T @ (load * (p - y)) + pull * w)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return dict(moyenne=mu.tolist(), ecart=sd.tolist(), poids=w.tolist())


def score(model, x):
    return np.c_[(x - np.array(model["moyenne"])) / np.array(model["ecart"]), np.ones(len(x))] @ np.array(model["poids"])


def clear(d):
    return d[(d.fond > CLEAR) & d.etat.isin(["arret", "marche"])].reset_index(drop=True)


def auc(a, b):
    """Part des couples (arrêtée, en marche) où l'arrêtée a la note la plus haute."""
    a, b = np.asarray(a), np.asarray(b)
    return float(((a[:, None] > b).mean() + (a[:, None] >= b).mean()) / 2) if len(a) and len(b) else None


def regler():
    d = clear(table("pen"))
    x, y = inputs(d), (d.etat == "arret").to_numpy()
    quarter, side = pd.factorize(d.heure.dt.to_period("Q").astype(str))[0] % 5, pd.factorize(d.id)[0] % 2
    d["note"] = 0.0
    for q in range(5):
        for h in range(2):  # chaque machine est notée par un calcul qui n'a vu ni elle, ni ce trimestre
            here, there = (quarter == q) & (side == h), (quarter != q) & (side != h)
            d.loc[here, "note"] = score(fit(x[there], y[there]), x[here])
    model = dict(mesures=COLS, **fit(x, y), seuil=float(np.quantile(d.note[~y], 1 - FALSE)))
    model["a_penmanshiel"] = tally(d, model["seuil"])
    MODEL.write_text(json.dumps(model, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(model["a_penmanshiel"], ensure_ascii=False, indent=1))


def tally(d, limit):
    windy = d[d.vent >= WIND]
    a, b, low = windy[windy.etat == "arret"].note, windy[windy.etat == "marche"].note, d[(d.vent < WIND) & (d.etat == "arret")].note
    pairs = [(auc(g[g.etat == "arret"].note, g[g.etat == "marche"].note), int((g.etat == "arret").sum())) for _, g in windy.groupby(["parc", "scene"] if "parc" in d else "scene") if g.etat.nunique() == 2]
    r = dict(vues=len(d), avec_vent_arretees=len(a), avec_vent_trouvees=int((a > limit).sum()), avec_vent_en_marche=len(b), avec_vent_fausses=int((b > limit).sum()), auc=auc(a, b),
             memes_images=len(pairs), auc_meme_image=float(np.average([p for p, _ in pairs], weights=[n for _, n in pairs])) if pairs else None, sans_vent_arretees=len(low), sans_vent_trouvees=int((low > limit).sum()))
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}


def juger():
    model, parts = json.loads(MODEL.read_text("utf-8")), {}
    for k in ("kel", "towie"):
        d = clear(table(k)).assign(parc=k)
        d["note"] = score(model, inputs(d))
        parts[k] = d
    out = {FARMS[k][0]: tally(d, model["seuil"]) for k, d in parts.items()}
    q = out["ensemble"] = tally(pd.concat(parts.values()), model["seuil"])
    out["critere_96"] = bool(q["avec_vent_arretees"] >= 20 and q["avec_vent_trouvees"] >= 0.7 * q["avec_vent_arretees"] and q["avec_vent_fausses"] <= 0.1 * q["avec_vent_en_marche"])
    out["critere_97"] = bool(q["memes_images"] >= 10 and q["auc_meme_image"] >= 0.85)
    out["critere_98"] = bool(all(out[FARMS[k][0]]["avec_vent_arretees"] and out[FARMS[k][0]]["auc"] >= 0.85 for k in parts))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["passages", "lire", "mesurer", "regler", "juger"])
    ap.add_argument("--capteurs", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--parc", choices=list(FARMS))
    ap.add_argument("--part", default="0/1")
    o = ap.parse_args()
    dict(passages=passages, lire=lire, mesurer=mesurer).get(o.etape, lambda _: dict(regler=regler, juger=juger)[o.etape]())(o)
