"""Machines allemandes qui ont leur propre compteur : l'image désigne celles de travers, la production officielle les juge (docs/protocole_solutions.md, essai 51).

    pip install pandas pyarrow scipy opencv-python-headless pyproj
    python scripts/126_german_askew.py choisir --registre bnetza_mastr_wind_raw.csv --production "50hertz … 2024.zip" "amprion … 2025.zip" … --work DOSSIER    # -> data/allemagne_comptees.csv, DOSSIER/mois.npy
    python scripts/126_german_askew.py lire --work DOSSIER --part 0/4 --minutes 1.8                                                     # photos des Länder ; se relance -> DOSSIER/lu_0.csv
    python scripts/126_german_askew.py designer --work DOSSIER                                                                          # -> results/allemagne_ecarts.csv
    python scripts/126_german_askew.py produire --work DOSSIER                                                                          # -> results/allemagne_production.csv
    python scripts/126_german_askew.py juger                                                                                            # sans image -> results/allemagne_bilan.json

Registre : Marktstammdatenregister, © Bundesnetzagentur, dl-de/by-2-0 (copie zenodo.org/records/14843222). Production : EEG-Bewegungsdaten 2024 et 2025, netztransparenz.de.
Photos : © GeoBasis-DE / LVermGeoRP, dl-de/by-2-0 ; © GeoBasis-DE/M-V. Vent : ERA5 par Open-Meteo.
"""
import argparse
import concurrent.futures as cf
import json
import re
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
LIST, GAPS, POWER, REPORT = ROOT / "data" / "allemagne_comptees.csv", *(ROOT / "results" / f"allemagne_{f}" for f in ("ecarts.csv", "production.csv", "bilan.json"))
LANDS = {"Rheinland-Pfalz": ("https://geo4.service24.rlp.de/wms/rp_hkdop20.fcgi?", "rp_dop20_rgb_{}"), "Mecklenburg-Vorpommern": ("https://www.geodaten-mv.de/dienste/doparchiv_wms?", "rgb{}")}
YEARS = range(2006, 2026)
ROTOR, NEAR, READ, PEERS = 60, 2500, 7, 2  # rotor minimal (m) ; voisines à moins de (m) ; voisines lues ; voisines semblables qu'il faut pour la production
CONF, AGREE, STOPPED = 0.8, 20, 45  # lecture nette ; voisines d'accord ; au-delà, arrêt ou mauvaise lecture
DATES, SIDE, ASKEW, STRONG, LOSS = 5, 0.8, 7, 8, 0.04  # années ; part du même côté ; écart médian ; écart d'une machine à nommer ; perte demandée chaque année
LOW = 0.6  # mois où la machine fait moins de cette part de son habitude : panne, écarté


def month(path, keys):
    """Production mensuelle (kWh) des machines voulues dans un fichier d'un gestionnaire."""
    z, out = zipfile.ZipFile(path), []
    for f in (i.filename for i in z.infolist() if i.file_size and not re.search("PSB|Sanktion", i.filename)):
        for t in pd.read_csv(z.open(f), sep=";", dtype=str, encoding="latin1", on_bad_lines="skip", chunksize=400000):
            t.columns = [re.sub(r"[^a-z_ ()-]", "", c.lower()) for c in t]
            k = next(c for c in t if "schl" in c)
            m = t[t[k].isin(keys)]
            if len(m):
                out.append(pd.DataFrame(dict(cle=m[k], m=pd.to_numeric(m.monat), kwh=pd.to_numeric(m.strommenge.str.replace(",", "."), errors="coerce"))))
    return pd.concat(out).assign(an=2000 + int(re.search(r"(2\d)\.zip$", path.name).group(1)))


