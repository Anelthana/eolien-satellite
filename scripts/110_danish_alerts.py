"""Combien d'alertes sont vraies ? Machines à l'arrêt et machines disparues, au Danemark, face aux registres de l'État (docs/protocole_solutions.md, essai 34).

    pip install pandas python-calamine scipy opencv-python-headless rasterio pyproj
    python scripts/110_danish_alerts.py lire --data vinddata.xlsx --passe historique.xlsx --work DOSSIER --part 0/4    # photos -> DOSSIER/lu_0.csv
    python scripts/110_danish_alerts.py reunir --data vinddata.xlsx --passe historique.xlsx --work DOSSIER              # vent, voisines, production -> results/danemark_alertes_lectures.csv
    python scripts/110_danish_alerts.py vignettes --work DOSSIER ; puis oeil --work DOSSIER                             # contrôle à l'aveugle -> results/danemark_alertes_a_l_oeil.csv
    python scripts/110_danish_alerts.py lire ... --annees 2017 2021 ; puis disparues ... --annees 2017 2021             # essai 36, dans un autre dossier -> results/danemark_disparues.csv
    python scripts/110_danish_alerts.py juger                                                                           # sans image -> results/danemark_alertes_bilan.json

Photos Skråfoto (Klimadatastyrelsen, clé gratuite, voir 98), réduites à 50 cm avant lecture. Production et dates de démontage : Energistyrelsen. Vent : ERA5 par Open-Meteo.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import threading
import urllib.request
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from eolien.fusion import diff

ROOT = Path(__file__).resolve().parents[1]
OLD, READ, EYE, REPORT = (ROOT / "results" / f"danemark_{f}" for f in ("sauts.csv", "alertes_lectures.csv", "alertes_a_l_oeil.csv", "alertes_bilan.json"))
SHOWN = (("570715000000056123", 2025), ("570715000000048173", 2025), ("570715000000053429", 2023), ("570715000000056291", 2023), ("570715000000088865", 2023), ("570715000000050008", 2023))  # machines de l'illustration, choisies parce qu'elles sont claires
GONE, DELAY = ROOT / "results" / "danemark_disparues.csv", 183  # essai 36 ; jours accordés au registre après la photo
YEARS, ROTOR, FROM = (2023, 2025), 40, "2018-01-01"  # années lues ; rotor minimal (m) ; démontées depuis cette date
CONF, SEEN, SAME, WIND, OFF, NEXT = 0.8, 0.5, 15, 5, 60, 45  # lecture nette ; machine vue ; photos d'accord (degrés) ; vent (m/s) ; écart au vent ; écart aux voisines
RADIUS, TIME, OTHERS = 5000, 15 * 60, 3  # voisines : distance (m), secondes, nombre
LOSS, REPLACED, MOST = 0.8, 100, 48  # production du mois rapportée à l'habitude ; nouvelle machine à moins de (m) ; alertes regardées à l'œil au plus


def tool():
    spec = importlib.util.spec_from_file_location("photos98", ROOT / "scripts" / "98_danish_photos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def number(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "."), errors="coerce")


def register(data, past):
    """Toutes les machines à terre du registre, et la production mensuelle de celles qui sont mesurées seules."""
    a, b = (pd.read_excel(f, engine="calamine", header=None) for f in (data, past))
    head = [str(x).strip() for x in a.iloc[2]]
    a, b = a.iloc[3:], b.iloc[3:]
    now = pd.DataFrame(dict(gsrn=a[0].astype(str), debut=a[2], fin=a[3], rotor=number(a[5]), moyeu=number(a[6]), type=a[9].astype(str), x=number(a[13]), y=number(a[14])))
    then = pd.DataFrame(dict(gsrn=b[0].astype(str), debut=b[1], fin=b[2], rotor=number(b[4]), moyeu=number(b[5]), type=b[9].astype(str), x=number(b[12]), y=number(b[13])))
    months = [i for i, c in enumerate(head) if c[:2] == "20"]
    power = pd.DataFrame({head[i]: number(a[i]).to_numpy() for i in months}, index=now.gsrn)
    m = pd.concat([now, then]).drop_duplicates("gsrn")
    for c in ("debut", "fin"):
        m[c] = pd.to_datetime(m[c], errors="coerce").dt.strftime("%Y-%m-%d")
    return m[(m.type == "LAND") & m.x.notna()].reset_index(drop=True), power


def chosen(m, years=YEARS):
    old = set(pd.read_csv(OLD, dtype=str).gsrn)
    m = m[(m.rotor >= ROTOR) & ~m.gsrn.isin(old)]
    if years == YEARS:
        return m[m.fin.isna() | (m.fin >= FROM)].reset_index(drop=True)
    return m[(m.debut < f"{years[0]}-01-01") & (m.fin.isna() | (m.fin >= f"{years[0]}-01-01"))].reset_index(drop=True)


def read(a):
    import cv2
    from pyproj import Transformer

    from eolien.engine import Engine
    P, (part, parts) = tool(), map(int, a.part.split("/"))
    years = tuple(a.annees)
    m = chosen(register(a.data, a.passe)[0], years).sample(frac=1, random_state=34).iloc[part::parts]
    if a.limit:
        m = m[:a.limit]
    lon, lat = Transformer.from_crs(25832, 4326, always_xy=True).transform(m.x.to_numpy(), m.y.to_numpy())
    m = m.assign(lon=lon, lat=lat)
    for d in ("cat", "vues"):
        (a.work / d).mkdir(parents=True, exist_ok=True)
    engine, lock = Engine(threads=1), threading.Lock()

    def one(job):
        t, year = job
        if isinstance(t.fin, str) and t.fin < f"{year}-01-01" and year != years[-1]:
            return []
        try:
            found = P.photos(t.lon, t.lat, year, a.work / "cat")
        except Exception as e:
            return [dict(gsrn=t.gsrn, annee=year, erreur=type(e).__name__)]
        def far(i):
            c = i["properties"]["pers:perspective_center"]
            return np.hypot(c[0] - t.x, c[1] - t.y) / c[2]
        rows = []
        for item in sorted(found, key=far)[:P.BEST]:
            row = dict(gsrn=t.gsrn, annee=year, photo=item["id"], heure=item["properties"]["datetime"])
            try:
                im, slope = P.chip(item, t.x, t.y, P.GROUND + (t.moyeu if t.moyeu > 20 else 50))
            except Exception as e:  # comptée, ne doit pas arrêter les autres
                rows.append(row | dict(erreur=type(e).__name__))
                continue
            if im is None:
                continue
            cv2.imwrite(str(a.work / "vues" / f"{t.gsrn}_{item['id']}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
            half = cv2.resize(im, (256, 256), interpolation=cv2.INTER_AREA)
            with lock:
                r = engine.predict([half], 0.5)
            rows.append(row | dict(lon=round(t.lon, 5), lat=round(t.lat, 5), lu=round(float(r["yaw"][0]), 1), confiance=round(float(r["conf"][0]), 3), presence=round(float(r["presence"][0]), 3)))
        return rows
    with cf.ThreadPoolExecutor(6) as ex:
        out = pd.DataFrame([r for rows in ex.map(one, [(t, y) for t in m.itertuples() for y in years]) for r in rows])
    out.to_csv(a.work / f"lu_{part}.csv", index=False)
    print(len(m), "machines", len(out), "vues", int(out.erreur.notna().sum()) if "erreur" in out else 0, "erreurs")


def wind(d, work):
    """Vent ERA5 à 100 m à l'heure de chaque ligne : vitesse, direction d'où il vient."""
    (work / "vent").mkdir(exist_ok=True)
    cell, day, W = np.round(d[["lat", "lon"]].to_numpy() * 4) / 4, d.heure.str[:10].to_numpy(), {}
    for u in np.unique(day):
        c = np.unique(cell[day == u], axis=0)
        for k in range(0, len(c), 50):
            f, q = work / "vent" / f"{u}_{k}.json", c[k:k + 50]
            if not f.exists():
                url = f"https://archive-api.open-meteo.com/v1/archive?latitude={','.join(map(str, q[:, 0]))}&longitude={','.join(map(str, q[:, 1]))}&start_date={u}&end_date={u}&hourly=wind_speed_100m,wind_direction_100m&wind_speed_unit=ms&models=era5"
                f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "eolien-research/1.0"}), timeout=60).read())
            j = json.loads(f.read_text())
            for p, x in zip(q, j if isinstance(j, list) else [j], strict=True):
                W[u, p[0], p[1]] = np.array(x["hourly"]["wind_speed_100m"]) * np.exp(1j * np.radians(x["hourly"]["wind_direction_100m"]))
    t = pd.to_datetime(d.heure, utc=True, format="mixed")
    h = (t.dt.hour + t.dt.minute / 60).to_numpy()
    i = np.minimum(h.astype(int), 22)
    z = np.array([(1 - f) * W[u, p[0], p[1]][k] + f * W[u, p[0], p[1]][k + 1] for u, p, k, f in zip(day, cell, i, h - i, strict=True)])
    return np.abs(z), np.degrees(np.angle(z)) % 360


def vanished(a):
    """Essai 36 : machines vues sur toutes les photos de la première année, sur aucune de la seconde."""
    m, _ = register(a.data, a.passe)
    d = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(a.work.glob("lu_*.csv"))])
    d = d[d.presence.notna()].sort_values("heure")
    g = d.groupby(["gsrn", "annee"]).agg(jour=("heure", lambda s: s.iloc[0][:10]), vues=("lu", "size"), plus=("presence", "max"), moins=("presence", "min")).unstack()
    first, last = a.annees
    out = pd.DataFrame({f"{c}_{n}": g[c, y] for y, n in ((first, "avant"), (last, "apres")) for c in ("jour", "vues", "plus", "moins")}).reset_index()
    out = out[(out.vues_avant >= 2) & (out.vues_apres >= 2)].merge(m[["gsrn", "debut", "fin", "x", "y"]], on="gsrn")
    fresh = m[(m.debut >= out.jour_avant.min()) & (m.debut <= out.jour_apres.max())]
    out["remplacee"] = [bool((np.hypot(fresh.x - x, fresh.y - y) < REPLACED).any()) for x, y in zip(out.x, out.y, strict=True)]
    out.drop(columns=["x", "y"]).to_csv(GONE, index=False)


def judge_vanished():
    d = pd.read_csv(GONE, dtype={"gsrn": str})
    seen, gone = d.moins_avant >= SEEN, d.plus_apres < SEEN
    late = (pd.to_datetime(d.jour_apres) + pd.Timedelta(days=DELAY)).dt.strftime("%Y-%m-%d")
    alert, left = seen & gone, d.fin.notna() & (d.fin > d.jour_avant) & (d.fin <= late)
    real = seen & left & (d.fin <= d.jour_apres) & ~d.remplacee
    out = dict(comparees=len(d), vues_avant=int(seen.sum()), alertes=int(alert.sum()), alertes_vraies=int((alert & left).sum()), demontees=int(real.sum()), demontees_vues=int((real & gone).sum()))
    out |= dict(critere_79=bool(alert.any() and (alert & left).sum() >= 0.9 * alert.sum()), critere_80=bool((real & gone).sum() >= 0.9 * real.sum()))
    return out


def middle(v):
    return float((v[0] + np.median(diff(np.asarray(v), v[0]))) % 360)


def gather(a):
    from scipy.spatial import cKDTree
    m, power = register(a.data, a.passe)
    d = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(a.work.glob("lu_*.csv"))])
    d = d[d.presence.notna()]
    g = d.sort_values("heure").groupby(["gsrn", "annee"])
    r = g.agg(heure=("heure", "first"), lat=("lat", "first"), lon=("lon", "first"), vues=("lu", "size"), presence_max=("presence", "max"), presence_min=("presence", "min"), confiance_min=("confiance", "min"), lu=("lu", lambda s: round(middle(s.to_numpy()), 1)),
              ecart_photos=("lu", lambda s: round(float(np.abs(diff(s.to_numpy()[:, None], s.to_numpy()[None])).max()), 1))).reset_index()
    r = r.merge(m[["gsrn", "debut", "fin", "rotor", "x", "y"]], on="gsrn")
    r["vent"], r["vent_direction"] = (v.round(1) for v in wind(r, a.work))
    t = pd.to_datetime(r.heure, utc=True, format="mixed").map(lambda v: v.timestamp()).to_numpy()
    good, gap, near = ((r.presence_min >= SEEN) & (r.confiance_min >= CONF) & (r.ecart_photos <= SAME)).to_numpy(), np.full(len(r), np.nan), cKDTree(r[["x", "y"]]).query_ball_point(r[["x", "y"]], RADIUS)
    for i, js in enumerate(near):
        js = [j for j in js if j != i and good[j] and abs(t[j] - t[i]) <= TIME and r.gsrn[j] != r.gsrn[i]]
        if len(js) >= OTHERS:
            gap[i] = diff(r.lu[i], middle(r.lu.to_numpy()[js]))
    r["ecart_voisines"] = gap.round(1)
    own = m.set_index("gsrn").reindex(power.index)
    keep = (power.notna().sum(axis=1) >= 6).to_numpy() & (own.rotor >= 25).to_numpy() & own.x.notna().to_numpy()
    own, V, names = own[keep], power[keep].to_numpy() / own.rotor[keep].to_numpy()[:, None] ** 2, list(power.columns)
    tree, rank, share = cKDTree(own[["x", "y"]]), {g: i for i, g in enumerate(own.index)}, np.full(len(r), np.nan)
    for k, (who, month) in enumerate(zip(r.gsrn, r.heure.str[:7], strict=True)):
        if who in rank and month in names:
            i = rank[who]
            js = tree.query(own[["x", "y"]].to_numpy()[i], k=13)[1]
            with np.errstate(all="ignore"), warnings.catch_warnings():  # machine jamais en marche, ou sans voisine mesurée
                warnings.simplefilter("ignore")
                v = V[i] / np.nanmedian(V[js[js != i][:12]], 0)
                share[k] = v[names.index(month)] / np.nanmedian(np.where(v > 0.05, v, np.nan))
    r["production"] = share.round(3)
    fresh = m[m.debut >= FROM]
    r["remplacee"] = [bool(((np.hypot(fresh.x - x, fresh.y - y) < REPLACED) & (fresh.gsrn != who)).any()) for x, y, who in zip(r.x, r.y, r.gsrn, strict=True)]
    r.drop(columns=["x", "y"]).to_csv(READ, index=False)
    print(len(r), "machines-années", r.gsrn.nunique(), "machines")


def flags(r):
    """(jugeable, alerte « à l'arrêt »)."""
    able = (r.vues >= 2) & (r.presence_min >= SEEN) & (r.confiance_min >= CONF) & (r.ecart_photos <= SAME) & (r.vent >= WIND)
    return able, able & (np.abs(diff(r.lu.to_numpy(), r.vent_direction.to_numpy())) >= OFF) & (r.ecart_voisines.isna() | (r.ecart_voisines.abs() >= NEXT))


def sheets(work):
    """Vignettes numérotées, alertes et témoins mélangés, sans rien qui les distingue. La clé reste à part, dans ``cle.csv``."""
    import cv2
    r = pd.read_csv(READ, dtype={"gsrn": str})
    able, stop = flags(r)
    rng = np.random.default_rng(72)
    pick = r[stop].sample(min(int(stop.sum()), MOST), random_state=72)
    both = pd.concat([pick.assign(alerte=True), r[able & ~stop].sample(len(pick), random_state=72).assign(alerte=False)])
    both = both.iloc[rng.permutation(len(both))].reset_index(drop=True)
    lu = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(work.glob("lu_*.csv"))])
    tiles = []
    for n, q in enumerate(both.itertuples()):
        photo = lu[(lu.gsrn == q.gsrn) & (lu.annee == q.annee)].sort_values("heure").photo.iloc[0]
        im = cv2.imread(str(work / "vues" / f"{q.gsrn}_{photo}.jpg"))[120:520, 120:520]
        cv2.putText(im, str(n), (8, 34), 0, 1.1, (0, 0, 255), 3)
        tiles.append(im)
    for k in range(0, len(tiles), 12):
        t = tiles[k:k + 12] + [np.zeros((400, 400, 3), "uint8")] * max(0, 12 - len(tiles[k:]))
        cv2.imwrite(str(work / f"planche_{k // 12}.png"), np.vstack([np.hstack(t[i:i + 4]) for i in range(0, 12, 4)]))
    both[["gsrn", "annee", "alerte", "vent_direction"]].to_csv(work / "cle.csv", index_label="n")
    print(len(both), "vignettes")


