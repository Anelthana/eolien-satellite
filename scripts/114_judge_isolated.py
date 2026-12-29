"""« eolien stopped » sur satellite : machines isolées et machines bloquées (docs/protocole_solutions.md, essai 40)

    python scripts/40_world_archive.py scenes --work data/monde --split val            # puis --split test, si besoin
    eolien run --manifest data/monde/sc_test/lot.csv --out TRAVAIL/lu --workers 4      # pareil pour sc_val
    python scripts/114_judge_isolated.py verdicts --monde data/monde --work TRAVAIL    # -> results/satellite_isolees_verdicts.csv
    python scripts/114_judge_isolated.py vignettes --monde data/monde --work TRAVAIL   # planches mélangées, et clé à part
    python scripts/114_judge_isolated.py oeil --work TRAVAIL                           # TRAVAIL/oeil.csv (n, oeil) -> results/satellite_isolees_a_l_oeil.csv
    python scripts/114_judge_isolated.py juger                                         # sans image -> results/satellite_isolees_bilan.json

Images : fMoW, non redistribuées ici. Vent : ERA5 (TRAVAIL de 40_world_archive.py) ; second avis : MERRA-2, par la commande elle-même.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import stopped as st
from eolien.era5 import nasa
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("blocked115", ROOT / "scripts" / "115_blocked_machines.py")
B = importlib.util.module_from_spec(_spec)  # la commande, plus la règle « machine bloquée », retirée depuis
_spec.loader.exec_module(B)
TOLD, EYE, REPORT = (ROOT / "results" / f"satellite_isolees_{n}" for n in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
SEED, SPAN, SIDE = 86, 130, 400  # tirage ; côté de la vignette (m, pixels)
MOST = 60  # alertes regardées au plus par famille


def kind(reason):
    return "bloquee" if reason.startswith("même position") else "isolee" if reason.startswith("machine isolée : ") else "voisines"


def verdicts(monde, work):
    wind = pd.read_csv(monde / "vent.csv").set_index("file")
    rows = []
    for f in sorted((work / "lu").glob("*_rgb.csv")):
        w = wind.loc[f.stem + ".jpg"]
        rows += [r | dict(file=f.stem + ".jpg", wind=(float(w.v), float(w.vent)), wind_source="ERA5") for r in st.load([f])]
    known = work / "nasa.json"
    memo = json.loads(known.read_text()) if known.exists() else {}

    def second(points):
        names = [f"{la} {lo} {t:%Y-%m-%dT%H:%M:%S}" for la, lo, t in points]
        new = [k for k, n in enumerate(names) if n not in memo]
        for k in range(0, len(new), 20):
            memo.update(zip([names[i] for i in new[k:k + 20]], nasa([points[i] for i in new[k:k + 20]]), strict=True))
            known.write_text(json.dumps(memo))
        return [memo[n] for n in names]

    told = pd.DataFrame(B.judged([dict(r) for r in rows], second))
    told["famille"] = [kind(r) if v == st.ALERT else "" for v, r in zip(told.verdict, told.reason, strict=True)]
    told = told.sort_values(["file", "id"], kind="stable")
    for name, ask in (("en_1.7.0", None), ("sans_bloquees", second)):  # la commande sans second avis, puis celle qui reste une fois la règle « bloquée » retirée
        q = pd.DataFrame(st.judge([dict(r) for r in rows], ask))
        told = told.merge(q[["file", "id", "verdict"]].rename(columns={"verdict": name}), on=["file", "id"])
    # Critère 87 : les machines qui ont trois voisines, jugées comme si elles étaient seules
    crowd = [r for r in rows if not r["reason"]]
    full = told.set_index(["file", "id"])
    hidden = []
    for r in crowd:
        q = full.loc[(r["file"], r["id"])]
        if q.neighbours != "" and q.neighbours >= st.OTHERS and q.off_wind_deg != "" and abs(q.off_wind_deg) >= st.OFF and r["sharp"] and r["wind"][0] >= st.WIND:
            hidden.append(dict(r))
    seen = {}
    for r in hidden:
        q = B.judged([r], second)[0]
        seen[q["file"], q["id"]] = kind(q["reason"]) if q["verdict"] == st.ALERT else q["verdict"]
    told["comme_seule"] = [seen.get(k, "") for k in zip(told.file, told.id, strict=True)]
    keep = ["file", *B.FIELDS, "famille", "en_1.7.0", "sans_bloquees", "comme_seule"]
    for c in ("yaw_deg", "wind_from_deg", "wind_speed_ms", "off_wind_deg", "off_neighbours_deg", "second_wind_from_deg"):
        told[c] = pd.to_numeric(told[c], errors="coerce").round(1)
    told[keep].drop(columns=["wind_source"]).to_csv(TOLD, index=False)
    print(told.verdict.value_counts().to_string())


def picked(d):
    """Alertes (toutes, ou MOST tirées au sort par famille), autant de témoins « pas d'alerte », et toutes les dates des machines bloquées."""
    alerts = pd.concat([q.sample(min(len(q), MOST), random_state=SEED) for _, q in d[d.verdict == st.ALERT].groupby("famille")])
    calm = d[d.verdict == st.FINE].sample(len(alerts), random_state=SEED)
    stuck = d[d.same_position_dates.notna()].drop_duplicates("id")
    dates = [d[(d.id == r.id) & d.yaw_deg.notna() & d.acquired.str[:10].between(r.same_position_from, r.same_position_to)].sort_values("p_front", ascending=False).drop_duplicates("acquired") for r in stuck.itertuples()]
    both = pd.concat([alerts, calm, *dates]).drop_duplicates(["file", "id"])
    return both.sample(frac=1, random_state=SEED).reset_index(drop=True)


