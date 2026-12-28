"""Examen mondial (docs/protocole_monde.md) : plusieurs versions sur les mêmes photos de 40_world_archive.py.

  comparer  part des machines photographiées dont la lecture est acceptée, écart au vent ERA5, et tirage des cas à juger : toutes les
            lectures acceptées à plus de 45° d'un vent établi, puis un tirage au sort parmi les autres lectures acceptées
  planches  une case par cas, dans le désordre : la photo, nord en haut. Aucun azimut lu, aucun vent, aucune version
            (--cas 3 17… : ces cas seulement, agrandis et le contraste relevé ; --demi : largeur de terrain montrée)
  relire    second regard, toujours à l'aveugle : les annotations illisibles ou contredites par une version, mêlées à autant d'autres et
            renumérotées ; puis troisième regard sur celles qui ont changé (une annotation de plus dans --jugements à chaque fois)
  taux      erreurs franches par version, une fois les cas annotés (colonnes no, etat = ok | aucune | illisible, azimut)
  bilan     tout refaire depuis les annotations publiées (--jugements data/monde_jugements.csv) : erreurs franches, précision, tenue des
            intervalles. --sorties : les deux versions du tirage, puis toute autre ; ses cas jamais jugés sont mis en planches d'abord
  duels     contrôle de précision : photos jamais jugées où deux versions, qui acceptent toutes deux la machine, diffèrent de 8 à 30° ;
            planches sans --jugements, puis, une fois annotées, laquelle est la plus proche
  chercher  recherche sans positions sur --tirage images, une par lieu : part des machines acceptées par --sorties qu'elle confirme, et
            planche des machines qu'elle confirme loin de toute position connue, à juger une par une
"""
import argparse
import json
import math
import multiprocessing as mp
import os
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.fusion import diff

FAR, WRONG, WIND = 45.0, 30.0, 5.5
SIDE, HALF_M, COLS, ROWS = 480, 75.0, 4, 3


def names(a):
    return [x.split("=")[0] for x in a.sorties]


def readings(a):
    """Une ligne par photo, pour la machine photographiée ; quelques colonnes par version, prises dans --lectures ou dans ses sorties."""
    if a.lectures:
        D = pd.read_csv(a.lectures)
    else:
        D, I = pd.read_csv(a.work / f"positions_{a.part}.csv"), pd.read_csv(a.work / "images.csv").rename(columns=dict(off_nadir_angle_dbl="visee"))
        D = D[D.cible].drop(columns="cible").merge(I[["file", "lieu_id", "country_code", "timestamp", "gsd", "visee"]], on="file")
        D = D.merge(pd.read_csv(a.work / "vent.csv"), on="file")
    for n, folder in (x.split("=") for x in a.sorties if "=" in x):
        T = pd.concat([pd.read_csv(f, usecols=["id", "lon", "lat", "status", "yaw_deg", "half_width_90_deg", "confidence", "reasons"]).assign(file=f.stem + ".jpg") for f in sorted(Path(folder).glob("*.csv"))])
        T = T.rename(columns=dict(status=f"{n}_statut", yaw_deg=f"{n}_lu", half_width_90_deg=f"{n}_marge", confidence=f"{n}_conf", reasons=f"{n}_motif", lon=f"{n}_lon", lat=f"{n}_lat"))
        D = D.drop(columns=[c for c in D if c.startswith(f"{n}_")]).merge(T, on=["file", "id"], how="inner", validate="one_to_one")
        D[f"{n}_ok"], D[f"{n}_ecart"] = D[f"{n}_statut"] == "ok", np.abs(diff(D[f"{n}_lu"].astype(float), D.vent))
    D["suspect"] = np.any([D[f"{n}_ok"] & (D.v >= WIND) & (D.vire < 25) & (D[f"{n}_ecart"] > FAR) for n in names(a)], 0)
    n = names(a)[0]
    return D if "lon" in D else D.rename(columns={f"{n}_lon": "lon", f"{n}_lat": "lat"})


