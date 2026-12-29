"""Machine bloquée : même position à plusieurs dates pendant que le vent tourne. Règle essayée, puis retirée de « eolien stopped ». Cinq dates de photos danoises, face à l'œil et à la production publiée par l'État (docs/protocole_solutions.md, essai 41)

    python scripts/115_blocked_machines.py completer --lu LOT38/lu LOT39/lu --data vinddata.xlsx --passe historique.xlsx --work LOT41 --part 0/4    # les machines écartées de l'essai 39
    python scripts/115_blocked_machines.py verdicts --lu LOT38/lu LOT39/lu LOT41/lu --data vinddata.xlsx --passe historique.xlsx --work LOT41    # -> results/danemark_bloquees_verdicts.csv
    python scripts/115_blocked_machines.py vignettes --sol LOT38/sol LOT39/sol LOT41/sol --work TRAVAIL                              # planches mélangées, et clé à part
    python scripts/115_blocked_machines.py oeil --work TRAVAIL                                                             # TRAVAIL/oeil.csv (n, oeil) -> results/danemark_bloquees_a_l_oeil.csv
    python scripts/115_blocked_machines.py juger                                                                           # sans image -> results/danemark_bloquees_bilan.json

LOT38 et LOT39 : dossiers de travail de scripts/113_judge_stopped.py (photos Skråfoto de 2017 à 2025, à 50 cm). Vent : ERA5, déjà dans les verdicts publiés. Production : Energistyrelsen.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from eolien import stopped as st
from eolien.era5 import open_store, wind_100m
from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
WIND = [ROOT / "results" / f"danemark_{n}_verdicts.csv" for n in ("commande", "corrigee")]
TOLD, EYE, REPORT = (ROOT / "results" / f"danemark_bloquees_{n}" for n in ("verdicts.csv", "a_l_oeil.csv", "bilan.json"))
SEED, MOST, CALM = 89, 20, 10  # tirage ; machines bloquées regardées au plus ; machines témoins
STILL, DATES, TURNED, LIGHT = 20.0, 3, 60.0, 3.0  # bloquée : même position à (°), dates au moins, vent qui a tourné d'autant (°), vent à partir duquel il compte (m/s)
FIELDS = [*st.FIELDS, "same_position_dates", "same_position_from", "same_position_to"]
LOW, HOLD, NEAR = 0.2, 30, 12  # production, rapportée à celle des NEAR voisines, sous laquelle la machine ne marche pas ; écart permis entre dates (°)


def sibling(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def complete(a):
    """Les machines regardées aux essais 34 et 38, donc les alertes, avaient été écartées de l'essai 39 : il leur manque des dates. On les lit toutes."""
    H = sibling("113_judge_stopped")
    done = {f.name[:-len(".report.json")] for d in a.lu for f in d.glob("*.report.json")}
    H.YEARS = (2017, 2019, 2021, 2023, 2025)
    H.TRIAL = 39
    skipped = H.seen_before()
    every = set(sibling("110_danish_alerts").register(a.data, a.passe)[0].gsrn)
    wanted = {g for g in skipped if any(f"{g}_{y}" not in done for y in H.YEARS)}
    H.seen_before = lambda: every - wanted
    H.read(a)


def blocked(rows):
    """Machine de travers restée dans la même position à plusieurs dates pendant que le vent tournait : elle ne le suit plus."""
    by = {}
    for r in rows:
        if r["sharp"] and r["when"] and not r["reason"].startswith("avant et arrière"):
            by.setdefault(r["id"], []).append(r)
    for seen in by.values():
        seen.sort(key=lambda r: r["when"])
        for r in (r for r in seen if r["verdict"] in (st.ALERT, st.CHECK, st.DOUBT)):
            i = j = next(k for k, q in enumerate(seen) if q is r)
            like = [abs(diff(q["yaw_deg"], r["yaw_deg"])) <= STILL and math.hypot((q["lat"] - r["lat"]) * 111.3, float(diff(q["lon"], r["lon"])) * math.cos(math.radians(r["lat"])) * 111.3) < 0.05
                    for q in seen]
            while i and like[i - 1]:
                i -= 1
            while j + 1 < len(seen) and like[j + 1]:
                j += 1
            days = {f"{q['when']:%Y-%m-%d}": q for q in seen[i:j + 1]}
            blows = [q for q in days.values() if q["wind"] and q["wind"][0] >= LIGHT]
            away = sum(abs(diff(q["yaw_deg"], q["wind"][1])) >= st.OFF for q in blows)
            turned = max((abs(diff(a["wind"][1], b["wind"][1])) for a in blows for b in blows), default=0)
            if len(days) >= DATES and away >= 2 and turned >= TURNED:
                r.update(verdict=st.ALERT, reason="même position à plusieurs dates alors que le vent a tourné : sans doute bloquée", same_position_dates=len(days), same_position_from=min(days), same_position_to=max(days))