def choose(a):
    from pyproj import Transformer
    from scipy.spatial import cKDTree
    names = dict(EinheitMastrNummer="id", AnlagenschluesselEeg="cle", Rotordurchmesser="rotor", Nabenhoehe="nabe", Nettonennleistung="kw", Typenbezeichnung="modele", Breitengrad="lat", Laengengrad="lon", Bundesland="land", Inbetriebnahmedatum="debut", DatumEndgueltigeStilllegung="fin")
    w = pd.read_csv(a.registre, dtype=str, low_memory=False, usecols=list(names)).rename(columns=names)
    for c in ("rotor", "nabe", "kw", "lat", "lon"):
        w[c] = pd.to_numeric(w[c])
    w = w[(w.rotor >= ROTOR) & w.lat.notna() & w.land.isin(LANDS)].sort_values("id").reset_index(drop=True)
    x, y = Transformer.from_crs(4326, 25832, always_xy=True).transform(w.lon.to_numpy(), w.lat.to_numpy())
    w["x"], w["y"] = np.round(x, 1), np.round(y, 1)
    own = set(w.cle.dropna()[~w.cle.dropna().duplicated(keep=False)])
    with cf.ProcessPoolExecutor(4) as ex:
        d = pd.concat(ex.map(month, a.production, [own] * len(a.production)))
    q = d[d.m.between(1, 12)].groupby(["cle", "an", "m"]).kwh.sum().unstack(["an", "m"]).sort_index(axis=1)
    q.columns = [f"{y}-{int(m):02d}" for y, m in q.columns]
    q = q.reindex(w.cle).to_numpy(float)
    q = np.where(q > 0, q, np.nan) / w.kw.to_numpy()[:, None]
    T, alone, like = cKDTree(w[["x", "y"]].to_numpy()), np.zeros(len(w), bool), np.zeros(len(w), int)
    for i in np.flatnonzero(np.isfinite(q).sum(1) >= 9):
        k = [j for j in T.query_ball_point(w.loc[i, ["x", "y"]].to_numpy(float), 5000) if j != i]
        with np.errstate(all="ignore"):
            f = q[k] / q[i]
            shared = (np.abs(f / np.nanmedian(f, axis=1)[:, None] - 1) < 2e-3).sum(1) > 0.4 * np.maximum(np.isfinite(f).sum(1), 6)  # rapport constant : production partagée
        alone[i] = not shared.any()
        near = [j for j in k if np.hypot(w.x[j] - w.x[i], w.y[j] - w.y[i]) <= 3000 and abs(w.rotor[j] - w.rotor[i]) <= 5 and abs(w.kw[j] / w.kw[i] - 1) < 0.15 and np.isfinite(q[j]).sum() >= 9]
        like[i] = len(near)
    w["jugee"] = alone & (like >= PEERS) & (w.debut < "2019")
    need = set(np.flatnonzero(w.jugee))
    for i in list(need):
        r = np.hypot(w.x - w.x[i], w.y - w.y[i])
        need |= set(r[r <= NEAR].nsmallest(READ + 1).index)
    w["lire"] = w.index.isin(need)
    np.save(a.work / "mois.npy", q)
    w.to_parquet(a.work / "machines.parquet")
    w[w.lire].drop(columns=["cle"]).to_csv(LIST, index=False)
    print(w.groupby("land").agg(machines=("id", "size"), jugees=("jugee", "sum"), a_lire=("lire", "sum")))


