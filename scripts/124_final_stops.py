"""Une éolienne est-elle encore debout ? L'ombre de son mât sur Sentinel-2, face au registre allemand (docs/protocole_solutions.md, essai 49)

    python scripts/124_final_stops.py choisir --registre goal100_mastr_wind_corrected_epsg_25832_2026_02_19.csv     # -> data/arrets_definitifs.csv
    python scripts/124_final_stops.py lire --work T --lot reglage --part 0/4 [--minutes 1.5]                        # images d'avant l'arrêt et d'un an après
    python scripts/124_final_stops.py mesurer --work T --lot reglage                                                # -> results/mats_reglage.csv
    python scripts/124_final_stops.py registre --registre goal100_... --lot reglage [--minutes 1.5]                 # état du jour, sur le site public -> results/mats_registre.csv
    python scripts/124_final_stops.py juger                                                                         # sans image -> results/mats_bilan.json

Registre : Marktstammdatenregister, © Bundesnetzagentur, Datenlizenz Deutschland, Namensnennung 2.0 ; état du jour, et copie corrigée du 19 février 2026 (https://zenodo.org/records/18697247, CC BY 4.0).
Images : données Copernicus Sentinel modifiées, lues par morceaux dans l'archive publique d'AWS.
"""
import argparse
import importlib.util
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import UTC, datetime
from itertools import repeat
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STOPS, STATE, REPORT = ROOT / "data" / "arrets_definitifs.csv", ROOT / "results" / "mats_registre.csv", ROOT / "results" / "mats_bilan.json"
SITE = "https://www.marktstammdatenregister.de/MaStR/Einheit/EinheitJson/GetErweiterteOeffentlicheEinheitStromerzeugung"
FIRST, LAST = "2018-06-01", "2025-11-15"  # la copie du registre s'arrête le 19 février 2026 : trois mois de marge pour l'état des voisines
ROTOR, NEAR, SAME, PLACE, LEAST = 70, 4000, 2, 6000, 3  # rotor (m) ; voisines : distance (m), écart de rotor (m) ; un lieu (m) ; voisines au moins
TARGETS, OTHERS, SPREAD = 4, 8, 45  # par lieu : machines arrêtées, voisines, et jours entre les arrêts retenus
BEFORE, AFTER, SEED, TUNE = 400, 180, 49, 35  # jours de marche connue avant l'arrêt, et après ; tirage ; lieux de réglage
LATE, DATES, CLOUDS = (360, 560), 30, (60, 40)  # jours après l'arrêt ; passages au plus ; nuages de la scène (%), avant et après
SHIFT, SHORT, QUIET = 4, 5, 60  # recalage du mât (pixels) ; ombre trop courte (pixels) ; jours avant l'arrêt laissés de côté
VIEWS, LATER, CLEAR, LIMIT = 8, 6, 0.3, 0.5  # vues avant et après ; ombre habituelle au moins ; « disparue » sous cette part de l'habitude
GONE, TWIN = 300, 150  # arrêtée depuis tant de jours : démontée ; autre machine à moins de tant de mètres : cas écarté


