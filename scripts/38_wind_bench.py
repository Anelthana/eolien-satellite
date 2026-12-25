"""Banc d'essai « vent » (docs/protocole_vent.md) : une éolienne en marche regarde le vent.

  comparer  lectures de plusieurs versions sur les mêmes scènes (36_dated_scenes.py), contre ERA5. Écrit la liste des cas à juger :
            toute lecture acceptée à plus de 45° du vent, par l'une ou l'autre version, plus des témoins tirés au hasard
  planches  une case par cas, dans le désordre : l'image, nord en haut, et l'ombre redressée. Aucun azimut lu, aucune version, aucun vent
            (--jugements : seulement les cas que ce fichier n'a pas encore)
  taux      erreurs franches par version, une fois les cas annotés (colonnes no, ou scn et id ; etat = ok | aucune | illisible ; azimut)
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from eolien.fusion import diff
from eolien.sun import SunView, parse_time, sun

FAR, WRONG = 45.0, 30.0


def readings(a):
    """Une ligne par prise au-dessus du vent demandé ; quelques colonnes par version, prises dans --lectures ou dans ses sorties."""
    D = pd.read_csv(a.lectures or a.prises)
    D = D[D.v >= a.wind]
    for name, folder in (x.split("=") for x in a.sorties if "=" in x):
        T = [pd.read_csv(f, usecols=["id", "status", "yaw_deg", "confidence", "reasons"]).assign(scn=f.stem) for f in sorted(Path(folder).glob("*.csv"))]
        T = pd.concat(T).rename(columns=dict(status=f"{name}_statut", yaw_deg=f"{name}_lu", confidence=f"{name}_conf", reasons=f"{name}_motif"))
        D = D.drop(columns=[c for c in D if c.startswith(f"{name}_")]).merge(T, on=["id", "scn"], how="inner", validate="one_to_one")
        D[f"{name}_ok"], D[f"{name}_ecart"] = D[f"{name}_statut"] == "ok", np.abs(diff(D[f"{name}_lu"].astype(float), D.vent))
    return D


def names(a):
    return [x.split("=")[0] for x in a.sorties]


def comparer(a):
    D, res = readings(a), {}
    for n in names(a):
        q = D[D[f"{n}_ok"]][f"{n}_ecart"]
        res[n] = dict(prises=len(D), scenes=int(D.scn.nunique()), acceptees=len(q), ecart_median_au_vent=round(float(q.median()), 1),
                      **{f"plus_{t}": int((q > t).sum()) for t in (45, 90, 150)})
        print(n, json.dumps(res[n], ensure_ascii=False))
    odd = np.any([D[f"{n}_ok"] & (D[f"{n}_ecart"] > FAR) for n in names(a)], 0)
    calm = np.any([D[f"{n}_ok"] for n in names(a)], 0) & ~odd
    C = pd.concat([D[odd].assign(temoin=False), D[calm].sample(min(a.temoins, calm.sum()), random_state=1).assign(temoin=True)])
    C = C.sample(frac=1, random_state=2).reset_index(drop=True)
    C.insert(0, "no", range(len(C)))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    C.to_csv(out / "cas.csv", index=False)
    D.round(dict.fromkeys(D.select_dtypes("float"), 3) | dict(lon=5, lat=5)).to_csv(out / "lectures.csv", index=False)
    (out / "comparaison.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(int(odd.sum()), "cas suspects et", int(C.temoin.sum()), "témoins")


def judged(a):
    """Les cas et leur annotation, vide s'il n'y en a pas encore. Repérés par scène et machine, les cas d'un autre tour servent aussi."""
    C = pd.read_csv(Path(a.out) / "cas.csv")
    if not a.jugements:
        return C.assign(etat=None, azimut=np.nan)
    J = pd.read_csv(a.jugements)
    key = ["scn", "id"] if "scn" in J else ["no"]
    return C.merge(J[[*key, "etat", "azimut"]], on=key, how="left", validate="one_to_one")


