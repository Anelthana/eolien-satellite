"""Voir un long arrêt sur Sentinel-2, pris en entier : grandes éoliennes que le registre allemand déclare arrêtées (docs/protocole_solutions.md, essai 48).

    python scripts/123_german_stops.py choisir --registre bnetza_mastr_wind_raw.csv.zip     # -> data/arrets_allemands.csv
    python scripts/123_german_stops.py regler                                               # le seuil, sur des machines déjà vues
    python scripts/123_german_stops.py lire --work T --part 0/6                             # un arrêt et ses voisines par part
    python scripts/123_german_stops.py mesurer --work T                                     # -> results/arrets_allemands_vues.csv
    python scripts/123_german_stops.py juger                                                # sans image -> results/arrets_allemands_bilan.json

Registre : Marktstammdatenregister, © Bundesnetzagentur, Datenlizenz Deutschland, Namensnennung 2.0, copie d'open-MaStR du 9 février 2025 (https://zenodo.org/records/14843222).
Images : données Copernicus Sentinel modifiées, lues par morceaux dans l'archive publique d'AWS.
"""
import argparse
import importlib.util
import json
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STOPS, VIEWS, REPORT = ROOT / "data" / "arrets_allemands.csv", ROOT / "results" / "arrets_allemands_vues.csv", ROOT / "results" / "arrets_allemands_bilan.json"
MODEL = ROOT / "results" / "sentinel_mois_modele.json"
END = "2025-02-09"  # date de la copie du registre : après, l'état n'est pas connu
ROTOR, DAYS, NEAR, SAME, MOST, LEAST = 70, 21, 4000, 2, 8, 3  # rotor (m) ; durée ; voisines : distance (m), écart de rotor (m), nombre au plus et au moins
BEFORE, AFTER, CLOUDS = 3, 1, 60  # années regardées avant et après ; nuages de la scène (%)
CLEAR, LOOSE = 0.7, 0.5  # ressemblance au fond d'une vue nette ; filtre plus large, essayé après le verdict
VUES, LIMIT = 8, 2.0  # vues nettes de l'arrêt entier ; écart à partir duquel une machine est signalée