def judged(rows, second=None):
    """« eolien stopped », puis la règle « bloquée » : essayée aux essais 40 et 41, puis retirée de la commande."""
    for r in rows:
        r.update(same_position_dates="", same_position_from="", same_position_to="")
    rows = st.judge(rows, second)
    blocked(rows)
    return rows


def verdicts(a):
    from scipy.spatial import cKDTree
    wind = pd.concat([pd.read_csv(f, dtype={"id": str}) for f in WIND]).drop_duplicates(["id", "acquired"]).set_index(["id", "acquired"])
    rows = st.load([f for d in a.lu for f in sorted(d.glob("*.csv"))])
    for r in rows:
        if (r["id"], r["acquired"]) in wind.index:
            w = wind.loc[(r["id"], r["acquired"])]
            if pd.notna(w.wind_speed_ms):
                r.update(wind=(float(w.wind_speed_ms), float(w.wind_from_deg)), wind_source="ERA5")
    known = a.work / "vent.json"
    memo = json.loads(known.read_text()) if known.exists() else {}

    def ask(points):
        """ERA5, lu dans l'archive publique de Google (pip install "eolien[era5]"), gardé au fur et à mesure."""
        names = [f"{la} {lo} {t:%Y-%m-%dT%H:%M:%S}" for la, lo, t in points]
        todo = {n: p for n, p in zip(names, points, strict=True) if n not in memo}
        print(len(points), "vents,", len(todo), "à demander")
        g = open_store() if todo else None
        with cf.ThreadPoolExecutor(12) as ex:
            for k, (n, w) in enumerate(zip(todo, ex.map(lambda p: wind_100m(g, *p), todo.values()), strict=True)):
                memo[n] = [float(v) for v in w]
                if k % 50 == 49 or k == len(todo) - 1:
                    known.write_text(json.dumps(memo))
        return [memo[n] for n in names]

    st.set_wind(rows, ask=ask)  # seulement les dates ajoutées
    told = pd.DataFrame(judged(rows)).drop_duplicates(["id", "acquired"])[FIELDS]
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
    told = told[told.id.isin(many[many >= DATES].index)].sort_values(["id", "acquired"])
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


def longest(yaw):
    """Nombre de dates de suite dans la même position."""
    return max(j - i for i in range(len(yaw)) for j in range(i + 1, len(yaw) + 1) if np.abs(diff(yaw[i:j][:, None], yaw[i:j][None])).max() <= STILL)


def judge():
    d = pd.read_csv(TOLD, dtype={"id": str})
    if d.same_position_dates.notna().any():
        d = d.merge(pd.read_csv(EYE, dtype={"id": str}), on=["id", "acquired"], how="left")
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
    same = {i: longest(q.sort_values("acquired").yaw_deg.to_numpy()) for i, q in d[d.yaw_deg.notna()].groupby("id")}
    told = set(d.id[d.verdict.isin((st.ALERT, st.CHECK, st.DOUBT))])
    ok = sum(x["tenue"] for x in held), sum(x["arretee"] for x in still)
    out = dict(machines=int(d.id.nunique()), machines_bloquees=len(s), meme_position_a_trois_dates=sum(v >= DATES for v in same.values()), machines_signalees_a_une_date=len(told),
               signalees_meme_position_a_trois_dates=sum(same[i] >= DATES for i in told), regardees=held, production=still, autres_machines_avec_production=int(others.id.nunique()),
               autres_mois=len(others), autres_mois_sans_production=int((others.production_voisines < LOW).sum()),
               critere_89=bool(len(held) >= 5 and ok[0] >= 0.9 * len(held)), critere_90=bool(ok[1] >= 0.8 * len(still)) if len(still) >= 5 else None)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["completer", "verdicts", "vignettes", "oeil", "juger"])
    ap.add_argument("--lu", type=Path, nargs="+")
    ap.add_argument("--sol", type=Path, nargs="+")
    for k in ("--data", "--passe", "--work"):
        ap.add_argument(k, type=Path)
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    if a.etape == "oeil":
        pd.read_csv(a.work / "cle.csv", dtype={"id": str}).merge(pd.read_csv(a.work / "oeil.csv"), on="n", validate="1:1").to_csv(EYE, index=False)
    else:
        judge() if a.etape == "juger" else dict(completer=complete, verdicts=verdicts, vignettes=sheets)[a.etape](a)


if __name__ == "__main__":
    main()