def cell(r, chips):
    im = cv2.imread(f"{chips}/{r.file}")
    c, (az, el) = (im.shape[0] - 1) / 2, sun(parse_time(r.utc), r.lon, r.lat)
    left = cv2.resize(im[130:270, 130:270], (480, 480), interpolation=cv2.INTER_CUBIC)
    v = SunView(1.0, (c, c), az, max(el, 15), 95.0, 200, 0.8).warp(im)
    right = cv2.resize(v, (480, 480), interpolation=cv2.INTER_CUBIC)
    for q in (left,):  # repères au milieu des bords : la machine jugée est au centre
        for x, y in ((240, 0), (240, 468), (0, 240), (468, 240)):
            cv2.line(q, (x, y), (x + 12 * (x != 240), y + 12 * (y != 240)), (0, 255, 255), 2)
    cv2.putText(left, str(r.no), (6, 30), 0, 1, (0, 255, 255), 2)
    # dans l'ombre redressée, une machine tournée vers la droite regarde vers « droite »
    cv2.putText(right, f"gauche {(az + 90) % 360:.0f}", (4, 472), 0, 0.5, (0, 255, 255), 1)
    cv2.putText(right, f"droite {(az - 90) % 360:.0f}", (375, 472), 0, 0.5, (0, 255, 255), 1)
    cv2.putText(right, f"fond {(az + 180) % 360:.0f}", (205, 16), 0, 0.5, (0, 255, 255), 1)
    return np.hstack([left, right, np.zeros((480, 8, 3), np.uint8)])


def planches(a):
    C, per = judged(a), 4
    cells = [cell(r, a.chips) for r in C[C.etat.isna()].itertuples()]
    for k in range(0, len(cells), per):
        q = cells[k:k + per]
        q += [np.zeros_like(cells[0])] * (per - len(q))
        cv2.imwrite(str(Path(a.out) / f"planche_{k // per:02d}.jpg"), np.vstack([np.hstack(q[:2]), np.hstack(q[2:])]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(len(cells), "cas,", -(-len(cells) // per), "planches")


def interval(k, n):
    """Intervalle de Wilson à 95 %."""
    if not n:
        return None
    z, p = 1.96, k / n
    m, d = (p + z * z / 2 / n) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return [round(float(max(m - d, 0)), 4), round(float(m + d), 4)]


def taux(a):
    D, J, res = readings(a), judged(a), {}
    if J.etat.isna().any():
        raise SystemExit(f"cas à annoter d'abord (étape planches) : {J.no[J.etat.isna()].tolist()}")
    J["azimut"] = J.azimut.astype(float)
    for n in names(a):
        total, q = int(D[f"{n}_ok"].sum()), J[J[f"{n}_ok"]].copy()
        q["faux"] = (q.etat == "aucune") | ((q.etat == "ok") & (np.abs(diff(q[f"{n}_lu"].astype(float), q.azimut)) > WRONG))
        s = q[~q.temoin & (q[f"{n}_ecart"] > FAR)]
        k, u = int(s.faux.sum()), int((s.etat == "illisible").sum())
        t = q[q.temoin & (q.etat == "ok")]
        res[n] = dict(acceptees=total, a_plus_de_45_du_vent=len(s), erreurs_franches=k, dont_sans_machine=int((s.etat == "aucune").sum()), illisibles=u, vraiment_tournees=len(s) - k - u,
                      taux=round(k / total, 4), intervalle_95=interval(k, total), taux_pessimiste=round((k + u) / total, 4), taux_corrige_4_3=round(k / total * 4 / 3, 4),
                      temoins=dict(juges=len(t), faux=int(t.faux.sum()), ecart_median_a_l_annotation=round(float(np.abs(diff(t[f"{n}_lu"].astype(float), t.azimut)).median()), 1)))
        print(n, json.dumps(res[n], ensure_ascii=False))
        print(s[s.faux][["no", "scn", "id", "v", "vent", f"{n}_lu", f"{n}_conf", "etat", "azimut"]].round(1).to_string(index=False))
    (Path(a.out) / "taux.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["comparer", "planches", "taux"])
    ap.add_argument("--sorties", nargs="+", default=[], help="version=dossier de sorties de « eolien run » ; sans dossier, version prise dans --lectures")
    ap.add_argument("--lectures", help="lectures.csv écrit par « comparer » (publié pour trois versions : results/vent_lectures.csv)")
    ap.add_argument("--prises", default="data/spot_dates.csv", help="prises.csv de 36_dated_scenes.py")
    ap.add_argument("--wind", type=float, default=5.5, help="vent minimal, m/s")
    ap.add_argument("--temoins", type=int, default=20)
    ap.add_argument("--chips", help="dossier des vignettes")
    ap.add_argument("--jugements")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    {"comparer": comparer, "planches": planches, "taux": taux}[a.etape](a)