def read(a):
    import cv2

    from eolien.engine import Engine
    end, (part, parts) = time.time() + 60 * a.minutes, map(int, a.part.split("/"))
    d, out = pd.read_csv(LIST).iloc[part::parts], a.work / f"lu_{part}.csv"
    done = set(pd.read_csv(out).id) if out.exists() else set()
    E = Engine(threads=1)

    def one(job):
        t, y = job
        url, layer = LANDS[t.land]
        u = f"{url}SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS={layer.format(y)}&STYLES=&SRS=EPSG:25832&BBOX={t.x - 64},{t.y - 64},{t.x + 64},{t.y + 64}&WIDTH=256&HEIGHT=256&FORMAT=image/jpeg"
        for _ in range(3):
            try:
                b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "eolien-research/1.0"}), timeout=40).read()
                im = cv2.imdecode(np.frombuffer(b, np.uint8), 1)
                return y, im
            except OSError:
                time.sleep(1)
        return y, None
    n = 0
    with cf.ThreadPoolExecutor(6) as ex:
        for t in d[~d.id.isin(done)].itertuples():
            if time.time() > end:
                break
            got = [(y, im) for y, im in ex.map(one, [(t, y) for y in YEARS if str(t.debut)[:4] < str(y)]) if im is not None and im.std() > 4 and (im.min(2) > 250).mean() < 0.3]
            rows = [dict(id=t.id, annee=0, lu=np.nan, confiance=0, presence=0)]
            if got:
                r = E.predict([im for _, im in got], 0.5)
                rows += [dict(id=t.id, annee=y, lu=round(float(u), 1), confiance=round(float(c), 3), presence=round(float(p), 3)) for (y, _), u, c, p in zip(got, r["yaw"], r["conf"], r["presence"], strict=True)]
                (a.work / "vues").mkdir(exist_ok=True)
                for y, im in got:
                    cv2.imwrite(str(a.work / "vues" / f"{t.id}_{y}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
            pd.DataFrame(rows).to_csv(out, mode="a", header=not out.exists(), index=False)
            n += 1
    print(part, n, "machines lues,", len(d) - len(done) - n, "restent")


def point(a):
    """Écart de chaque machine à la médiane de ses voisines, dans la même série de photos. Positif : tournée à droite."""
    d = pd.read_csv(LIST).set_index("id")
    L = pd.concat([pd.read_csv(f) for f in sorted(a.work.glob("lu_*.csv"))])
    L = L[(L.confiance >= CONF) & (L.annee > 0)].drop_duplicates(["id", "annee"])
    out = []
    for y, g in L.groupby("annee"):
        xy, u = d.loc[g.id, ["x", "y"]].to_numpy(), g.lu.to_numpy()
        for i in np.flatnonzero(d.jugee[g.id].to_numpy()):
            n = np.flatnonzero((np.hypot(*(xy - xy[i]).T) <= NEAR) & (np.arange(len(g)) != i))
            if len(n) >= 3:
                z = diff(u[n], u[i])
                e = float(np.median(z))
                if (np.abs(z - e) <= AGREE).mean() >= 0.8 and abs(e) <= STOPPED:
                    out.append((g.id.iloc[i], y, round(-e, 1), len(n)))
    out = pd.DataFrame(out, columns=["id", "annee", "ecart", "voisines"]).sort_values(["id", "annee"])
    out.to_csv(GAPS, index=False)
    s = pick(out)
    print(len(s), "machines mesurées au moins", DATES, "années ;", int(s.designee.sum()), "désignées ;", int((s.designee & (s.ecart.abs() >= STRONG)).sum()), "de", STRONG, "° ou plus")


def pick(e):
    g = e.groupby("id").ecart
    s = pd.DataFrame(dict(dates=g.size(), ecart=g.median(), droite=g.apply(lambda v: (v > 0).mean())))
    s = s[s.dates >= DATES]
    s["designee"] = (np.maximum(s.droite, 1 - s.droite) >= SIDE) & (s.ecart.abs() >= ASKEW)
    return s


def rose(lat, lon):
    """Vent à cet endroit, ERA5, 2023 à 2025 : part du temps par secteur de 10°, entre 5 et 12 m/s à 100 m."""
    u = f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date=2023-01-01&end_date=2025-12-31&hourly=wind_speed_100m,wind_direction_100m&wind_speed_unit=ms&models=era5"
    h = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "eolien-research/1.0"}), timeout=60).read())["hourly"]
    v, w = np.array(h["wind_speed_100m"], float), np.array(h["wind_direction_100m"], float)
    n = np.histogram(w[(v >= 5) & (v <= 12)] % 360, 36, (0, 360))[0]
    return n / n.sum()


def shade(xy, rotor, part):
    """Perte de puissance attendue dans le sillage des autres (Jensen, k = 0,05, poussée 0,8), moyenne sur les vents."""
    out = np.zeros(len(xy))
    for s, p in enumerate(part):
        t = np.radians(10 * s + 5)
        along = -(xy @ np.array([np.sin(t), np.cos(t)]))  # le vent vient de t : une machine plus loin sous le vent a un « along » plus grand
        side = xy @ np.array([np.cos(t), -np.sin(t)])
        dx, dy = along[:, None] - along[None], np.abs(side[:, None] - side[None])
        wide = rotor[None] / 2 + 0.05 * np.maximum(dx, 0)
        hit = np.clip((wide + rotor[:, None] / 2 - dy) / rotor[:, None], 0, 1) * (dx > rotor[None])
        out += p * (1 - (1 - np.minimum(np.sqrt(((1 - np.sqrt(0.2)) * (rotor[None] / 2 / wide) ** 2 * hit) ** 2 @ np.ones(len(xy))), 0.7)) ** 3)
    return out


