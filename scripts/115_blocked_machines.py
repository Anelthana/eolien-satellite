"""Machines dites bloquées par « eolien stopped » : cinq dates de photos danoises, face à l'œil et à la production publiée par l'État (docs/protocole_solutions.md, essai 41)

    python scripts/115_blocked_machines.py verdicts --lu LOT38/lu LOT39/lu --data vinddata.xlsx --passe historique.xlsx    # -> results/danemark_bloquees_verdicts.csv
    python scripts/115_blocked_machines.py vignettes --sol LOT38/sol LOT39/sol --work TRAVAIL                              # planches mélangées, et clé à part
    python scripts/115_blocked_machines.py oeil --work TRAVAIL                                                             # TRAVAIL/oeil.csv (n, oeil) -> results/danemark_bloquees_a_l_oeil.csv
    python scripts/115_blocked_machines.py juger                                                                           # sans image -> results/danemark_bloquees_bilan.json

LOT38 et LOT39 : dossiers de travail de scripts/113_judge_stopped.py (photos Skråfoto de 2017 à 2025, à 50 cm). Vent : ERA5, déjà dans les verdicts publiés. Production : Energistyrelsen.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import stopped as st
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
WIND = [ROOT / "results" / f"danemark_{n}_verdicts.csv" for n in ("commande", "corrigee")]
TOLD, EYE, REPORT = (ROOT / "results" / f"danemark_bloquees_{n}" for n in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
SEED, MOST, CALM = 89, 20, 10  # tirage ; machines bloquées regardées au plus ; machines témoins
LOW, HOLD, NEAR = 0.2, 30, 12  # production, rapportée à celle des NEAR voisines, sous laquelle la machine ne marche pas ; écart permis entre dates (°)


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def verdicts(a):
    from scipy.spatial import cKDTree
    wind = pd.concat([pd.read_csv(f, dtype={"id": str}) for f in WIND]).drop_duplicates(["id", "acquired"]).set_index(["id", "acquired"])
    rows = st.load([f for d in a.lu for f in sorted(d.glob("*.csv"))])
    for r in rows:
        if (r["id"], r["acquired"]) in wind.index:
            w = wind.loc[(r["id"], r["acquired"])]
            if pd.notna(w.wind_speed_ms):
                r.update(wind=(float(w.wind_speed_ms), float(w.wind_from_deg)), wind_source="ERA5")
    told = pd.DataFrame(st.judge(rows)).drop_duplicates(["id", "acquired"])[st.FIELDS]
    for c in ("yaw_deg", "wind_from_deg", "wind_speed_ms", "off_wind_deg", "off_neighbours_deg"):
        told[c] = pd.to_numeric(told[c], errors="coerce").round(1)
    m, power = sibling("110_danish_alerts").register(a.data, a.passe)
    own = m.set_index("gsrn").reindex(power.index)
    keep = (own.rotor >= 25).to_numpy() & own.x.notna().to_numpy() & (power.notna().sum(axis=1) >= 6).to_numpy()
    own, V = own[keep], power[keep].to_numpy() / own.rotor[keep].to_numpy()[:, None] ** 2
    xy, rank, months = own[["x", "y"]].to_numpy(), {g: i for i, g in enumerate(own.index)}, {c: i for i, c in enumerate(power.columns)}
    tree, share = cKDTree(xy), []
    for who, month in zip(told.id, told.acquired.str[:7], strict=True):
        got = np.nan
        if who in rank and month in months:
            i = rank[who]
            js = tree.query(xy[i], k=NEAR + 1)[1]
            around = V[js[js != i][:NEAR], months[month]]
            if np.isfinite(around).any() and np.nanmedian(around) > 0:
                got = V[i, months[month]] / np.nanmedian(around)
        share.append(got)
    told["production_voisines"] = np.round(share, 3)
    many = told[told.yaw_deg.notna()].groupby("id").acquired.nunique()
    told = told[told.id.isin(many[many >= st.DATES].index)].sort_values(["id", "acquired"])
    told.drop(columns=["wind_source", "second_wind_from_deg"]).to_csv(TOLD, index=False)
    print(told.id.nunique(), "machines à trois dates ou plus,", told.id[told.same_position_dates != ""].nunique(), "dites bloquées")


def spans(d):
    """Une ligne par machine bloquée : la plus longue suite de dates annoncée."""
    return d[d.same_position_dates.notna()].sort_values("same_position_dates", ascending=False).drop_duplicates("id")


def during(d, r):
    return d[(d.id == r.id) & d.yaw_deg.notna() & d.acquired.str[:10].between(r.same_position_from, r.same_position_to)]


def sheets(a):
    import cv2
    d = pd.read_csv(TOLD, dtype={"id": str})
    s = spans(d)
    stuck = s.sample(min(len(s), MOST), random_state=SEED)
    calm = d[~d.id.isin(s.id) & (d.verdict == st.FINE)].drop_duplicates("id").sample(CALM, random_state=SEED)
    both = pd.concat([*(during(d, r) for r in stuck.itertuples()), d[d.id.isin(calm.id) & d.yaw_deg.notna()]]).sample(frac=1, random_state=SEED).reset_index(drop=True)
    tiles = []
    for n, r in enumerate(both.itertuples()):
        f = next(p for q in a.sol if (p := q / f"{r.id}_{r.acquired[:4]}.jpg").exists())
        im = cv2.resize(cv2.imread(str(f))[210:390, 210:390], (450, 450), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, str(n), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    a.work.mkdir(parents=True, exist_ok=True)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((450, 450, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(a.work / f"planche_{k // 12:02d}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["id", "acquired"]].to_csv(a.work / "cle.csv", index_label="n")
    print(len(both), "vignettes")


def judge():
    d = pd.read_csv(TOLD, dtype={"id": str}).merge(pd.read_csv(EYE, dtype={"id": str}), on=["id", "acquired"], how="left")
    s, held, still = spans(d), [], []
    for r in s.itertuples():
        q = during(d, r)
        if q.n.notna().all():
            wide = None if q.oeil.isna().any() else float(np.abs(diff(q.oeil.to_numpy()[:, None], q.oeil.to_numpy()[None])).max())
            held.append(dict(id=r.id, lat=round(r.lat, 5), lon=round(r.lon, 5), dates=int(r.same_position_dates), du=r.same_position_from, au=r.same_position_to, ecart_a_l_oeil=wide, tenue=wide is not None and wide <= HOLD))
        made = q.production_voisines.dropna()
        if len(made):
            still.append(dict(id=r.id, production=made.round(3).tolist(), arretee=bool((made < LOW).all())))
    others = d[~d.id.isin(s.id) & d.production_voisines.notna()]
    ok = sum(x["tenue"] for x in held), sum(x["arretee"] for x in still)
    out = dict(machines=int(d.id.nunique()), machines_bloquees=len(s), regardees=held, production=still, autres_machines_avec_production=int(others.id.nunique()),
               autres_mois=len(others), autres_mois_sans_production=int((others.production_voisines < LOW).sum()),
               critere_89=bool(len(held) >= 5 and ok[0] >= 0.9 * len(held)), critere_90=bool(ok[1] >= 0.8 * len(still)) if len(still) >= 5 else None)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["verdicts", "vignettes", "oeil", "juger"])
    ap.add_argument("--lu", type=Path, nargs="+")
    ap.add_argument("--sol", type=Path, nargs="+")
    for k in ("--data", "--passe", "--work"):
        ap.add_argument(k, type=Path)
    a = ap.parse_args()
    if a.etape == "oeil":
        pd.read_csv(a.work / "cle.csv", dtype={"id": str}).merge(pd.read_csv(a.work / "oeil.csv"), on="n", validate="1:1").to_csv(EYE, index=False)
    else:
        judge() if a.etape == "juger" else dict(verdicts=verdicts, vignettes=sheets)[a.etape](a)


if __name__ == "__main__":
    main()
