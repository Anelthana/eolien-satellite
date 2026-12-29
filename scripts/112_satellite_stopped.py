"""Machines à l'arrêt sur de vraies images satellite : l'alerte est-elle vraie ? (docs/protocole_solutions.md, essai 37)

    python scripts/112_satellite_stopped.py vignettes --images data/monde/img --work TRAVAIL    # planches mélangées et clé à part
    python scripts/112_satellite_stopped.py oeil --work TRAVAIL                           # TRAVAIL/oeil.csv (n, oeil) -> results/satellite_arret_a_l_oeil.csv
    python scripts/112_satellite_stopped.py juger                                         # sans image -> results/satellite_arret_bilan.json

Images : fMoW (DigitalGlobe/Maxar, 2010 à 2017), non redistribuées ici. Lectures : results/libre_lectures.csv, colonnes « apres », réseaux livrés depuis la 1.5.0.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
READ, PLACE, EYE, REPORT = (ROOT / "results" / f for f in ("libre_lectures.csv", "gros_plan_lectures.csv", "satellite_arret_a_l_oeil.csv", "satellite_arret_bilan.json"))
OLD = [ROOT / "data" / f for f in ("monde_jugements.csv", "gros_plan_jugements.csv", "libre_jugements.csv", "monde_jugements_1.6.0.csv", "dinov3_jugements.csv", "gros_plan_jugements_1.6.0.csv")]
CONF, WIND, OFF, NEXT, SPAN = 0.8, 5, 60, 45, 130  # comme l'essai 34 ; côté de la vignette (m)


def cases():
    """Lectures jugeables, alertes, et annotations déjà faites à l'aveugle lors d'autres examens."""
    d = pd.read_csv(READ, dtype={"id": str}).drop(columns=["etat", "azimut"])
    d = d[d.apres_statut.eq("ok") & (d.apres_conf >= CONF) & (d.v >= WIND)].copy()
    d["alerte"] = np.abs(diff(d.apres_lu.to_numpy(), d.vent.to_numpy())) >= OFF
    old = pd.concat([pd.read_csv(f, dtype={"id": str})[["file", "id", "azimut"]] for f in OLD]).dropna().drop_duplicates(["file", "id"])
    return d.merge(old, on=["file", "id"], how="left").reset_index(drop=True)


def sheets(images, work):
    import cv2
    work.mkdir(parents=True, exist_ok=True)
    place = pd.read_csv(PLACE, dtype={"id": str})[["file", "id", "gsd", "lon", "lat"]]
    where = pd.read_csv(images.parent / "images.csv")[["file", "ox", "oy", "mean_pixel_width", "mean_pixel_height"]]
    d = cases().merge(place, on=["file", "id"]).merge(where, on="file")
    new = d[d.azimut.isna()]
    pick = new[new.alerte]
    both = pd.concat([pick, new[~new.alerte].sample(len(pick), random_state=81)]).sample(frac=1, random_state=81).reset_index(drop=True)
    tiles = []
    for n, r in enumerate(both.itertuples()):
        im = cv2.imread(str(images / r.file))
        x, y = (r.lon - r.ox) / r.mean_pixel_width, (r.oy - r.lat) / r.mean_pixel_height
        half = int(SPAN / 2 / r.gsd)
        im = cv2.copyMakeBorder(im, half, half, half, half, cv2.BORDER_CONSTANT)[int(y):int(y) + 2 * half, int(x):int(x) + 2 * half]
        im = cv2.resize(im, (400, 400), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, str(n), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((400, 400, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(work / f"planche_{k // 12}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["file", "id", "country_code", "alerte", "vent"]].to_csv(work / "cle.csv", index_label="n")
    print(len(both), "vignettes")


def eye(work):
    e = pd.read_csv(work / "cle.csv", dtype={"id": str}).merge(pd.read_csv(work / "oeil.csv"), on="n")
    e.to_csv(EYE, index=False)


def around(d):
    """Après coup : écart de chaque alerte à la médiane des machines lues à moins de 20 km et d'une heure (trois au moins, sinon vide), puis vrai si deux au moins, et la majorité, regardent comme elle."""
    place = pd.read_csv(PLACE, dtype={"id": str})[["file", "id", "timestamp", "lon", "lat"]]
    a = pd.read_csv(READ, dtype={"id": str}).merge(place, on=["file", "id"])
    a = a[a.apres_statut.eq("ok")]
    t, out, same = pd.to_datetime(a.timestamp, utc=True), [], []
    for r in d.merge(place, on=["file", "id"], how="left").itertuples():
        far = np.hypot((a.lon - r.lon) * np.cos(np.radians(r.lat)), a.lat - r.lat) * 111
        v = a.apres_lu[(a.id != r.id) & (far <= 20) & ((t - pd.Timestamp(r.timestamp)).abs() <= pd.Timedelta("1h"))].to_numpy()
        out.append(float(diff(r.apres_lu, v[0] + np.median(diff(v, v[0])))) if len(v) >= 3 else np.nan)
        same.append(bool(len(v) >= 2 and (np.abs(diff(v, r.apres_lu)) < NEXT).sum() > max(1, len(v) / 2)))
    return np.array(out), np.array(same)


def judge():
    d, e = cases(), pd.read_csv(EYE, dtype={"id": str})
    off = np.abs(diff(e.oeil.to_numpy(float), e.vent.to_numpy())) >= NEXT  # illisible : compté comme faux
    a, old = d[d.alerte], d[d.alerte & d.azimut.notna()]
    right = np.abs(diff(old.azimut.to_numpy(), old.vent.to_numpy())) >= NEXT
    out = dict(jugeables=len(d), alertes=len(a), pays=int(a.country_code.nunique()), deja_annotees=len(old), deja_annotees_vraies=int(right.sum()), neuves=int(e.alerte.sum()), neuves_vraies=int((off & e.alerte).sum()), neuves_illisibles=int((e.oeil.isna() & e.alerte).sum()),
               temoins=int((~e.alerte).sum()), temoins_de_travers=int((off & ~e.alerte).sum()))
    a = a.merge(e[["file", "id", "oeil"]], on=["file", "id"], how="left")
    beside, same = around(a)
    seen = np.abs(diff(a.oeil.fillna(a.azimut).to_numpy(float), a.vent.to_numpy())) >= NEXT
    alone, apart = np.isnan(beside), np.abs(beside) >= NEXT
    out["apres_coup"] = dict(sans_voisines=int(alone.sum()), contredites_par_les_voisines=int(apart.sum()), dont_vraies=int((apart & seen).sum()), d_accord_avec_les_voisines=int((~alone & ~apart).sum()), tournees_comme_leurs_voisines=int(same.sum()))
    out["critere_81"] = bool(out["neuves_vraies"] >= 0.8 * out["neuves"])
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("vignettes", "oeil", "juger"))
    ap.add_argument("--images", type=Path)
    ap.add_argument("--work", type=Path)
    a = ap.parse_args()
    sheets(a.images, a.work) if a.cmd == "vignettes" else eye(a.work) if a.cmd == "oeil" else judge()


if __name__ == "__main__":
    main()
