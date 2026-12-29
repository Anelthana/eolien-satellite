"""L'image désigne des éoliennes de travers au Danemark, des photos neuves les confirment ou non (docs/protocole_solutions.md, essai 50).

    pip install pandas python-calamine scipy opencv-python-headless rasterio pyproj
    python scripts/125_danish_askew.py choisir --data vinddata.xlsx --passe historique.xlsx --lus DOSSIER34 DOSSIER36    # -> data/danemark_de_travers.csv
    python scripts/125_danish_askew.py lire --work DOSSIER --part 0/4                                                    # photos de 2019 -> DOSSIER/lu_0.csv
    python scripts/125_danish_askew.py confirmer --work DOSSIER                                                          # -> results/travers_2019.csv
    python scripts/125_danish_askew.py juger                                                                             # sans image -> results/travers_bilan.json

Photos Skråfoto (Klimadatastyrelsen). Positions : Energistyrelsen.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
LIST, FRESH, REPORT = ROOT / "data" / "danemark_de_travers.csv", ROOT / "results" / "travers_2019.csv", ROOT / "results" / "travers_bilan.json"
OLD = ROOT / "results" / "danemark_photos.csv"
YEAR, CONF, SAME, TIME, NEAR, STOPPED, AGREE = 2019, 0.8, 8, 15 * 60, 2500, 45, 20  # année neuve ; lecture nette ; photos d'accord ; secondes et mètres entre voisines ; arrêt ; voisines d'accord
YEARS, ASKEW, AGAIN, READ = 3, 7, 5, 6  # années du même côté ; écart médian ; écart demandé en 2019 (degrés) ; voisines lues par machine
SOLID, STRONG = 4, 8  # machine solide : années avant 2019 ; écart médian, 2019 compris


def tool(name):
    s = importlib.util.spec_from_file_location("s" + name[:3], ROOT / "scripts" / name)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def register(a):
    m, _ = tool("110_danish_alerts.py").register(a.data, a.passe)
    raw = pd.concat([pd.read_excel(f, engine="calamine", header=None).iloc[3:][[0, c]].set_axis(["gsrn", "kw"], axis=1) for f, c in ((a.data, 4), (a.passe, 3))]).drop_duplicates("gsrn")
    m["kw"] = pd.to_numeric(m.gsrn.map(raw.set_index(raw.gsrn.astype(str)).kw).astype(str).str.replace(",", "."), errors="coerce")
    return m.set_index("gsrn")


def gaps(L, m):
    """Écart de chaque machine à la médiane de ses voisines, un par machine et par jour. Positif : tournée à droite."""
    L = L[(L.confiance >= CONF) & L.gsrn.isin(m.index)].drop_duplicates(["gsrn", "photo"])
    L = L.assign(t=pd.to_datetime(L.heure, format="ISO8601", utc=True).map(pd.Timestamp.timestamp), jour=L.heure.str[:10])
    rows = []
    for (g, y, j), q in L.groupby(["gsrn", "annee", "jour"]):
        c = float(np.degrees(np.angle(np.exp(1j * np.radians(q.lu.to_numpy())).mean())) % 360)
        if np.abs(diff(q.lu, c)).max() <= SAME:
            rows.append((g, y, j, c, q.t.median()))
    V, out = pd.DataFrame(rows, columns=["gsrn", "annee", "jour", "lu", "t"]), []
    xy = m.loc[V.gsrn, ["x", "y"]].to_numpy()
    for k in V.groupby("jour").indices.values():
        for i in k:
            n = k[(np.hypot(*(xy[k] - xy[i]).T) <= NEAR) & (np.abs(V.t.to_numpy()[k] - V.t[i]) < TIME) & (k != i)]
            if len(n) < 3:
                continue
            z = diff(V.lu.to_numpy()[n], V.lu[i])
            e = float(np.median(z))
            if (np.abs(z - e) <= AGREE).mean() >= 0.8 and abs(e) <= STOPPED:
                out.append((V.gsrn[i], V.annee[i], V.jour[i], round(-e, 1), len(n)))
    return pd.DataFrame(out, columns=["gsrn", "annee", "jour", "ecart", "voisines"])


def choose(a):
    from pyproj import Transformer
    m = register(a)
    L = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for d in a.lus for f in sorted(d.glob("lu_*.csv"))] + [pd.read_csv(OLD, dtype={"gsrn": str})])
    seen = set(L[L.annee == YEAR].gsrn)
    W = gaps(L[L.annee != YEAR], m).groupby(["gsrn", "annee"]).ecart.median().unstack()
    W = W[(W.notna().sum(axis=1) >= YEARS) & ~W.index.isin(seen)]
    side, n, med = np.sign(W).sum(axis=1), W.notna().sum(axis=1), W.median(axis=1)
    out = pd.DataFrame(dict(annees=n, ecart=med.round(1), designee=(side.abs() == n) & (med.abs() >= ASKEW)))
    for y in W:
        out[f"e{y}"] = W[y]
    pick, alive = out.index[out.designee], m[(m.rotor >= 40) & (m.debut < f"{YEAR}-01-01") & (m.fin.isna() | (m.fin >= f"{YEAR}-01-01")) & ~m.index.isin(seen)]
    need = set(pick)
    for g in pick:
        r = np.hypot(alive.x - m.x[g], alive.y - m.y[g])
        need |= set(r[r <= NEAR].nsmallest(READ + 1).index)
    out = out.reindex(out.index.union(sorted(need)))
    out["designee"], out["lire"] = out.designee.eq(True), out.index.isin(need)
    out = out.join(m[["x", "y", "rotor", "moyeu", "kw", "debut", "fin"]])
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(out.x.to_numpy(), out.y.to_numpy())
    out.assign(lon=lon.round(5), lat=lat.round(5)).to_csv(LIST, index_label="gsrn")
    print(int((~out.designee & out.annees.notna()).sum()), "témoins,", len(pick), "désignées,", len(need), "machines à lire en", YEAR)


def chart():
    return pd.read_csv(LIST, dtype={"gsrn": str}).set_index("gsrn")


def read(a):
    import cv2

    from eolien.engine import Engine
    P, (part, parts), d = tool("98_danish_photos.py"), map(int, a.part.split("/")), chart()
    d = d[d.lire].iloc[part::parts]
    for f in ("cat", "vues"):
        (a.work / f).mkdir(parents=True, exist_ok=True)

    def one(t):
        try:
            found = P.photos(t.lon, t.lat, YEAR, a.work / "cat")
        except OSError as e:
            return [dict(gsrn=t.Index, erreur=type(e).__name__)]
        rows = []
        far = {i["id"]: np.hypot(i["properties"]["pers:perspective_center"][0] - t.x, i["properties"]["pers:perspective_center"][1] - t.y) for i in found}
        for i in sorted(found, key=lambda i: far[i["id"]])[:P.BEST]:
            f = a.work / "vues" / f"{t.Index}_{i['id']}.jpg"
            if not f.exists():
                try:
                    im, _ = P.chip(i, t.x, t.y, P.GROUND + (t.moyeu if t.moyeu > 20 else 50))
                except Exception as e:  # comptée, ne doit pas arrêter les autres
                    rows.append(dict(gsrn=t.Index, erreur=type(e).__name__))
                    continue
                if im is None:
                    continue
                cv2.imwrite(str(f), cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 92])
            rows.append(dict(gsrn=t.Index, annee=YEAR, photo=i["id"], heure=i["properties"]["datetime"], f=str(f)))
        return rows
    with cf.ThreadPoolExecutor(6) as ex:
        out = pd.DataFrame([r for rows in ex.map(one, d.itertuples()) for r in rows])
    ok, E = out[out.f.notna()].copy(), Engine(threads=1)
    r = E.predict([cv2.imread(f) for f in ok.f], 0.5)
    ok["lu"], ok["confiance"], ok["presence"] = np.round(r["yaw"], 1), np.round(r["conf"], 3), np.round(r["presence"], 3)
    ok.drop(columns=["f"]).to_csv(a.work / f"lu_{part}.csv", index=False)
    print(len(d), "machines", len(ok), "vues", len(out) - len(ok), "erreurs")


def confirm(a):
    d = chart()
    e = gaps(pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(a.work.glob("lu_*.csv"))]), d)
    e.to_csv(FRESH, index=False)
    print(len(e), "écarts,", e.gsrn[e.gsrn.isin(d.index[d.designee])].nunique(), "désignées mesurées")


def judge():
    d, e = chart(), pd.read_csv(FRESH, dtype={"gsrn": str})
    d = d[d.designee].join(e.groupby("gsrn").ecart.median().rename("neuf"))
    k = d[d.neuf.notna()].copy()
    k["cote"] = np.sign(k.ecart) * k.neuf  # positif : encore du même côté
    _, park = np.unique((k.x // 5000).astype(int) * 100000 + (k.y // 5000).astype(int), return_inverse=True)
    rng, n = np.random.default_rng(50), park.max() + 1
    w = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(4000)])[:, park]
    v = k.cote.to_numpy()
    low, high = np.quantile(w @ v / w.sum(1), (0.025, 0.975))
    same, other = int((v >= AGAIN).sum()), int((v <= -AGAIN).sum())
    years = [c for c in k if re.fullmatch(r"e\d{4}", c)]
    k["tout"] = np.sign(k.ecart) * k[[*years, "neuf"]].median(axis=1)

    def solid(q, fresh):
        return (q.annees >= SOLID) & (fresh >= AGAIN) & (q.tout >= STRONG)
    # hasard : les écarts de 2019 passent d'une machine à l'autre, côté tiré à pile ou face
    luck = np.mean([solid(k.assign(tout=np.sign(k.ecart) * pd.concat([k[years], pd.Series(r, k.index)], axis=1).median(axis=1)), np.sign(k.ecart) * r).sum()
                    for r in (rng.permutation(k.neuf.to_numpy()) * rng.choice([-1, 1], len(k)) for _ in range(500))])
    best = k[solid(k, k.cote)].sort_values("tout", ascending=False)
    out = dict(designees=len(d), mesurees_en_2019=len(k), parcs=int(n), encore_du_meme_cote_en_moyenne=round(float(v.mean()), 2), de_95=[round(float(low), 2), round(float(high), 2)],
               de_5_ou_plus_meme_cote=same, de_5_ou_plus_autre_cote=other, solides=len(best), solides_par_hasard=round(float(luck), 2),
               machines=[dict(gsrn=g, lat=r.lat, lon=r.lon, rotor=r.rotor, ecarts={y[1:]: r[y] for y in years if np.isfinite(r[y])} | {str(YEAR): r.neuf}) for g, r in best.iterrows()])
    out["critere_115"], out["critere_116"] = bool(v.mean() >= 2.5 and low > 0), bool(same >= 2 * other and same > 0)
    out["critere_117"] = bool(len(best) >= 5 and luck <= len(best) / 3)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("choisir", "lire", "confirmer", "juger"))
    p.add_argument("--data", type=Path)
    p.add_argument("--passe", type=Path)
    p.add_argument("--lus", type=Path, nargs="+")
    p.add_argument("--work", type=Path)
    p.add_argument("--part", default="0/1")
    a = p.parse_args()
    dict(choisir=choose, lire=read, confirmer=confirm, juger=lambda _: judge())[a.quoi](a)


if __name__ == "__main__":
    main()