def comparer(a):
    D, res = readings(a), {}
    steady = (D.v >= WIND) & (D.vire < 25)
    for n in names(a):
        ok = D[f"{n}_ok"]
        e = D[ok & steady][f"{n}_ecart"]
        res[n] = dict(photos=len(D), lieux=int(D.lieu_id.nunique()), acceptees=int(ok.sum()), part=round(float(ok.mean()), 4), vent_etabli=len(e),
                      ecart_median_au_vent=round(float(e.median()), 2), **{f"plus_{t}": int((e > t).sum()) for t in (45, 90, 150)})
        print(n, json.dumps(res[n], ensure_ascii=False))
    both, seen = (f([D[f"{n}_ok"] for n in names(a)], 0) for f in (np.all, np.any))
    for n in names(a):
        res[n]["ecart_median_au_vent_en_commun"] = round(float(D[both & steady][f"{n}_ecart"].median()), 2)
    print(int((both & steady).sum()), "lectures acceptées par toutes, par vent établi ; écart médian", {n: res[n]["ecart_median_au_vent_en_commun"] for n in names(a)})
    calm = D[seen & ~D.suspect]
    C = pd.concat([D[D.suspect].assign(tire=False), calm.sample(min(a.tirage, len(calm)), random_state=1).assign(tire=True)])
    C = C.sample(frac=1, random_state=2).reset_index(drop=True)
    C.insert(0, "no", range(len(C)))
    a.out.mkdir(parents=True, exist_ok=True)
    C.to_csv(a.out / "cas.csv", index=False)
    D.drop(columns=["suspect", *(c for c in D if c.endswith(("_lon", "_lat")))]).round(dict.fromkeys(D.select_dtypes("float"), 3) | dict(lon=5, lat=5)).to_csv(
        a.out / "lectures.csv", index=False)
    (a.out / "comparaison.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(int(D.suspect.sum()), "cas suspects et", int(C.tire.sum()), "tirés au sort")


def cell(r, folder, side=SIDE, half=HALF_M, stretch=False):
    """La machine au centre ; au bord, un repère tous les 30°, vu du centre."""
    import rasterio

    from eolien.pipeline import Settings, _Scene
    with rasterio.open(folder / (Path(r.file).stem + ".vrt")) as src:
        sc = _Scene(src, Settings())
        (c, q), h = sc.pixel(*sc.to_grid.transform(r.lon, r.lat)), round(half / sc.g)
        im = sc.render(sc.window(round(c) - h, round(q) - h, 2 * h))
        sc.v.close()
    if stretch:
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(3.0, (4, 4)).apply(lab[..., 0])
        im = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    im, m = cv2.resize(im, (side, side), interpolation=cv2.INTER_CUBIC), side / 2
    for t in range(0, 360, 30):
        u = np.array([math.sin(math.radians(t)), -math.cos(math.radians(t))])
        p = m + u * (m - 1) / np.abs(u).max()
        a, b = (tuple(int(v) for v in z) for z in (p, p - 9 * u))
        cv2.line(im, a, b, (0, 0, 0), 4)
        cv2.line(im, a, b, (0, 255, 255), 2)
    cv2.putText(im, str(r.no), (6, 26), 0, 0.7, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(im, str(r.no), (6, 26), 0, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
    return im


def planches(a):
    C = pd.read_csv(a.out / "cas.csv")
    if a.cas:
        sheets(C[C.no.isin(a.cas)], a, a.out / "zoom", 3, 3, side=640, half=a.demi, stretch=True)
    else:
        sheets(C, a, a.out / "planche", COLS, ROWS)


def sheets(C, a, name, cols, rows, **look):
    cells, per = [cell(r, a.work / f"sc_{a.part}", **look) for r in C.itertuples()], cols * rows
    for k in range(0, len(cells), per):
        q = cells[k:k + per]
        q += [np.zeros_like(cells[0])] * (per - len(q))
        cv2.imwrite(f"{name}_{k // per:02d}.jpg", np.vstack([np.hstack(q[j:j + cols]) for j in range(0, per, cols)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(len(cells), "cas,", -(-len(cells) // per), "planches")


def same(a, b):
    return a.etat == b.etat and (a.etat != "ok" or abs(diff(float(a.azimut), float(b.azimut))) <= WRONG)


def looks(a):
    """Les regards successifs, par numéro de cas : le premier de tous les cas, les suivants à travers la renumérotation de « relire »."""
    J = [pd.read_csv(a.jugements[0]).set_index("no").sort_index()]  # « relire » compare ligne à ligne avec cas.csv
    for k, f in enumerate(a.jugements[1:], 1):
        q = pd.read_csv(a.out / f"relecture_{k}" / "numeros.csv").merge(pd.read_csv(f), on="no", validate="one_to_one")
        J.append(q.drop(columns="no").set_index("cas"))
    return J


def settle(J):
    """Annotation retenue : la réponse donnée deux fois, la plus récente faisant foi ; illisible si aucune ne se répète."""
    out = {}
    for no in J[0].index:
        v = [j.loc[no] for j in J if no in j.index]
        twice = [b for k, b in enumerate(v) if any(same(x, b) for x in v[:k])]
        out[no] = v[0] if len(v) == 1 else twice[-1] if twice else pd.Series(dict(etat="illisible", azimut=np.nan))
    return pd.DataFrame([dict(no=no, etat=r.etat, azimut=r.azimut) for no, r in out.items()])


def relire(a):
    C, J = pd.read_csv(a.out / "cas.csv").set_index("no", drop=False), looks(a)
    first, k = J[0], len(J)
    if k == 1:
        far = np.any([C[f"{n}_ok"] & (np.abs(diff(C[f"{n}_lu"].astype(float), first.azimut.astype(float))) > WRONG) for n in names(a)], 0)
        again = set(C.no[(first.etat != "ok") | far])
    else:
        again = {no for no in J[-1].index if not any(same(j.loc[no], J[-1].loc[no]) for j in J[:-1] if no in j.index)}
    rng = np.random.default_rng(k)
    rest = np.array([no for no in C.no if no not in again and all(no not in j.index for j in J[1:])])
    q = rng.permutation([*again, *rng.choice(rest, min(len(rest), max(len(again), 20)), replace=False)])
    folder = a.out / f"relecture_{k}"
    folder.mkdir(exist_ok=True)
    pd.DataFrame(dict(no=range(len(q)), cas=q)).to_csv(folder / "numeros.csv", index=False)
    C = C.loc[q].assign(no=range(len(q)))
    for half in (60, 110):
        sheets(C, a, folder / f"demi_{half}", 3, 3, side=640, half=half, stretch=True)


def rate(bad, suspects, drawn_bad, drawn, total, rng):
    """Taux d'erreur parmi ``total`` lectures acceptées, et intervalle à 95 %. Les suspects sont tous jugés ; les autres lectures sont
    représentées par le tirage. Intervalle par simulation (lois bêta de Jeffreys), donc jamais nul, même sans erreur vue."""
    n, other = 100_000, total - suspects
    a = rng.beta(bad + 0.5, total - bad + 0.5, n) + rng.beta(drawn_bad + 0.5, drawn - drawn_bad + 0.5, n) * other / total
    return round((bad + other * drawn_bad / max(drawn, 1)) / total, 4), [round(float(q), 4) for q in np.quantile(a, (0.025, 0.975))]


def verdict(q, n, total):
    """Erreurs franches d'une version parmi ses ``total`` lectures acceptées, d'après les cas annotés ``q`` (``tire`` : tiré au sort)."""
    q = q[q[f"{n}_ok"]].copy()
    off = np.abs(diff(q[f"{n}_lu"].astype(float), q.azimut.astype(float)))
    q["faux"] = (q.etat == "aucune") | (q.etat == "ok") & (off > WRONG)
    s, t, rng = q[~q.tire], q[q.tire], np.random.default_rng(0)
    bad, blur = [int(x.faux.sum()) for x in (s, t)], [int((x.etat == "illisible").sum()) for x in (s, t)]
    value, span = rate(bad[0], len(s), bad[1], len(t) - blur[1], total, rng)
    fine = off[(q.etat == "ok") & (off <= WRONG)]
    print(n, q[q.faux][["file", "country_code", "tire", "v", "vent", f"{n}_lu", f"{n}_conf", "etat", "azimut"]].round(1).to_string(index=False))
    return dict(acceptees=total, **{k: dict(juges=len(x), faux=e, dont_sans_machine=int((x.etat == "aucune").sum()), illisibles=u)
                                    for k, x, e, u in zip(("suspects", "tirage"), (s, t), bad, blur, strict=True)},
                taux=value, intervalle_95=span, taux_pessimiste=rate(bad[0] + blur[0], len(s), bad[1] + blur[1], len(t), total, rng)[0],
                lieux_en_erreur=int(q[q.faux].lieu_id.nunique()), ecart_median_a_l_annotation=round(float(fine.median()), 1))


def taux(a):
    D = readings(a)
    J = pd.read_csv(a.out / "cas.csv").merge(settle(looks(a)), on="no", validate="one_to_one")
    res = {n: verdict(J, n, int(D[f"{n}_ok"].sum())) for n in names(a)}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "taux.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


def bilan(a):
    D = readings(a).merge(pd.concat([pd.read_csv(f) for f in a.jugements])[["file", "id", "etat", "azimut", "tirage"]], on=["file", "id"], how="left", validate="one_to_one")
    x, y = names(a)[:2]
    alone = np.any([D[f"{n}_ok"] for n in names(a)], 0) & ~(D[f"{x}_ok"] | D[f"{y}_ok"])  # le tirage ne les représente pas
    todo = D[D.etat.isna() & (D.suspect | alone)].sample(frac=1, random_state=5).reset_index(drop=True)
    a.out.mkdir(parents=True, exist_ok=True)
    if len(todo):
        todo.insert(0, "no", range(len(todo)))
        todo[["no", "file", "id", "country_code", "timestamp", "lon", "lat"]].to_csv(a.out / "a_juger.csv", index=False)
        sheets(todo, a, a.out / "a_juger", 3, 3, side=640, half=60, stretch=True)
        raise SystemExit("cas à annoter d'abord, puis à ajouter au fichier d'annotations : a_juger.csv")
    J, res = D[D.etat.notna()].assign(tire=lambda q: q.tirage.astype(bool)), {}
    off = {n: np.abs(diff(J[f"{n}_lu"].astype(float), J.azimut.astype(float))) for n in names(a)}

    def near(n, m):
        return dict(n=int(m.sum()), ecart_median=round(float(off[n][m].median()), 1), **{f"sous_{t}": round(float((off[n][m] <= t).mean()), 3) for t in (10, 20, 30)})
    for n in names(a):
        ok = J[f"{n}_ok"] & (J.etat == "ok")
        both, m = ok & J[f"{x}_ok"], ok & J.tire
        axis = np.abs((off[n] + 90) % 180 - 90)  # l'intervalle porte sur l'axe ; le risque de demi-tour est donné à part
        res[n] = dict(photos=len(D), part_acceptee=round(float(D[f"{n}_ok"].mean()), 4), **verdict(J, n, int(D[f"{n}_ok"].sum())), precision=near(n, ok),
                      intervalle_90=dict(n=int(m.sum()), contient_l_annotation=round(float((axis <= J[f"{n}_marge"])[m].mean()), 3),
                                         demi_largeur_mediane=round(float(J[f"{n}_marge"][m].median()), 1)))
        if n != x:
            res[n][f"machines_acceptees_aussi_par_{x}"] = {k: {z: near(z, m) for z in (x, n)}
                                                          for k, m in (("toutes", both), ("visee_plus_de_25", both & (J.visee > 25)))}
    print(json.dumps(res, indent=1, ensure_ascii=False))
    (a.out / "bilan.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


def duels(a):
    (x, y), D = names(a), readings(a)
    D["gap"] = np.abs(diff(D[f"{x}_lu"].astype(float), D[f"{y}_lu"].astype(float)))
    known = pd.read_csv(a.deja, usecols=["file", "id"]).assign(connu=True)
    D = D[D[f"{x}_ok"] & D[f"{y}_ok"] & (D.gap < WRONG)]
    w = D[(D.gap >= 4) & (D.v >= WIND) & (D.vire < 25)]  # le vent, témoin indépendant de l'annotation
    D = D[D.gap >= 8].merge(known, on=["file", "id"], how="left")
    D = D[D.connu.isna()].sample(frac=1, random_state=4).drop_duplicates("lieu_id").reset_index(drop=True)
    D.insert(0, "no", range(len(D)))
    a.out.mkdir(parents=True, exist_ok=True)
    D[["no", "file", "id", "lon", "lat", "gsd"]].to_csv(a.out / "duels.csv", index=False)  # sans les lectures : l'annotation reste aveugle
    if not a.jugements:
        return sheets(D, a, a.out / "duel", 3, 3, side=640, half=60, stretch=True)
    J = D.merge(pd.read_csv(a.jugements[0]), on="no", validate="one_to_one")
    q = J[J.etat == "ok"]
    e = {n: np.abs(diff(q[f"{n}_lu"].astype(float), q.azimut.astype(float))) for n in (x, y)}
    res = dict(duels=len(J), annotes=len(q), **{f"plus_proche_{n}": int((e[n] < e[o]).sum()) for n, o in ((x, y), (y, x))},
               **{f"ecart_median_{n}": round(float(e[n].median()), 1) for n in (x, y)}, **{f"moins_de_10_{n}": int((e[n] <= 10).sum()) for n in (x, y)},
               par_vent_etabli=len(w), **{f"plus_proche_du_vent_{n}": int((w[f"{n}_ecart"] < w[f"{o}_ecart"]).sum()) for n, o in ((x, y), (y, x))})
    print(json.dumps(res, ensure_ascii=False))
    (a.out / "duels.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


def seek(job):
    """Recherche sans positions sur quelques scènes."""
    from eolien.engine import MODELS, Engine
    from eolien.pipeline import Settings
    from eolien.search import find
    folder, rows, models = job
    engine, out = Engine(models or MODELS, threads=1), []
    for r in rows:
        found, rep = find(folder / r["scene"], engine, Settings(**{k: r[k] for k in ("off_nadir", "view_azimuth", "acquired")}))
        out += [dict(scene=r["scene"], km2=rep["km2"], secondes=rep["seconds"], soleil=rep["shadow_checked"], **q) for q in found or [{}]]
    return out


def chercher(a):
    folder, readings_dir = a.work / f"sc_{a.part}", Path(a.sorties[0].split("=")[1])
    lot = pd.read_csv(folder / "lot.csv")
    lot = lot[[(readings_dir / s.replace(".vrt", ".csv")).exists() for s in lot.scene]]
    lot["lieu"] = pd.read_csv(a.work / "images.csv").set_index("file").lieu_id.reindex(lot.scene.str.replace(".vrt", ".jpg")).to_numpy()
    lot = lot.sample(frac=1, random_state=3).drop_duplicates("lieu").head(a.tirage)
    with mp.get_context("spawn").Pool(a.ouvriers) as p:
        F = pd.DataFrame(sum(p.map(seek, [(folder, lot[k::4 * a.ouvriers].to_dict("records"), a.models) for k in range(4 * a.ouvriers)]), []))
    a.out.mkdir(parents=True, exist_ok=True)
    F.to_csv(a.out / "recherche.csv", index=False)
    sure, known = F[F.confirmed == 1], pd.read_csv(a.work / "osm.csv")

    def nearest(P, lon, lat):
        return float(np.hypot((P.lon - lon) * np.cos(np.radians(lat)), P.lat - lat).min() * 111320) if len(P) else np.inf
    T = pd.concat([pd.read_csv(readings_dir / s.replace(".vrt", ".csv")).assign(scene=s) for s in lot.scene])
    T = T[T.status == "ok"]
    d = np.array([nearest(sure[sure.scene == r.scene], r.lon, r.lat) for r in T.itertuples()])
    far = sure[[nearest(known, x, y) > 60 for x, y in zip(sure.lon, sure.lat, strict=True)]].reset_index(drop=True)
    far = far.assign(no=far.index, file=far.scene.str.replace(".vrt", ".jpg"))
    far.to_csv(a.out / "loin.csv", index=False)
    area = float(F.drop_duplicates("scene").km2.sum())
    res = dict(scenes=len(lot), km2=round(area, 1), acceptees_avec_position=len(T), confirmees_sans_position=int((d < 30).sum()), part=round(float((d < 30).mean()), 4),
               ecart_median_au_pied_m=round(float(np.median(d[d < 30])), 1), confirmees=len(sure), loin_de_toute_position=len(far))
    print(json.dumps(res, ensure_ascii=False))
    (a.out / "recherche.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    if len(far):
        sheets(far, a, a.out / "loin", COLS, ROWS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["comparer", "planches", "relire", "taux", "bilan", "duels", "chercher"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"), help="dossier de travail de 40_world_archive.py")
    ap.add_argument("--part", default="test")
    ap.add_argument("--sorties", nargs="+", default=[], help="version=dossier de sorties de « eolien run » ; sans dossier, version prise dans --lectures")
    ap.add_argument("--lectures", type=Path, help="lectures.csv écrit par « comparer » (publié pour trois versions : results/monde_lectures.csv)")
    ap.add_argument("--tirage", type=int, default=240)
    ap.add_argument("--cas", nargs="+", type=int, default=[], help="planches : agrandir ces cas")
    ap.add_argument("--demi", type=float, default=100.0, help="demi-largeur des cases agrandies (m)")
    ap.add_argument("--jugements", nargs="+", type=Path, default=[], help="un fichier par regard, dans l'ordre")
    ap.add_argument("--deja", type=Path, default=Path("data/monde_jugements.csv"), help="duels : photos déjà jugées, à écarter")
    ap.add_argument("--models", help="chercher : dossier des réseaux, ceux du paquet par défaut")
    ap.add_argument("--ouvriers", type=int, default=os.cpu_count())
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    dict(comparer=comparer, planches=planches, relire=relire, taux=taux, bilan=bilan, duels=duels, chercher=chercher)[a.etape](a)