def load(name):
    spec = importlib.util.spec_from_file_location("s" + name[:3], ROOT / "scripts" / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def choisir(a):
    d = pd.read_csv(a.registre, dtype=str, low_memory=False)
    stop, back, gone, start = (pd.to_datetime(d[c], errors="coerce") for c in ("DatumBeginnVoruebergehendeStilllegung", "DatumWiederaufnahmeBetrieb", "DatumEndgueltigeStilllegung", "Inbetriebnahmedatum"))
    r, lon, lat = (pd.to_numeric(d[c], errors="coerce") for c in ("Rotordurchmesser", "Laengengrad", "Breitengrad"))
    name = d.Typenbezeichnung.fillna("").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    until, rows = back.fillna(gone).fillna(pd.Timestamp(END)), []
    for i in d.index[(r >= ROTOR) & ((until - stop).dt.days >= DAYS) & lon.notna()]:
        far = np.hypot((lon - lon[i]) * np.cos(np.radians(lat[i])), lat - lat[i]) * 111320
        ok = (far < NEAR) & (far > 1) & ((r - r[i]).abs() <= SAME) & (start < stop[i]) & ~(gone < until[i]) & stop.isna()
        k = pd.DataFrame(dict(far=far[ok], other=name[ok] != name[i])).sort_values(["other", "far"]).index[:MOST]
        if len(k) >= LEAST:
            rows += [dict(arret=d.EinheitMastrNummer[i], id=d.EinheitMastrNummer[j], arretee=j == i, debut=f"{stop[i]:%Y-%m-%d}", fin=f"{until[i]:%Y-%m-%d}", repart=pd.notna(back[i]), modele=d.Typenbezeichnung[j], rotor=r[j],
                          mise_en_service=f"{start[j]:%Y-%m-%d}", lon=round(lon[j], 6), lat=round(lat[j], 6)) for j in [i, *k]]
    pd.DataFrame(rows).to_csv(STOPS, index=False)
    print(len({q["arret"] for q in rows}), "arrêts", len(rows), "lignes")


def span(g):
    a, b, year = pd.Timestamp(g.debut.iloc[0]), pd.Timestamp(g.fin.iloc[0]), pd.Timedelta(days=365)
    return max(a - BEFORE * year, pd.Timestamp("2017-01-01"), pd.Timestamp(g.mise_en_service.max())), min(b + AFTER * year, pd.Timestamp(END))


def lire(a):
    s119, d = load("119_sentinel_spinning.py"), pd.read_csv(STOPS)
    part, parts = map(int, a.part.split("/"))
    for stop in list(dict.fromkeys(d.arret))[part::parts]:
        g = d[d.arret == stop].reset_index(drop=True)
        first, last = span(g)
        cuts = pd.date_range(first, last, freq="182D").tolist() + [last]
        scenes = s119.search(g.lon[0], g.lat[0], [(f"{x:%Y-%m-%d}", f"{y - pd.Timedelta(days=1):%Y-%m-%d}") for x, y in zip(cuts, cuts[1:], strict=False) if (y - x).days > 1], CLOUDS)
        with ThreadPoolExecutor(20) as ex:
            got = list(ex.map(lambda q, x, y: s119.chips(q, x, y), scenes.itertuples(), repeat(g.lon.to_numpy()), repeat(g.lat.to_numpy())))
        rows = [(stop, g.id[j], q.scene, q.heure.to_datetime64(), im) for q, h in zip(scenes.itertuples(), got) if not isinstance(h, str) for j, im in h]
        np.savez_compressed(a.work / f"allemagne_{stop}.npz", **{c: [q[k] for q in rows] for k, c in enumerate(("groupe", "id", "scene", "heure", "im"))})
        print(stop, len(scenes), "passages", len(rows), "vignettes", sum(isinstance(h, str) for h in got), "erreurs", flush=True)


def measure(file):
    """Notes de l'essai 45. Le fond ne vient jamais de l'arrêt lui-même, ni pour la machine arrêtée, ni pour ses voisines : sinon un arrêt de deux ans s'effacerait."""
    s119, p = load("119_sentinel_spinning.py"), np.load(file)
    d = pd.DataFrame({c: p[c] for c in ("groupe", "id", "scene", "heure")})
    q = pd.read_csv(STOPS).set_index("arret").loc[d.groupe[0]].iloc[0]
    d["pendant"] = (d.heure >= q.debut) & (d.heure < q.fin)
    x, fond = s119.residues(d, p["im"].astype("float32"), d.pendant.to_numpy())
    keep = np.flatnonzero(fond > LOOSE)
    return d.iloc[keep].assign(fond=fond[keep].round(3), note=s119.score(json.loads(MODEL.read_text("utf-8")), s119.inputs(pd.DataFrame([s119.features(x[i]) for i in keep]))).round(3))


def mesurer(a):
    with ProcessPoolExecutor(a.processus) as ex:
        d = pd.concat(ex.map(measure, sorted(a.work.glob("allemagne_*.npz"))))
    d.sort_values(["groupe", "id", "heure"]).to_csv(VIEWS, index=False)
    print(d.groupby(["groupe", "pendant"]).scene.nunique().unstack().to_string())  # combien de vues nettes, sans montrer les notes


def regler():
    """Le seuil, sur les machines déjà vues : Danemark (essai 46) et Hill of Towie. Affiche, n'écrit rien."""
    a = pd.concat([pd.read_csv(ROOT / "results" / f"sentinel_voisines_{k}.csv", dtype={"id": str, "groupe": str}).assign(lot=k) for k in ("rodage", "jugement")])
    b = pd.read_csv(ROOT / "results" / "sentinel_voisines_pannes.csv").assign(lot="")
    a["etat"] = np.where(a.production < 0.02, "arret", np.where(a.production.between(0.8, 1.25), "marche", "?"))
    b["etat"] = np.where((b.arret >= 0.99) & (b.jours >= 7), "arret", np.where(b.arret <= 0, "marche", "?"))
    d = pd.concat([a, b], ignore_index=True)
    d["groupe"] = d.lot + d.groupe
    d = load("121_sentinel_neighbours.py").gaps(d).dropna(subset="ecart")
    best, runs = {}, {VUES: [], 2 * VUES: []}
    for (_, i), w in d.groupby(["groupe", "id"]):
        s, v = w[w.etat == "arret"].ecart, w[w.etat == "marche"].sort_values("heure").ecart.to_numpy()
        if len(s) >= VUES and len(v) >= 5 and len(s) >= best.get(i, (0, 0))[0]:
            best[i] = len(s), round(float(s.median() - np.median(v)), 2)
        for n, out in runs.items():
            for k in range(0, len(v) - n + 1, n):
                rest = np.delete(v, range(k, k + n))
                if len(rest) >= n:
                    out.append(np.median(v[k:k + n]) - np.median(rest))
    print("arrêts (vues, saut) :", best)
    print("machines en marche au-dessus du seuil :", {n: f"{np.mean(np.array(v) > LIMIT):.1%} sur {len(v)}" for n, v in runs.items()})


def judged(d, m):
    """Le saut de chaque machine assez vue pendant et hors de l'arrêt, puis les trois critères."""
    d = load("121_sentinel_neighbours.py").gaps(d)
    d, out, others = d[d.ecart.notna()], [], []
    for stop, g in d.groupby("groupe"):
        t, q = g.groupby(["id", "pendant"]).ecart.agg(["size", "median"]).unstack().reindex(columns=[(k, v) for k in ("size", "median") for v in (False, True)]), m[(m.arret == stop) & m.arretee].iloc[0]
        t = t[(t["size"] >= VUES).all(axis=1)]
        jump = (t["median"][True] - t["median"][False]).round(2)
        if stop in jump.index:
            rest = jump.drop(stop)
            others += rest.tolist()
            out.append(dict(machine=stop, modele=q.modele, rotor=float(q.rotor), debut=q.debut, fin=q.fin, vues=int(t["size"][True][stop]), saut=float(jump[stop]), voisines=rest.tolist(), signalee=bool(jump[stop] > LIMIT), premiere=bool((rest < jump[stop]).all())))
    n, false = len(out), sum(v > LIMIT for v in others)
    r = dict(arrets=out, juges=n, signales=sum(q["signalee"] for q in out), premiers=sum(q["premiere"] for q in out), voisines=len(others), voisines_signalees=false)
    return r, dict(critere_109=bool(n >= 5 and r["signales"] >= 0.7 * n), critere_110=bool(len(others) >= 25 and false <= 0.05 * len(others)), critere_111=bool(n >= 5 and r["premiers"] >= 0.7 * n))


def juger():
    d, m = pd.read_csv(VIEWS), pd.read_csv(STOPS)
    r, verdict = judged(d[d.fond > CLEAR], m)
    out = r | verdict | dict(apres_coup_filtre_large=judged(d, m)[0])
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["choisir", "regler", "lire", "mesurer", "juger"])
    ap.add_argument("--registre", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--processus", type=int, default=4)
    o = ap.parse_args()
    if o.etape in ("juger", "regler"):
        dict(juger=juger, regler=regler)[o.etape]()
    else:
        dict(choisir=choisir, lire=lire, mesurer=mesurer)[o.etape](o)