def load(name):
    spec = importlib.util.spec_from_file_location("s" + name[:3], ROOT / "scripts" / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def choisir(a):
    d = pd.read_csv(a.registre, dtype=str, low_memory=False).rename(columns={"einheit_mastr_nummer": "id", "typenbezeichnung": "modele"})
    d = d.assign(rotor=pd.to_numeric(d.rotordurchmesser, errors="coerce"), lon=pd.to_numeric(d.lon_x, errors="coerce"), lat=pd.to_numeric(d.lat_y, errors="coerce"),
                 debut=pd.to_datetime(d.datum_inbetriebnahme, errors="coerce"), fin=pd.to_datetime(d.datum_endgueltige_stilllegung, errors="coerce"))
    d = d[d.lon.notna() & d.debut.notna()].reset_index(drop=True)
    # deux fiches au même endroit : la vieille machine et sa remplaçante
    far = lambda i, q: np.hypot((q.lon - d.lon[i]) * np.cos(np.radians(d.lat[i])), q.lat - d.lat[i]) * 111320  # noqa: E731
    day = pd.Timedelta(days=1)
    runs = lambda t: d[(d.debut < t - (BEFORE + 60) * day) & ~(d.fin < t + (AFTER + SPREAD) * day) & (d.einheit_betriebsstatus != "Vorübergehend stillgelegt")]  # noqa: E731
    pool = d[(d.rotor >= ROTOR) & d.fin.between(FIRST, LAST) & (d.debut < d.fin - (BEFORE + 60) * day)]
    left, rows, place = list(pool.sort_values(["fin", "id"]).index), [], 0
    while left:
        i = left[0]
        here = [j for j in left if far(i, d.loc[[j]]).iloc[0] < PLACE]
        left = [j for j in left if j not in here]
        # la période où le plus de machines du lieu s'arrêtent
        best = max(([j for j in here if 0 <= (d.fin[j] - d.fin[k]).days <= SPREAD] for k in here), key=len)[:TARGETS]
        n = runs(d.fin[best[0]])
        n = n.assign(far=np.min([far(j, n).to_numpy() for j in best], 0))[(n.rotor - d.rotor[best[0]]).abs() <= SAME]
        n = n[(n.far < NEAR) & (n.far > 100)].sort_values("far").head(OTHERS)
        if len(n) >= LEAST:
            rows += [dict(lieu=place, id=d.id[j], arretee=j in best, fin=f"{d.fin[j if j in best else best[0]]:%Y-%m-%d}", modele=d.modele[j], rotor=d.rotor[j], nabe=d.nabenhoehe[j], lon=round(d.lon[j], 6), lat=round(d.lat[j], 6)) for j in [*best, *n.index]]
            place += 1
    r = pd.DataFrame(rows)
    tune = np.random.default_rng(SEED).choice(place, TUNE, replace=False)
    r.insert(1, "lot", np.where(r.lieu.isin(tune), "reglage", "jugement"))
    r.to_csv(STOPS, index=False)
    print(r[r.arretee].groupby("lot").agg(lieux=("lieu", "nunique"), arretees=("id", "size")).to_string(), len(r) - r.arretee.sum(), "voisines")


def lire(a):
    s119, d, t0 = load("119_sentinel_spinning.py"), pd.read_csv(STOPS), time.time()
    part, parts = map(int, a.part.split("/"))
    for place in list(dict.fromkeys(d[d.lot == a.lot].lieu))[part::parts]:
        g = d[d.lieu == place].reset_index(drop=True)
        stop, day = pd.to_datetime(g[g.arretee].fin), pd.Timedelta(days=1)
        spans = dict(avant=(stop.min() - BEFORE * day, stop.max()), apres=(stop.max() + LATE[0] * day, min(stop.max() + LATE[1] * day, pd.Timestamp("2026-12-25"))))
        for (name, (x, y)), clouds in zip(spans.items(), CLOUDS):
            out = a.work / f"{name}_{place}.npz"
            if out.exists() or time.time() - t0 > a.minutes * 60 or (y - x).days < 60:
                continue
            cuts = pd.date_range(x, y, periods=4)
            scenes = s119.search(g.lon[0], g.lat[0], [(f"{u:%Y-%m-%d}", f"{v - day:%Y-%m-%d}") for u, v in zip(cuts, cuts[1:])], clouds).reset_index(drop=True)
            if name == "apres" and len(scenes) > DATES:
                scenes = scenes.iloc[np.linspace(0, len(scenes) - 1, DATES).astype(int)]
            with ThreadPoolExecutor(20) as ex:
                got = list(ex.map(lambda q, u, v: s119.chips(q, u, v), scenes.itertuples(), repeat(g.lon.to_numpy()), repeat(g.lat.to_numpy())))
            rows = [(place, g.id[j], q.scene, q.heure.to_datetime64(), im) for q, h in zip(scenes.itertuples(), got) if not isinstance(h, str) for j, im in h]
            np.savez_compressed(out, **{c: [q[k] for q in rows] for k, c in enumerate(("groupe", "id", "scene", "heure", "im"))})
            print(name, place, len(scenes), "passages", len(rows), "vignettes", sum(isinstance(h, str) for h in got), "erreurs", flush=True)


def shade(im, azimuth, length, offsets):
    """Noirceur de la ligne où tombe l'ombre du mât, moins celle de deux lignes voisines, pour chaque position possible du mât. Vert, rouge et infrarouge."""
    from scipy.ndimage import map_coordinates
    h = im.shape[-1] // 2
    x = im[1:4].astype("float32")
    mid = np.median(x, (1, 2), keepdims=True)
    x = np.clip(((x - mid) / (1.48 * np.median(np.abs(x - mid), (1, 2), keepdims=True) + 5)).mean(0), -4, 4)
    t, a = np.arange(2.0, max(min(length, h - 1.0), 4.0), 0.5), np.radians(azimuth + 180)
    u, v = np.sin(a), -np.cos(a)
    line = lambda o: map_coordinates(x, [h + offsets[:, 1:] + v * t - u * o, h + offsets[:, :1] + u * t + v * o], order=1, mode="nearest").mean(1)  # noqa: E731
    return (line(2.5) + line(-2.5)) / 2 - line(0)


def spark(im, dx, dy):
    """Éclat du mât et du rotor : les trois pixels les plus clairs près du pied, dans les trois couleurs à la fois, au-dessus du sol autour."""
    h = im.shape[-1] // 2
    x = im[:3].astype("float32").min(0)
    return float(np.sort(x[h + dy - 2:h + dy + 3, h + dx - 2:h + dx + 3], axis=None)[-3:].mean() - np.median(x))


def masts(files):
    """Le mât est recalé sur une vue sur deux d'avant l'arrêt ; l'ombre habituelle se mesure sur les autres."""
    from eolien.sun import sun
    parts = [np.load(f) for f in files]
    p = {c: np.concatenate([q[c] for q in parts if len(q["id"])]) for c in ("groupe", "id", "scene", "heure", "im")}
    m, when, out = pd.read_csv(STOPS), pd.to_datetime(p["heure"]), []
    m = m[m.lieu == int(p["groupe"][0])].set_index("id")
    offsets = np.array([(x, y) for x in range(-SHIFT, SHIFT + 1) for y in range(-SHIFT, SHIFT + 1)], float)
    for i, q in m.iterrows():
        k = np.flatnonzero(p["id"] == i)
        k = k[np.argsort(p["heure"][k], kind="stable")]
        place = [sun(when[j].tz_localize("UTC").to_pydatetime(), q.lon, q.lat) for j in k]
        size = np.array([q.nabe / np.tan(np.radians(e)) / 10 for _, e in place])
        old = np.flatnonzero(when[k] < pd.Timestamp(q.fin) - pd.Timedelta(days=QUIET))
        if len(old) < VIEWS:
            continue
        dark = np.array([shade(p["im"][j], az, n, offsets) for j, (az, _), n in zip(k, place, size)])
        best = int(np.argmax(np.median(dark[old[::2]], 0)))
        role = np.full(len(k), "apres", object)
        role[when[k] < pd.Timestamp(q.fin) + pd.Timedelta(days=LATE[0] - 60)] = "entre"
        role[old], role[old[::2]] = "avant", "recalage"
        out.append(pd.DataFrame(dict(lieu=q.lieu, id=i, scene=p["scene"][k], heure=when[k].strftime("%Y-%m-%dT%H:%M:%S"), role=role, longueur=size.round(1), ombre=dark[:, best].round(3), eclat=[round(spark(p["im"][j], int(offsets[best, 0]), int(offsets[best, 1]))) for j in k], dx=int(offsets[best, 0]), dy=int(offsets[best, 1]))))
    return pd.concat(out) if out else pd.DataFrame()


def mesurer(a):
    q = pd.read_csv(STOPS)
    files = [[f for f in (a.work / f"avant_{k}.npz", a.work / f"apres_{k}.npz") if f.exists()] for k in q[q.lot == a.lot].lieu.unique()]
    with ProcessPoolExecutor(a.processus) as ex:
        d = pd.concat(ex.map(masts, [f for f in files if f]), ignore_index=True)
    d.sort_values(["lieu", "id", "heure"]).to_csv(ROOT / "results" / f"mats_{a.lot}.csv", index=False)
    print(d.lieu.nunique(), "lieux", d.id.nunique(), "machines", len(d), "vues")


def registre(a):
    """L'état du jour de chaque machine, demandé une par une au site public, et l'autre machine la plus proche qui a pu prendre sa place."""
    d, t0 = pd.read_csv(STOPS), time.time()
    d = d[d.lot == a.lot].drop_duplicates("id")
    old = pd.read_csv(STATE) if STATE.exists() else pd.DataFrame(columns=["id"])
    r = pd.read_csv(a.registre, dtype=str, low_memory=False).drop_duplicates("einheit_mastr_nummer")
    lon, lat, end = pd.to_numeric(r.lon_x, errors="coerce"), pd.to_numeric(r.lat_y, errors="coerce"), pd.to_datetime(r.datum_endgueltige_stilllegung, errors="coerce")

    def ask(q):
        if time.time() - t0 > a.minutes * 60:
            return None
        find = urllib.parse.urlencode(dict(page=1, pageSize=5, filter=f"MaStR-Nr. der Einheit~eq~'{q.id}'"))
        with urllib.request.urlopen(urllib.request.Request(f"{SITE}?{find}", headers={"User-Agent": "eolien-research/1.0"}), timeout=40) as f:
            text = f.read()
        k = next((x for x in json.loads(text)["Data"] if x["MaStRNummer"] == q.id), dict(BetriebsStatusName="absente du registre", EndgueltigeStilllegungDatum=None))
        gone = k["EndgueltigeStilllegungDatum"]
        far = np.hypot((lon - q.lon) * np.cos(np.radians(q.lat)), lat - q.lat) * 111320
        twin = far[(far < TWIN) & (r.einheit_mastr_nummer != q.id) & (r.einheit_betriebsstatus == "In Betrieb") & ~(end < pd.Timestamp(q.fin))]
        return dict(id=q.id, etat=k["BetriebsStatusName"], arret=f"{datetime.fromtimestamp(int(gone[6:-2]) / 1000, UTC):%Y-%m-%d}" if gone else "", autre_machine_m=round(twin.min()) if len(twin) else "", lu_le=f"{datetime.now(UTC):%Y-%m-%d}")
    with ThreadPoolExecutor(2) as ex:
        new = [q for q in ex.map(ask, d[~d.id.isin(old.id)].itertuples()) if q]
    pd.concat([old, pd.DataFrame(new)]).sort_values("id").to_csv(STATE, index=False)
    print(len(new), "machines lues,", int((~d.id.isin(old.id)).sum()) - len(new), "restent")


def judged(lot):
    """Une ligne par machine assez vue : ombre d'avant, ombre d'un an après, verdict, et ce que dit le registre du jour."""
    d, s = pd.read_csv(ROOT / "results" / f"mats_{lot}.csv", parse_dates=["heure"]), pd.read_csv(STATE, parse_dates=["arret"]).set_index("id")
    d = d[d.longueur >= SHORT]
    a, b = (d[d.role == r].groupby("id") for r in ("avant", "apres"))
    q = pd.DataFrame(dict(lieu=a.lieu.first(), vues=a.size(), habitude=a.ombre.median(), eclat=a.eclat.median())).join(pd.DataFrame(dict(vues_apres=b.size(), ombre_apres=b.ombre.median(), eclat_apres=b.eclat.median(), de=b.heure.min(), a=b.heure.max())), how="inner")
    q["jugee"] = (q.vues >= VIEWS) & (q.vues_apres >= LATER) & (q.habitude >= CLEAR) & (q.eclat > 0)
    shadow, light = ((q[f"{c}_apres"] / q[h]).clip(-0.5, 1.2) for c, h in (("ombre", "habitude"), ("eclat", "eclat")))
    q["part"] = ((2 * shadow + light) / 3).round(3)
    q["disparue"] = q.part < LIMIT
    q = q.join(s)
    up = (q.etat == "In Betrieb") | (q.arret > q.a)
    q["verite"] = np.where(up, "en service", np.where((q.arret < q.de - pd.Timedelta(days=GONE)) & q.autre_machine_m.isna(), "démontée", "écartée"))
    return q


def tally(q, asked):
    n = {}
    for v in ("démontée", "en service"):
        g = q[q.jugee & (q.verite == v)]
        n[v] = dict(machines=len(g), lieux=int(g.lieu.nunique()), dites_disparues=int(g.disparue.sum()))
    return n | dict(ecartees=int((q.jugee & (q.verite == "écartée")).sum()), machines_avec_images=len(q), jugees=int(q.jugee.sum()), demandees=asked)


def juger():
    m, r = pd.read_csv(STOPS), {}
    for lot in ("reglage", "jugement"):
        if (ROOT / "results" / f"mats_{lot}.csv").exists():
            q = judged(lot)
            r[lot] = tally(q, int(m[m.lot == lot].id.nunique()))
            if lot == "jugement":
                gone, up = r[lot]["démontée"], r[lot]["en service"]
                r["critere_112"] = bool(gone["machines"] >= 25 and gone["lieux"] >= 12 and gone["dites_disparues"] >= 0.85 * gone["machines"])
                r["critere_113"] = bool(up["machines"] >= 100 and up["dites_disparues"] <= 0.03 * up["machines"])
                r["critere_114"] = bool(r[lot]["jugees"] >= 0.6 * r[lot]["machines_avec_images"])
            wrong = q[q.jugee & ((q.verite == "démontée") & ~q.disparue | (q.verite == "en service") & q.disparue)]
            r[lot]["erreurs"] = [dict(id=i, verite=w.verite, part=w.part) for i, w in wrong.iterrows()]
    REPORT.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["choisir", "lire", "mesurer", "registre", "juger"])
    ap.add_argument("--registre", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--lot", choices=["reglage", "jugement"], default="reglage")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--minutes", type=float, default=1e9)
    ap.add_argument("--processus", type=int, default=4)
    o = ap.parse_args()
    juger() if o.etape == "juger" else dict(choisir=choisir, lire=lire, mesurer=mesurer, registre=registre)[o.etape](o)