def produce(a):
    """Production de chaque machine jugée face à ses semblables, sillage calculé déduit, pour 2024 et 2025."""
    w, q = pd.read_parquet(a.work / "machines.parquet"), np.load(a.work / "mois.npy")
    xy, rotor, lost, part = w[["x", "y"]].to_numpy(), w.rotor.to_numpy(), {}, {k: rose(round(g.lat.mean(), 2), round(g.lon.mean(), 2)) for k, g in w.groupby("land")}

    def loss(i):
        if i not in lost:
            k = np.hypot(*(xy - xy[i]).T)
            k = (k > 1) & (k < 3000)
            lost[i] = shade(np.vstack([xy[i], xy[k]]) - xy[i], np.r_[rotor[i], rotor[k]], part[w.land[i]])[0]
        return lost[i]
    out = []
    for i in np.flatnonzero(w.jugee):
        n = np.flatnonzero((np.hypot(*(xy - xy[i]).T) <= 3000) & (np.abs(rotor - rotor[i]) <= 5) & (np.abs(w.kw / w.kw[i] - 1) < 0.15) & (np.arange(len(w)) != i) & (np.isfinite(q).sum(1) >= 9))
        ok = np.isfinite(q[n]).sum(0) >= PEERS
        r = np.full(q.shape[1], np.nan)
        r[ok] = q[i, ok] / np.nanmedian(q[n][:, ok], axis=0)
        r[r < LOW * np.nanmedian(r)] = np.nan
        with np.errstate(all="ignore"):
            v = [float(np.nanmedian(r[k:k + 12])) if np.isfinite(r[k:k + 12]).sum() >= 6 else np.nan for k in (0, 12)]
        out.append((w.id[i], w.land[i], len(n), *np.round(v, 4), round(float(loss(i) - np.median([loss(j) for j in n])), 4), int(w.x[i] // 5000), int(w.y[i] // 5000)))
    out = pd.DataFrame(out, columns=["id", "land", "semblables", "part_2024", "part_2025", "sillage", "cx", "cy"])
    out.to_csv(POWER, index=False)
    print(len(out), "machines")


def judge():
    s, p = pick(pd.read_csv(GAPS)), pd.read_csv(POWER).set_index("id")
    p["part"] = p[["part_2024", "part_2025"]].mean(axis=1)
    d = s.join(p, how="inner")
    d = d[d.part.between(0.6, 1.4)].copy()
    a, b = np.polyfit(d.sillage[~d.designee], d.part[~d.designee], 1)  # réglé sur les non désignées
    for c in ("part", "part_2024", "part_2025"):
        d["net_" + c] = d[c] - a * d.sillage - b
    _, park = np.unique(d.cx * 100000 + d.cy, return_inverse=True)
    rng, n, v, k = np.random.default_rng(51), park.max() + 1, d.net_part.to_numpy(), d.designee.to_numpy()

    def gap(w):
        return (w[..., ~k] @ v[~k]) / w[..., ~k].sum(-1) - (w[..., k] @ v[k]) / np.maximum(w[..., k].sum(-1), 1)
    low, high = np.quantile(gap(np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(4000)])[:, park].astype(float)), (0.025, 0.975))
    lead = float(gap(np.ones(len(d))))
    strong, weak = (d.designee & (d.ecart.abs() >= STRONG)).to_numpy(), ((d.net_part_2024 <= -LOSS) & (d.net_part_2025 <= -LOSS)).to_numpy()
    luck = float(strong.sum() * weak.mean())
    best = d[strong & weak].sort_values("net_part")
    out = dict(jugees=len(d), parcs=int(n), par_land=d.land.value_counts().to_dict(), designees=int(k.sum()), ecart_type_production=round(float(v.std()), 3), pente_sillage=round(float(a), 2),
               perte_des_designees=round(lead, 4), de_95=[round(float(x), 4) if np.isfinite(x) else None for x in (low, high)], fortes=int(strong.sum()), fortes_et_en_perte=len(best), attendues_par_hasard=round(luck, 2),
               machines=[dict(id=i, dates=int(r.dates), ecart=round(float(r.ecart), 1), net_2024=round(float(r.net_part_2024), 3), net_2025=round(float(r.net_part_2025), 3)) for i, r in best.iterrows()])
    out["critere_118"] = bool(k.sum() >= 10 and lead >= 0.02 and low > 0)
    out["critere_119"] = bool(len(best) and luck <= 0.2)
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(REPORT.read_text(encoding="utf-8"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("quoi", choices=("choisir", "lire", "designer", "produire", "juger"))
    p.add_argument("--registre", type=Path)
    p.add_argument("--production", type=Path, nargs="+")
    p.add_argument("--work", type=Path)
    p.add_argument("--part", default="0/1")
    p.add_argument("--minutes", type=float, default=1.8)
    a = p.parse_args()
    dict(choisir=choose, lire=read, designer=point, produire=produce, juger=lambda _: judge())[a.quoi](a)


if __name__ == "__main__":
    main()
