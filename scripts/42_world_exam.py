"""Examen mondial (docs/protocole_monde.md) : plusieurs versions sur les mêmes photos de 40_world_archive.py.

  comparer  part des machines photographiées dont la lecture est acceptée, écart au vent ERA5, et tirage des cas à juger : toutes les
            lectures acceptées à plus de 45° d'un vent établi, puis un tirage au sort parmi les autres lectures acceptées
  planches  une case par cas, dans le désordre : la photo, nord en haut. Aucun azimut lu, aucun vent, aucune version
  taux      erreurs franches par version, une fois les cas annotés (colonnes no, etat = ok | aucune | illisible, azimut)
"""
import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.fusion import diff

FAR, WRONG, WIND = 45.0, 30.0, 5.5
SIDE, HALF_M, COLS, ROWS = 360, 75.0, 5, 4


def names(a):
    return [x.split("=")[0] for x in a.sorties]


def readings(a):
    """Une ligne par photo, pour la machine photographiée ; une colonne par version."""
    D = pd.read_csv(a.work / f"positions_{a.part}.csv")
    D = D[D.cible].drop(columns="cible").merge(pd.read_csv(a.work / "images.csv")[["file", "lieu_id", "country_code", "timestamp", "gsd"]], on="file")
    D = D.merge(pd.read_csv(a.work / "vent.csv"), on="file")
    for x in a.sorties:
        n, folder = x.split("=")
        T = pd.concat([pd.read_csv(f, usecols=["id", "lon", "lat", "status", "yaw_deg", "confidence", "reasons"]).assign(file=f.stem + ".jpg") for f in sorted(Path(folder).glob("*.csv"))])
        T = T.rename(columns=dict(status=f"{n}_statut", yaw_deg=f"{n}_lu", confidence=f"{n}_conf", reasons=f"{n}_motif", lon=f"{n}_lon", lat=f"{n}_lat"))
        D = D.merge(T, on=["file", "id"], how="inner", validate="one_to_one")
        D[f"{n}_ok"], D[f"{n}_ecart"] = D[f"{n}_statut"] == "ok", np.abs(diff(D[f"{n}_lu"].astype(float), D.vent))
        D["suspect"] = D.get("suspect", False) | D[f"{n}_ok"] & (D.v >= WIND) & (D.vire < 25) & (D[f"{n}_ecart"] > FAR)
    n = names(a)[0]
    return D.rename(columns={f"{n}_lon": "lon", f"{n}_lat": "lat"})


def comparer(a):
    D, res = readings(a), {}
    steady = (D.v >= WIND) & (D.vire < 25)
    for n in names(a):
        ok = D[f"{n}_ok"]
        e = D[ok & steady][f"{n}_ecart"]
        res[n] = dict(photos=len(D), lieux=int(D.lieu_id.nunique()), acceptees=int(ok.sum()), part=round(float(ok.mean()), 4), vent_etabli=len(e),
                      ecart_median_au_vent=round(float(e.median()), 2), **{f"plus_{t}": int((e > t).sum()) for t in (45, 90, 150)})
        print(n, json.dumps(res[n], ensure_ascii=False))
    seen = np.any([D[f"{n}_ok"] for n in names(a)], 0)
    calm = D[seen & ~D.suspect]
    C = pd.concat([D[D.suspect].assign(tire=False), calm.sample(min(a.tirage, len(calm)), random_state=1).assign(tire=True)])
    C = C.sample(frac=1, random_state=2).reset_index(drop=True)
    C.insert(0, "no", range(len(C)))
    a.out.mkdir(parents=True, exist_ok=True)
    C.to_csv(a.out / "cas.csv", index=False)
    (a.out / "comparaison.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(int(D.suspect.sum()), "cas suspects et", int(C.tire.sum()), "tirés au sort")


def cell(r, folder):
    """La machine au centre ; au bord, un repère tous les 30°, vu du centre."""
    import rasterio

    from eolien.pipeline import Settings, _Scene
    with rasterio.open(folder / (Path(r.file).stem + ".vrt")) as src:
        sc = _Scene(src, Settings())
        (c, q), h = sc.pixel(*sc.to_grid.transform(r.lon, r.lat)), round(HALF_M / sc.g)
        im = sc.render(sc.window(round(c) - h, round(q) - h, 2 * h))
        sc.v.close()
    im, m = cv2.resize(im, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC), SIDE / 2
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
    C, per = pd.read_csv(a.out / "cas.csv"), COLS * ROWS
    cells = [cell(r, a.work / f"sc_{a.part}") for r in C.itertuples()]
    for k in range(0, len(cells), per):
        q = cells[k:k + per]
        q += [np.zeros_like(cells[0])] * (per - len(q))
        cv2.imwrite(str(a.out / f"planche_{k // per:02d}.jpg"), np.vstack([np.hstack(q[j:j + COLS]) for j in range(0, per, COLS)]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(len(cells), "cas,", -(-len(cells) // per), "planches")


def wilson(k, n):
    z, p = 1.96, k / max(n, 1)
    m, d = (p + z * z / 2 / n) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return max(m - d, 0.0), m + d


def taux(a):
    D = readings(a)
    J = pd.read_csv(a.out / "cas.csv").merge(pd.read_csv(a.jugements), on="no", validate="one_to_one")
    J["azimut"], res = J.azimut.astype(float), {}
    for n in names(a):
        total, q = int(D[f"{n}_ok"].sum()), J[J[f"{n}_ok"]].copy()
        off = np.abs(diff(q[f"{n}_lu"].astype(float), q.azimut))
        q["faux"] = (q.etat == "aucune") | (q.etat == "ok") & (off > WRONG)
        s, t = q[~q.tire], q[q.tire]
        other = total - len(s)  # lectures acceptées hors cas suspects, représentées par le tirage

        def rate(bad_s, bad_t):
            lo, hi = wilson(bad_t, len(t))  # noqa: B023
            return [round((bad_s + other * p) / total, 4) for p in (bad_t / len(t), lo, hi)]  # noqa: B023
        blur = [int((x.etat == "illisible").sum()) for x in (s, t)]
        bad = [int(x.faux.sum()) for x in (s, t)]
        fine = off[(q.etat == "ok") & (off <= WRONG)]
        res[n] = dict(acceptees=total, suspects=dict(juges=len(s), faux=bad[0], dont_sans_machine=int((s.etat == "aucune").sum()), illisibles=blur[0]),
                      tirage=dict(juges=len(t), faux=bad[1], dont_sans_machine=int((t.etat == "aucune").sum()), illisibles=blur[1]),
                      taux=rate(*bad)[0], intervalle_95=rate(*bad)[1:], taux_pessimiste=rate(bad[0] + blur[0], bad[1] + blur[1])[0],
                      ecart_median_a_l_annotation=round(float(fine.median()), 1))
        print(n, json.dumps(res[n], ensure_ascii=False))
        print(q[q.faux][["no", "file", "country_code", "tire", "v", "vent", f"{n}_lu", f"{n}_conf", "etat", "azimut"]].round(1).to_string(index=False))
    (a.out / "taux.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["comparer", "planches", "taux"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"), help="dossier de travail de 40_world_archive.py")
    ap.add_argument("--part", default="test")
    ap.add_argument("--sorties", nargs="+", default=[], help="version=dossier de sorties de « eolien run »")
    ap.add_argument("--tirage", type=int, default=240)
    ap.add_argument("--jugements", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    dict(comparer=comparer, planches=planches, taux=taux)[a.etape](a)
