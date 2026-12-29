"""« eolien stopped » avec les machines repêchées en gros plan, sur satellite (docs/protocole_solutions.md, essai 42). À faire après 114, dans le même TRAVAIL.

    python scripts/117_close_up_stopped.py liste --monde data/monde --work TRAVAIL      # images ayant une lecture refusée -> data/monde/sc_test/gros.csv
    eolien run --manifest data/monde/sc_test/gros.csv --out TRAVAIL/gros --close-up 1.7 --workers 4
    python scripts/117_close_up_stopped.py verdicts --monde data/monde --work TRAVAIL   # -> results/satellite_gros_plan_verdicts.csv
    python scripts/117_close_up_stopped.py vignettes --monde data/monde --work TRAVAIL  # planches mélangées, et clé à part
    python scripts/117_close_up_stopped.py oeil --work TRAVAIL                          # TRAVAIL/g_oeil.csv (n, oeil) -> results/satellite_gros_plan_a_l_oeil.csv
    python scripts/117_close_up_stopped.py juger                                        # sans image -> results/satellite_gros_plan_bilan.json
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import stopped as st
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
TOLD, EYE, REPORT = (ROOT / "results" / f"satellite_gros_plan_{n}" for n in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
SEED, SPAN, SIDE, MOST = 91, 130, 400, 60  # tirage ; côté de la vignette (m, pixels) ; alertes regardées au plus


def listing(monde, work):
    d = pd.read_csv(ROOT / "results" / "satellite_isolees_verdicts.csv")
    names = {f.removesuffix(".jpg") + ".vrt" for f in d.file[(d.reason == st.REFUSED["review"]) & d.file.str.startswith("t_")]}
    lot = pd.read_csv(monde / "sc_test" / "lot.csv")
    lot = lot[lot.scene.isin(names)]
    lot.to_csv(monde / "sc_test" / "gros.csv", index=False)
    print(len(lot), "images")


def verdicts(monde, work):
    from eolien.era5 import nasa
    wind = pd.read_csv(monde / "vent.csv").set_index("file")
    memo = json.loads((work / "nasa.json").read_text())

    def second(points):
        names = [f"{la} {lo} {t:%Y-%m-%dT%H:%M:%S}" for la, lo, t in points]
        new = [k for k, n in enumerate(names) if n not in memo]
        for k in range(0, len(new), 20):
            memo.update(zip([names[i] for i in new[k:k + 20]], nasa([points[i] for i in new[k:k + 20]]), strict=True))
            (work / "nasa.json").write_text(json.dumps(memo))
        return [memo[n] for n in names]

    told = []
    for close in (False, True):
        rows = []
        for f in sorted((work / "lu").glob("t_*_rgb.csv")):
            g = work / "gros" / f.name if close and (work / "gros" / f.name).exists() else f
            w = wind.loc[f.stem + ".jpg"]
            near = pd.read_csv(g, dtype={"id": str}).set_index("id").close_up.astype(str).str.lower().eq("true") if close else {}
            rows += [r | dict(file=f.stem + ".jpg", wind=(float(w.v), float(w.vent)), gros=bool(near[r["id"]]) if close else False) for r in st.load([g])]
        told.append(pd.DataFrame(st.judge(rows, second)))
    a, b = told
    d = b.merge(a[["file", "id", "verdict", "yaw_deg"]].rename(columns={"verdict": "sans_gros_plan", "yaw_deg": "yaw_sans"}), on=["file", "id"], validate="1:1")
    for c in ("yaw_deg", "yaw_sans", "wind_from_deg", "wind_speed_ms", "off_wind_deg", "off_neighbours_deg", "second_wind_from_deg"):
        d[c] = pd.to_numeric(d[c], errors="coerce").round(1)
    d = d.sort_values(["file", "id"], kind="stable")
    d[["file", *[c for c in st.FIELDS if c != "wind_source"], "gros", "sans_gros_plan", "yaw_sans"]].to_csv(TOLD, index=False)
    print(int(d.gros.sum()), "lectures repêchées,", int((d.gros & (d.verdict != st.UNJUDGED)).sum()), "jugées")


def sheets(monde, work):
    import cv2
    d = pd.read_csv(TOLD, dtype={"id": str})
    new = d[(d.verdict == st.ALERT) & (d.sans_gros_plan != st.ALERT)]
    new = new.sample(min(len(new), MOST), random_state=SEED)
    calm = d[d.gros & (d.verdict == st.FINE)].sample(max(20, len(new)), random_state=SEED)
    both = pd.concat([new, calm]).sample(frac=1, random_state=SEED).reset_index(drop=True)
    both = both.merge(pd.read_csv(monde / "images.csv")[["file", "ox", "oy", "mean_pixel_width", "mean_pixel_height", "gsd"]], on="file")
    tiles = []
    for n, r in enumerate(both.itertuples()):
        im = cv2.imread(str(monde / "img" / r.file))
        x, y, half = (r.lon - r.ox) / r.mean_pixel_width, (r.oy - r.lat) / r.mean_pixel_height, int(SPAN / 2 / r.gsd)
        im = cv2.copyMakeBorder(im, half, half, half, half, cv2.BORDER_CONSTANT)[int(y):int(y) + 2 * half, int(x):int(x) + 2 * half]
        im = cv2.resize(im, (SIDE, SIDE), interpolation=cv2.INTER_CUBIC)
        cv2.putText(im, str(n), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((SIDE, SIDE, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(work / f"g_planche_{k // 12:02d}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["file", "id"]].to_csv(work / "g_cle.csv", index_label="n")
    print(len(both), "vignettes")


def eye(work):
    pd.read_csv(work / "g_cle.csv", dtype={"id": str}).merge(pd.read_csv(work / "g_oeil.csv"), on="n").to_csv(EYE, index=False)


def judge():
    known = pd.read_csv(EYE, dtype={"id": str}) if EYE.exists() else pd.DataFrame(dict(file=[], id=[], n=[], oeil=[])).astype({"file": str, "id": str, "n": float, "oeil": float})
    d = pd.read_csv(TOLD, dtype={"id": str}).merge(known, on=["file", "id"], how="left")
    d["vraie"] = np.abs(diff(d.oeil, d.wind_from_deg)) >= st.NEXT  # illisible : fausse
    new, before, after = d[(d.verdict == st.ALERT) & (d.sans_gros_plan != st.ALERT)], d.sans_gros_plan, d.verdict
    seen = new[new.n.notna()]
    calm = d[(d.verdict == st.FINE) & d.n.notna()]
    crowd = d[d.gros & (d.neighbours >= st.OTHERS) & d.off_neighbours_deg.notna()]
    usual = d[~d.gros & (d.neighbours >= st.OTHERS) & d.off_neighbours_deg.notna()]
    close = int((crowd.off_neighbours_deg.abs() < st.NEXT).sum())
    lost = int(((before == st.ALERT) & (after != st.ALERT)).sum())
    told, more = int((before != st.UNJUDGED).sum()), int((after != st.UNJUDGED).sum())
    out = dict(lectures=len(d), refusees_avant=int((d.yaw_sans.isna()).sum()), repechees=int(d.gros.sum()), jugees_avant=told, jugees_apres=more,
               avec_voisines=len(crowd), comme_leurs_voisines=close, lecture_normale_comme_voisines=round(float((usual.off_neighbours_deg.abs() < st.NEXT).mean()), 3),
               alertes_avant=int((before == st.ALERT).sum()), alertes_apres=int((after == st.ALERT).sum()), alertes_perdues=lost, nouvelles=len(new), regardees=len(seen), vraies=int(seen.vraie.sum()),
               temoins=len(calm), temoins_de_travers=int(calm.vraie.sum()), temoins_illisibles=int(calm.oeil.isna().sum()),
               critere_91=bool(len(crowd) >= 30 and close >= 0.95 * len(crowd)), critere_92=bool(len(seen) >= 10 and seen.vraie.sum() >= 0.9 * len(seen)) if len(known) else None, critere_93=bool(more >= 1.1 * told and lost <= 0.02 * (before == st.ALERT).sum()))
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["liste", "verdicts", "vignettes", "oeil", "juger"])
    ap.add_argument("--monde", type=Path)
    ap.add_argument("--work", type=Path)
    a = ap.parse_args()
    if a.etape == "juger":
        return judge()
    if a.etape == "oeil":
        return eye(a.work)
    return dict(liste=listing, verdicts=verdicts, vignettes=sheets)[a.etape](a.monde, a.work)


if __name__ == "__main__":
    main()
