"""Petites éoliennes sans l'heure de la photo : la règle du score de présence (docs/protocole_petites.md).

Avant : 40_world_archive.py index, machines, puis images et scenes avec --split test (les images ne sont pas redistribuées).

  lire   lit sans heure, sans parc ni vent, les photos annotées de data/monde_jugements.csv -> results/petites_sans_heure.csv
  bilan  applique la règle à ces lectures et rend le verdict -> results/petites_sans_heure.json
"""
import argparse
import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

LIMIT, WRONG, RATIO, LOSS = 0.90, 30.0, 3.0, 0.10
OUT = Path("results/petites_sans_heure.csv")
KEEP = ["file", "id", "status", "yaw_deg", "confidence", "presence", "p_front", "half_width_90_deg", "reasons"]


def read(job):
    from eolien.engine import Engine
    from eolien.pipeline import Settings, process_scene, read_positions
    logging.disable(logging.WARNING)
    folder, rows = job
    engine, out = Engine(threads=1), []
    for r in rows:
        s = Settings(off_nadir=r["off_nadir"], view_azimuth=r["view_azimuth"], use_context=False, use_metadata=False)
        got, _ = process_scene(folder / r["scene"], read_positions(folder / r["positions"]), engine, s)
        out += [dict(q, file=r["scene"][:-4] + ".jpg") for q in got]
    return out


def lire(a):
    J, folder = pd.read_csv(a.jugements), a.work / "sc_test"
    L = pd.read_csv(folder / "lot.csv")
    L = L[(L.scene.str[:-4] + ".jpg").isin(J.file)].to_dict("records")
    with ProcessPoolExecutor(a.workers) as ex:
        D = pd.DataFrame([r for q in ex.map(read, [(folder, L[k::16]) for k in range(16)]) for r in q])
    D = J[["file", "id"]].merge(D[KEEP], on=["file", "id"], validate="one_to_one")
    D.round(4).to_csv(OUT, index=False)
    print(len(J), "machines annotées,", len(D), "lues")


def bilan(a):
    D = pd.read_csv(a.jugements).merge(pd.read_csv(OUT), on=["file", "id"], validate="one_to_one")
    k = D[D.status == "ok"].copy()
    k["faux"] = (k.etat == "aucune") | (np.abs(diff(k.yaw_deg, k.azimut.astype(float))) > WRONG)
    out = dict(annotees=len(D), acceptees=len(k), seuil=LIMIT)
    for name, q in (("toutes", k), ("tirage_au_sort", k[k.tirage.astype(bool)])):
        r, g = q[q.presence < LIMIT], q[q.presence >= LIMIT]
        out[name] = dict(refusees=len(r), refusees_fausses=int(r.faux.sum()), gardees=len(g), gardees_fausses=int(g.faux.sum()),
                         taux_refusees=round(float(r.faux.mean()), 4), taux_gardees=round(float(g.faux.mean()), 4),
                         bonnes_perdues=round(float((~r.faux).sum() / (~q.faux).sum()), 4))
    t = out["toutes"]
    out["criteres"] = dict(erreurs_trois_fois_plus_frequentes=t["taux_refusees"] >= RATIO * t["taux_gardees"], perte_de_10_pourcent_au_plus=t["bonnes_perdues"] <= LOSS)
    out["livree"] = all(out["criteres"].values())
    OUT.with_suffix(".json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["lire", "bilan"])
    ap.add_argument("--work", type=Path, default=Path("data/monde"))
    ap.add_argument("--jugements", type=Path, default=Path("data/monde_jugements.csv"))
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    dict(lire=lire, bilan=bilan)[a.etape](a)
