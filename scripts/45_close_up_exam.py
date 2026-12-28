"""Examen de la seconde lecture en gros plan (docs/protocole_gros_plan.md), avec les outils de 42_world_exam.py.

  vides   ajoute à chaque scène un point sans machine connue (id VIDE) : lot_vides.csv
  tirer   compare 1.3.1 et candidate, tire les cas à juger et en fait des planches aveugles
  relire  second, puis troisième regard (--jugements : un fichier par regard)
  bilan   erreurs franches des machines repêchées, gain, lieux vides
  refaire la même mesure avec une autre version de l'outil : les annotations publiées (--jugements) resservent. S'il en manque, écrit la
          liste des machines à juger et leurs planches ; sinon, écrit repechees.csv et refait.json
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff
from eolien.pipeline import Settings, _Scene

spec = importlib.util.spec_from_file_location("exam", Path(__file__).with_name("42_world_exam.py"))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
ALL, DRAWN, CONTROLS = 150, 120, 40


def km(lon, lat, lon0, lat0):
    return np.hypot((lon - lon0) * np.cos(np.radians(lat0)) * 111.3, (lat - lat0) * 111.3)


def vides(a):
    import rasterio
    folder, rng, rows = a.work / f"sc_{a.part}", np.random.default_rng(0), []
    lot = pd.read_csv(folder / "lot.csv")
    for r in lot.itertuples():
        P = pd.read_csv(folder / r.positions)
        with rasterio.open(folder / r.scene) as src:
            sc = _Scene(src, Settings())
            x, y = sc.to_grid.transform(P.lon.values, P.lat.values)
            w, h, best = sc.v.width * sc.g, sc.v.height * sc.g, None
            for _ in range(200 if min(w, h) > 230 else 0):
                u, v = rng.uniform(110, w - 110), rng.uniform(110, h - 110)
                gx, gy = sc.v.transform.c + u, sc.v.transform.f - v
                if np.hypot(np.asarray(x) - gx, np.asarray(y) - gy).min() > 150 and sc.chip(gx, gy, 95) is not None:
                    best = sc.to_grid.transform(gx, gy, direction="INVERSE")
                    break
            sc.v.close()
        if best:
            name = r.positions.replace(".csv", "_vide.csv")
            pd.concat([P, pd.DataFrame([dict(id="VIDE", lon=best[0], lat=best[1])])]).to_csv(folder / name, index=False)
            rows.append(r._replace(positions=name)._asdict())
    pd.DataFrame(rows).drop(columns="Index").to_csv(folder / "lot_vides.csv", index=False)
    print(len(rows), "lieux vides sur", len(lot), "scènes")


def readings(a):
    if a.lectures:
        return pd.read_csv(a.lectures, dtype=dict(id=str), keep_default_na=False, na_values=[""])
    a.sorties = [f"avant={a.avant}", f"apres={a.apres}"]
    D, img = E.readings(a), pd.read_csv(a.work / "images.csv").groupby("lieu_id").agg(lon=("lon", "median"), lat=("lat", "median"), split=("split", "first"))
    val = img[img.split == "val"]
    near = {p for p, q in img.iterrows() if km(val.lon, val.lat, q.lon, q.lat).min() < 10}
    D = D[~D.lieu_id.isin(near)].reset_index(drop=True)
    D["repechee"] = D.apres_ok & ~D.avant_ok
    D["loin"] = D.repechee & (D.v >= E.WIND) & (D.vire < 25) & (D.apres_ecart > E.FAR)
    return D


def tirer(a):
    D = readings(a)
    both = D.avant_ok & D.apres_ok
    changed = int((both & (np.abs(D.avant_lu - D.apres_lu) > 1e-6)).sum())
    print(len(D), "photos ;", D.lieu_id.nunique(), "lieux ; perdues", int((D.avant_ok & ~D.apres_ok).sum()), "; modifiées", changed, "; repêchées", int(D.repechee.sum()), "dont loin du vent", int(D.loin.sum()))
    new = D[D.repechee]
    C = new.assign(tire=~new.loin) if len(new) <= ALL else pd.concat([new[new.loin].assign(tire=False), new[~new.loin].sample(DRAWN, random_state=1).assign(tire=True)])
    C = pd.concat([C, D[D.avant_ok].sample(CONTROLS, random_state=1).assign(tire=False)]).sample(frac=1, random_state=2).reset_index(drop=True)
    C.insert(0, "no", range(len(C)))
    a.out.mkdir(parents=True, exist_ok=True)
    C.to_csv(a.out / "cas.csv", index=False)
    E.sheets(C, a, a.out / "planche", 3, 3, side=640, half=70, stretch=True)


def relire(a):
    a.sorties = ["avant", "apres"]
    E.relire(a)


def empties(folder):
    V = pd.concat([pd.read_csv(f, usecols=["id", "status", "close_up", "yaw_deg"], dtype=dict(id=str)).assign(file=f.stem) for f in sorted(folder.glob("*.csv"))])
    V = V[(V.id == "VIDE") & ~V.status.isin(["outside", "invalid"])]
    return dict(n=len(V), acceptes_premiere=int(((V.status == "ok") & (V.close_up.astype(str) != "True")).sum()), acceptes_seconde=int((V.close_up.astype(str) == "True").sum()))


def bilan(a):
    D = readings(a)
    if a.lectures:  # fichiers publiés : l'annotation retenue y figure déjà
        C = D.merge(pd.read_csv(a.jugements[0])[["no", "file", "id", "etat", "azimut"]], on=["file", "id"], validate="one_to_one")
    else:
        C = pd.read_csv(a.out / "cas.csv").merge(E.settle(E.looks(a)), on="no", validate="one_to_one")
    off = np.abs(diff(C.apres_lu.astype(float), C.azimut.astype(float)))
    C["faux"], C["flou"] = (C.etat == "aucune") | (C.etat == "ok") & (off > E.WRONG), C.etat == "illisible"
    q, t = C[C.repechee], C[~C.repechee]
    s, d, total = q[q.loin], q[~q.loin], int(D.repechee.sum())
    value, span = E.rate(int(s.faux.sum()), len(s), int(d.faux.sum()), int((~d.flou).sum()), total, np.random.default_rng(0))
    zone, fine = D.country_code.where(D.country_code.isin(["IND", "CHN"]), "autres"), q[(q.etat == "ok") & ~q.faux].assign(e=off)
    ok = q[q.etat == "ok"].assign(axe=np.abs((off + 90) % 180 - 90))
    res = dict(photos=len(D), lieux=int(D.lieu_id.nunique()), perdues=int((D.avant_ok & ~D.apres_ok).sum()),
               modifiees=int((D.avant_ok & D.apres_ok & (np.abs(D.avant_lu - D.apres_lu) > 1e-6)).sum()),
               acceptees={z: dict(n=int(m.sum()), avant=int(D.avant_ok[m].sum()), apres=int(D.apres_ok[m].sum())) for z, m in {"toutes": zone != "", **{z: zone == z for z in ("IND", "CHN", "autres")}}.items()},
               repechees=dict(total=total, jugees=len(q), fausses=int(q.faux.sum()), dont_sans_machine=int((q.etat == "aucune").sum()), illisibles=int(q.flou.sum()), taux=value, intervalle_95=span,
                              taux_pessimiste=round(float((s.faux | s.flou).sum() + (d.faux | d.flou).mean() * (total - len(s))) / total, 4),
                              ecart_median=round(float(fine.e.median()), 1), sous_10=round(float((ok.assign(e=off).e <= 10).mean()), 3), intervalle_90_contient=round(float((ok.axe <= ok.apres_marge).mean()), 3)),
               temoins=dict(jugees=len(t), fausses=int(t.faux.sum()), illisibles=int(t.flou.sum())))
    if a.vides:
        res["vides"] = empties(a.vides)
    print(q[q.faux][["no", "file", "country_code", "v", "vent", "apres_lu", "apres_conf", "etat", "azimut"]].round(1).to_string(index=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "bilan.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


def redone(q):
    """Justesse des machines repêchées, toutes annotées (une ligne par machine : lu, marge, azimut, loin)."""
    e = np.abs(diff(q.lu.astype(float), q.azimut.astype(float)))
    return dict(total=len(q), fausses=int((e > E.WRONG).sum()), ecart_median=round(float(e.median()), 1), sous_10=round(float((e <= 10).mean()), 3),
                intervalle_90_contient=round(float((np.abs((e + 90) % 180 - 90) <= q.marge).mean()), 3), loin_du_vent=int(q.loin.sum()))


def refaire(a):
    D = readings(a)
    J = pd.concat([pd.read_csv(f)[["file", "id", "etat", "azimut"]].assign(annotation=f.stem.removeprefix("gros_plan_jugements").strip("_") or "1.4.0") for f in a.jugements]).drop_duplicates(["file", "id"])
    q = D[D.repechee].merge(J, on=["file", "id"], how="left", validate="one_to_one")
    a.out.mkdir(parents=True, exist_ok=True)
    new = q[q.etat.isna()].sample(frac=1, random_state=9)
    if len(new):
        new = new.assign(no=range(len(new)))
        new[["no", "file", "id", "country_code", "timestamp", "lon", "lat"]].to_csv(a.out / "a_juger.csv", index=False)
        E.sheets(new, a, a.out / "a_juger", 3, 2, side=640, half=60, stretch=True)
        return
    assert (q.etat == "ok").all(), "cas sans machine ou illisibles : à compter à part, comme dans « bilan »"
    q = q.rename(columns=dict(apres_lu="lu", apres_marge="marge", v="vent_ms", vent="vent_de"))
    q = q[["file", "id", "country_code", "timestamp", "lon", "lat", "vent_ms", "vent_de", "loin", "lu", "marge", "azimut", "annotation"]].round(dict(lon=5, lat=5, vent_ms=2, vent_de=1, lu=2))
    q.sort_values(["file", "id"]).to_csv(a.out / "repechees.csv", index=False)
    zone = D.country_code.where(D.country_code.isin(["IND", "CHN"]), "autres")
    res = dict(photos=len(D), lieux=int(D.lieu_id.nunique()), perdues=int((D.avant_ok & ~D.apres_ok).sum()),
               modifiees=int((D.avant_ok & D.apres_ok & (np.abs(D.avant_lu - D.apres_lu) > 1e-6)).sum()),
               acceptees={z: dict(n=int(m.sum()), avant=int(D.avant_ok[m].sum()), apres=int(D.apres_ok[m].sum())) for z, m in {"toutes": zone != "", **{z: zone == z for z in ("IND", "CHN", "autres")}}.items()},
               repechees=redone(q))
    if a.vides:
        res["vides"] = empties(a.vides)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "refait.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("etape", choices=["vides", "tirer", "relire", "bilan", "refaire"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"))
    ap.add_argument("--part", default="train")
    ap.add_argument("--avant", type=Path, help="sorties de « eolien run --close-up 1 »")
    ap.add_argument("--apres", type=Path, help="sorties de « eolien run --close-up 1.7 »")
    ap.add_argument("--vides", type=Path, help="sorties de « eolien run » sur lot_vides.csv")
    ap.add_argument("--jugements", nargs="+", type=Path, default=[])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--lectures", type=Path, help="lectures publiées, à la place des sorties : bilan seul")
    a = ap.parse_args()
    globals()[a.etape](a)