def sheets(monde, work):
    import cv2
    where = pd.read_csv(monde / "images.csv")[["file", "ox", "oy", "mean_pixel_width", "mean_pixel_height", "gsd"]]
    both = picked(pd.read_csv(TOLD, dtype={"id": str})).merge(where, on="file")
    tiles = []
    for n, r in enumerate(both.itertuples()):
        im = cv2.imread(str(monde / "img" / r.file))
        x, y = (r.lon - r.ox) / r.mean_pixel_width, (r.oy - r.lat) / r.mean_pixel_height
        half = int(SPAN / 2 / r.gsd)
        im = cv2.copyMakeBorder(im, half, half, half, half, cv2.BORDER_CONSTANT)[int(y):int(y) + 2 * half, int(x):int(x) + 2 * half]
        im = cv2.resize(im, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, str(n), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((SIDE, SIDE, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(work / f"planche_{k // 12:02d}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["file", "id"]].to_csv(work / "cle.csv", index_label="n")
    print(len(both), "vignettes")


def eye(work):
    pd.read_csv(work / "cle.csv", dtype={"id": str}).merge(pd.read_csv(work / "oeil.csv"), on="n").to_csv(EYE, index=False)


def judge():
    d = pd.read_csv(TOLD, dtype={"id": str}).merge(pd.read_csv(EYE, dtype={"id": str}), on=["file", "id"], how="left")
    d["vue"] = d.n.notna()
    d["vraie"] = np.abs(diff(d.oeil, d.wind_from_deg)) >= st.NEXT  # illisible : fausse
    a = d[(d.verdict == st.ALERT) & d.vue]
    fam = {k: dict(alertes=int(((d.verdict == st.ALERT) & (d.famille == k)).sum()), regardees=len(q), vraies=int(q.vraie.sum())) for k, q in a.groupby("famille")}
    new = a[a.famille != "voisines"]
    calm = d[(d.verdict == st.FINE) & d.vue & d.same_position_dates.isna()]
    lone = d[d.comme_seule == "isolee"]
    contradicted = lone[np.abs(lone.off_neighbours_deg) >= st.NEXT]
    stuck = []
    for r in d[d.same_position_dates.notna()].drop_duplicates("id").itertuples():
        v = d[(d.id == r.id) & d.vue & d.acquired.str[:10].between(r.same_position_from, r.same_position_to)].oeil
        spread = None if v.isna().any() else float(np.abs(diff(v.to_numpy()[:, None], v.to_numpy()[None])).max())
        stuck.append(dict(id=r.id, lat=round(r.lat, 5), lon=round(r.lon, 5), dates=int(r.same_position_dates), du=r.same_position_from, au=r.same_position_to, ecart_a_l_oeil=spread, tenue=spread is not None and spread <= 30))
    out = dict(
        lectures=len(d), images=int(d.file.nunique()), verdicts=d.verdict.value_counts().to_dict(), alertes_en_1_7_0=int((d["en_1.7.0"] == st.ALERT).sum()), alertes_sans_bloquees=int((d.sans_bloquees == st.ALERT).sum()), familles=fam,
        a_verifier=d[d.verdict == st.CHECK].reason.value_counts().to_dict(), non_jugees=d[d.verdict == st.UNJUDGED].reason.value_counts().to_dict(),
        temoins=len(calm), temoins_de_travers=int(calm.vraie.sum()), temoins_illisibles=int(calm.oeil.isna().sum()),
        comme_seules=len(lone), comme_seules_confirmees_par_les_voisines=len(contradicted), bloquees=stuck)
    left = a[a.sans_bloquees == st.ALERT]
    out["toutes_sans_bloquees"] = dict(regardees=len(left), vraies=int(left.vraie.sum()))
    kept = a[(a.sans_bloquees == st.ALERT) & (a["en_1.7.0"] != st.ALERT)]
    out["nouvelles_sans_bloquees"] = dict(alertes=int(((d.sans_bloquees == st.ALERT) & (d["en_1.7.0"] != st.ALERT)).sum()), regardees=len(kept), vraies=int(kept.vraie.sum()))
    out |= dict(critere_86=bool(len(new) >= 10 and new.vraie.sum() >= 0.9 * len(new)), critere_87=bool(len(lone) >= 10 and len(contradicted) >= 0.9 * len(lone)),
                critere_88=bool(len(stuck) >= 3 and sum(s["tenue"] for s in stuck) >= 0.9 * len(stuck)))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["verdicts", "vignettes", "oeil", "juger"])
    ap.add_argument("--monde", type=Path)
    ap.add_argument("--work", type=Path)
    a = ap.parse_args()
    if a.etape == "verdicts":
        verdicts(a.monde, a.work)
    elif a.etape == "vignettes":
        sheets(a.monde, a.work)
    elif a.etape == "oeil":
        eye(a.work)
    else:
        judge()


if __name__ == "__main__":
    main()