def picture(work):
    """Six machines à l'arrêt : direction lue (orange), direction d'où vient le vent (bleu), production du mois."""
    from PIL import Image, ImageDraw, ImageFont
    r = pd.read_csv(READ, dtype={"gsrn": str}).set_index(["gsrn", "annee"])
    lu = pd.concat([pd.read_csv(f, dtype={"gsrn": str}) for f in sorted(work.glob("lu_*.csv"))]).sort_values("heure")
    font, side, out = ImageFont.truetype("DejaVuSans-Bold.ttf", 17), 420, Image.new("RGB", (3 * 420 + 20, 2 * 490 + 10), "white")
    for n, key in enumerate(SHOWN):
        t = r.loc[key]
        photo = lu[(lu.gsrn == key[0]) & (lu.annee == key[1])].photo.iloc[0]
        im = Image.open(work / "vues" / f"{key[0]}_{photo}.jpg").crop((110, 110, 530, 530))
        d = ImageDraw.Draw(im)
        for angle, colour, at in ((t.vent_direction, (40, 110, 255), (55, 365)), (t.lu, (255, 130, 0), (130, 365))):
            u = np.array([np.sin(np.radians(angle)), -np.cos(np.radians(angle))])
            a, b, v = np.array(at) - 30 * u, np.array(at) + 30 * u, np.array([-u[1], u[0]])
            d.ellipse([at[0] - 36, at[1] - 36, at[0] + 36, at[1] + 36], fill="white")
            d.line([*a, *(b - 10 * u)], fill=colour, width=6)
            d.polygon([tuple(b), tuple(b - 17 * u + 10 * v), tuple(b - 17 * u - 10 * v)], fill=colour)
        x, y = (n % 3) * (side + 10), (n // 3) * 500
        out.paste(im, (x, y))
        made = "production du mois : nulle" if t.production < 0.005 else f"production : {100 * t.production:.0f} % de l'habitude"
        gap = abs(float(diff(t.lu, t.vent_direction)))
        ImageDraw.Draw(out).multiline_text((x + 4, y + side + 6), f"{t.heure[8:10]}/{t.heure[5:7]}/{t.heure[:4]}, à {gap:.0f}° du vent\n{made}", fill="black", font=font, spacing=5)
    out.save(ROOT / "docs" / "arretees_danemark.jpg", quality=85)


def eye(work):
    """``oeil.csv`` (n, direction du rotor vue à l'œil, vide si illisible) face à la clé."""
    e = pd.read_csv(work / "cle.csv", dtype={"gsrn": str}).merge(pd.read_csv(work / "oeil.csv"), on="n")
    e["de_travers"] = np.abs(diff(e.oeil.to_numpy(float), e.vent_direction.to_numpy())) >= NEXT
    e.to_csv(EYE, index=False)


def chance(k, n, K, N):
    """Probabilité d'avoir k succès ou plus en tirant n fois sans remise parmi N, dont K bons (Fisher)."""
    from math import comb
    return sum(comb(K, i) * comb(N - K, n - i) for i in range(k, min(n, K) + 1)) / comb(N, n)


def judge():
    r = pd.read_csv(READ, dtype={"gsrn": str})
    able, stop = flags(r)
    p = r[able & r.production.notna()]
    s, low = stop[p.index], p.production < LOSS
    a, b, c, n = int((s & low).sum()), int(s.sum()), int(low.sum()), len(p)
    zero = p.production < 0.05
    out = dict(jugeables=int(able.sum()), alertes_arret=int(stop.sum()), alertes_avec_production=b, alertes_en_perte=a, autres=n - b, autres_en_perte=c - a, hasard=round(chance(a, b, c, n), 5) if b else None,
               mois_nuls=int(zero.sum()), mois_nuls_vus=int((zero & s).sum()))
    out["critere_73"] = bool(b and a / b >= 3 * (c - a) / (n - b) and out["hasard"] <= 0.05)
    e = pd.read_csv(EYE, dtype={"gsrn": str}) if EYE.exists() else None
    if e is not None:
        k = e[e.alerte]
        out |= dict(vues_a_l_oeil=len(k), confirmees_a_l_oeil=int(k.de_travers.sum()), temoins=int((~e.alerte).sum()), temoins_de_travers=int(e.de_travers[~e.alerte].sum()), critere_72=bool(k.de_travers.mean() >= 0.8))
    q = r[(r.annee == 2025) & (r.vues >= 2)]
    gone, left = q.presence_max < SEEN, q.fin.notna() & (q.fin <= q.heure.str[:10])
    real = left & (q.fin < "2025-01-01") & ~q.remplacee
    out |= dict(regardees_2025=len(q), alertes_disparue=int(gone.sum()), alertes_disparue_vraies=int((gone & left).sum()), demontees=int(real.sum()), demontees_vues=int((real & gone).sum()))
    out |= dict(critere_74=bool(gone.any() and (gone & left).sum() / gone.sum() >= 0.9), critere_75=bool((real & gone).sum() >= 0.9 * real.sum()))
    if GONE.exists():
        out["essai_36"] = judge_vanished()
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("lire", "reunir", "vignettes", "oeil", "disparues", "image", "juger"))
    ap.add_argument("--data", type=Path)
    ap.add_argument("--passe", type=Path)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--annees", type=int, nargs=2, default=YEARS, help="2017 2021 pour l'essai 36")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--limit", type=int, help="nombre de machines, pour un essai")
    a = ap.parse_args()
    judge() if a.cmd == "juger" else dict(lire=lambda: read(a), reunir=lambda: gather(a), vignettes=lambda: sheets(a.work), oeil=lambda: eye(a.work), disparues=lambda: vanished(a), image=lambda: picture(a.work))[a.cmd]()


if __name__ == "__main__":
    main()
