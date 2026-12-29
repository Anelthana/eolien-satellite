"""Capteurs publics de Kelmarsh, Penmanshiel et Hill of Towie : nord des nacelles par les sillages, défaut d'alignement par la puissance, sans image (règle : docs/protocole_solutions.md, essai 29).

  telecharger --capteurs D   n'extrait des archives Zenodo (CC BY 4.0) que les colonnes et les mois utiles
  nord        --capteurs D   décalage de chaque nacelle, par machine et par date d'image -> results/britanniques_nord.csv
  puissance   --capteurs D   défaut de chaque machine par la puissance selon la girouette -> results/britanniques_puissance.csv
  juger       --capteurs D   critères 55 à 57 -> results/britanniques_ecarts.csv et _bilan.json
  annees      --capteurs D   essai 30, Penmanshiel et Kelmarsh année par année, critères 58 à 60 -> results/britanniques_annees.csv et _annees_bilan.json

Les directions des capteurs sont calées par les creux de sillage : une nacelle « calée » donne la direction du vent quand la machine le suit. Image moins nacelle calée = défaut d'alignement.
"""
import argparse
import io
import itertools
import json
import re
import struct
import urllib.parse
import urllib.request
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

OUT = "results/britanniques_"
ZENODO = "https://zenodo.org/api/records/"
AGENT = "eolien-research/1.0"
TOWIE = {"TimeStamp": "TimeStamp", "StationId": "StationId", "wtc_NacelPos_mean": "nac", "wtc_NacelPos_min": "nmin", "wtc_NacelPos_max": "nmax", "wtc_ActualWindDirection_mean": "wd", "wtc_AcWindSp_mean": "ws", "wtc_PitcPosA_mean": "pitch"}
SENVION = {"# Date and time": "t", "Wind speed (m/s)": "ws", "Wind direction (°)": "wd", "Nacelle position (°)": "nac", "Nacelle position, Minimum (°)": "nmin", "Nacelle position, Maximum (°)": "nmax", "Vane position 1+2 (°)": "vane", "Power (kW)": "p", "Blade angle (pitch position) A (°)": "pitch"}
KEEP = ["id", "t", "p", "nac", "nmin", "nmax", "ws", "wd", "vane"]
PARKS = {"Kelmarsh": "kel", "Penmanshiel": "pen", "Hill of Towie": "towie"}
RULE = dict(low=150, high=1500, vane=20.0, still=2.0, loss=0.01, bin=5)  # essai 13
SOFT = 15.0  # après coup : à Hill of Towie les extrêmes de direction sont bruités, 2° ne garde que 5 % des relevés
NEAR, HALF, DRAWS = 6, 91, 300  # voisines comparées, demi-fenêtre (jours), tirages
STEP, FINE = 4, np.arange(0, 360, 0.5)
CENT = np.arange(0, 360, STEP) + STEP / 2
OFFS = np.arange(-180, 180, 1.0)
HARM = np.column_stack([np.ones(len(CENT))] + [f(np.radians(h * CENT)) for h in (1, 2, 3) for f in (np.cos, np.sin)])


def cd(x, y):
    return (np.asarray(x, float) - np.asarray(y, float) + 180) % 360 - 180


def machines(park):
    m = pd.read_csv("data/parcs_britanniques.csv")
    return m[m.parc == park].reset_index(drop=True)


def layout(m):
    """Distances et azimuts (de i vers j) entre machines, en mètres et degrés."""
    lat0 = m.lat.mean()
    x, y = m.lon.to_numpy() * 111320 * np.cos(np.radians(lat0)) * 1.0033, m.lat.to_numpy() * 111300
    dx, dy = x[None] - x[:, None], y[None] - y[:, None]
    return np.hypot(dx, dy), np.degrees(np.arctan2(dx, dy)) % 360


def loss(m, k=0.045, ct=0.8):
    """3 ln(vitesse relative) de chaque machine selon la direction du vent : sillage gaussien, lissé de 4°."""
    dist, az = layout(m)
    D, out = m.rotor.iloc[0], []
    soft = np.exp(-0.5 * ((FINE - 180) / 4.0) ** 2)
    for j in range(len(m)):
        q = np.zeros_like(FINE)
        for i in range(len(m)):
            if i != j:
                a = np.radians(FINE - az[j, i])
                x, y = dist[j, i] * np.cos(a), dist[j, i] * np.sin(a)
                s = k * np.maximum(x, 1) / D + 0.25
                q += np.where(x > 2 * D, ((1 - np.sqrt(np.maximum(0, 1 - ct / (8 * s ** 2)))) * np.exp(-0.5 * (y / (s * D)) ** 2)) ** 2, 0)
        v = 3 * np.log(1 - np.sqrt(q))
        out.append(np.real(np.fft.ifft(np.fft.fft(v) * np.fft.fft(np.roll(soft, 360) / soft.sum()))))
    return np.array(out)


def load(folder, park, day=None, half=HALF):
    """Capteurs d'un parc ; avec « day », seulement les HALF jours de chaque côté."""
    parts = []
    for f in sorted(Path(folder).glob(PARKS[park] + "_*.parquet")):
        year = re.search(r"_(\d{4})-", f.stem)
        if day is not None and year and not (day - pd.Timedelta(days=half)).year <= int(year[1]) <= (day + pd.Timedelta(days=half)).year:
            continue
        month = re.fullmatch(r"towie_(\d{4})_(\d\d)", f.stem)
        if day is not None and month and abs((pd.Timestamp(int(month[1]), int(month[2]), 15) - day).days) > half + 17:
            continue
        q = pd.read_parquet(f).reindex(columns=[c for c in KEEP if month is None or c != "vane"])  # Hill of Towie n'a pas la direction du vent avant 2022
        q["t"] = pd.to_datetime(q.t).astype("datetime64[ns]")
        parts.append(q if day is None else q[(q.t - day).abs() <= pd.Timedelta(days=half)])
    d = pd.concat(parts, ignore_index=True)
    if "vane" not in d:
        d["vane"] = cd(d.wd, d.nac)
    d["vane"] = cd(d.vane, 0)
    d = d.drop_duplicates(["id", "t"]).sort_values(["id", "t"], ignore_index=True)
    by = d.groupby("id").nac
    beside = np.fmax(np.abs(cd(by.shift(1), d.nac)), np.abs(cd(by.shift(-1), d.nac)))
    d["tour"] = ((d.nmax - d.nmin) % 360).fillna(pd.Series(beside, d.index))  # Kelmarsh n'a pas les extrêmes avant fin 2017 : changement face aux relevés voisins
    return d


def wide(d, col, ids):
    return d.pivot(index="t", columns="id", values=col).reindex(columns=ids)


def north(d, m, times=30):
    """Décalage de chaque nacelle (lu - vrai) : celui qui met les creux de puissance des voisines là où les sillages les attendent."""
    ids, dist, model = list(m.id), layout(m)[0], loss(m)
    P, Y, W, T = (wide(d, c, ids).to_numpy() for c in ("p", "nac", "ws", "tour"))
    day = np.unique(np.sort(d.t.unique()).astype("datetime64[D]"), return_inverse=True)[1]
    rng, rows = np.random.default_rng(0), []
    designs = {}
    for i in range(len(ids)):
        ok = (W[:, i] > 4.5) & (W[:, i] < 10.5) & (P[:, i] > 120) & (T[:, i] < 15)
        js = [j for j in np.argsort(dist[i])[1:NEAR + 1]]
        sector = (np.nan_to_num(Y[:, i]) % 360 // STEP).astype(int) % len(CENT)

        def curve(take, i=i, js=js, ok=ok, sector=sector):
            Q, w = np.zeros((len(js), len(CENT))), np.zeros((len(js), len(CENT)))
            for n, j in enumerate(js):
                k = take[ok[take] & (P[take, j] > 20)]
                s, v = sector[k], np.log(P[k, j] / P[k, i])
                g = pd.Series(v).groupby(s).agg(["median", "size"])
                g = g[g["size"] >= 4]
                Q[n, g.index], w[n, g.index] = g["median"], np.minimum(g["size"], 60)
            return Q, w

        def best(Q, w, i=i, js=js):
            tot, base = np.zeros(len(OFFS)), 0.0
            for n, j in enumerate(js):
                o = w[n] > 0
                if o.sum() < 30:
                    continue
                sw = np.sqrt(w[n][o])
                if (i, j) not in designs:
                    designs[i, j] = np.stack([np.interp((CENT - f) % 360, FINE, model[j] - model[i], period=360) for f in OFFS])
                H, b, X = HARM[o] * sw[:, None], Q[n][o] * sw, designs[i, j][:, o] * sw
                q, _ = np.linalg.qr(H)
                b, X = b - q @ (q.T @ b), X - (X @ q) @ q.T
                gain = np.maximum(0, X @ b) ** 2 / ((X ** 2).sum(1) + 1e-9)
                tot -= gain
                base += b @ b
            return float(OFFS[tot.argmin()]), float(-tot.min() / (base + 1e-9))
        o, part = best(*curve(np.arange(len(day))))
        at = [np.flatnonzero(day == k) for k in range(day.max() + 1)]
        B = [cd(best(*curve(np.concatenate([at[k] for k in rng.integers(len(at), size=len(at))])))[0], o) for _ in range(times)]
        rows.append(dict(turbine=ids[i], decalage=o, incertitude=round(1.4826 * float(np.median(np.abs(B - np.median(B)))), 1), p5=round(float(np.percentile(B, 5)), 1), p95=round(float(np.percentile(B, 95)), 1), explique=round(part, 2), enregistrements=int(ok.sum())))
    return pd.DataFrame(rows)


def pairs(d, m, off, rule=RULE):
    """Une ligne par paire de voisines et par enregistrement : semaine, secteur de vent, ln(P1/P2), girouettes."""
    ids, dist, model = list(m.id), layout(m)[0], loss(m)
    d = d[d.p.between(rule["low"], rule["high"]) & (d.vane.abs() <= rule["vane"]) & (d.tour <= rule["still"])]
    P, V, Y = (wide(d, c, ids) for c in ("p", "vane", "nac"))
    t = P.index
    a = np.radians(Y.to_numpy() - off)
    with np.errstate(invalid="ignore"):
        wind = np.degrees(np.arctan2(np.nanmean(np.sin(a), 1), np.nanmean(np.cos(a), 1))) % 360
    P, V = P.to_numpy(), V.to_numpy()
    ls = np.stack([np.interp(wind, FINE, -v, period=360) for v in model], 1)
    week = ((t - pd.Timestamp("2010-01-04")).days // 7).to_numpy()
    camp = d.groupby("t").camp.first().reindex(t).to_numpy() if "camp" in d else np.zeros(len(t))
    out, seen = [], set()
    for i in range(len(ids)):
        for j in np.argsort(dist[i])[1:NEAR + 1]:
            a, b = min(i, j), max(i, j)
            if (a, b) in seen:
                continue
            seen.add((a, b))
            k = np.isfinite(P[:, a]) & np.isfinite(P[:, b]) & (ls[:, a] < rule["loss"]) & (ls[:, b] < rule["loss"])
            out.append(np.c_[week[k], np.full(k.sum(), a), np.full(k.sum(), b), wind[k] // rule["bin"] + 100 * camp[k], np.log(P[k, a] / P[k, b]), V[k, a], V[k, b]])
    mean = np.array([float(d[d.id == i].vane.mean()) for i in ids])
    return np.vstack(out), mean


def fit(X, group, w, n):
    """Angle de girouette du maximum de puissance, par machine ; courbure commune ; niveau libre par paire, secteur et campagne."""
    size = np.bincount(group, w)
    size[size == 0] = 1
    X = X - np.stack([np.bincount(group, w * c) / size for c in X.T], 1)[group]
    Z = X * w[:, None]
    H, r = Z[:, :-1].T @ X[:, :-1], Z[:, :-1].T @ X[:, -1]
    b = np.linalg.lstsq(H, r, rcond=None)[0]
    return b[:n] / (2 * b[n]), b[n]


def misaligned(d, m, off, rule=RULE, times=DRAWS):
    """Défaut (degrés, + = à droite du vent) de chaque machine : maximum de puissance moins girouette moyenne."""
    t, mean = pairs(d, m, off, rule)
    n, a, b = len(m), t[:, 1].astype(int), t[:, 2].astype(int)
    week, group = np.unique(t[:, 0], return_inverse=True)[1], np.unique(t[:, 1] * 1e7 + t[:, 2] * 1e4 + t[:, 3], return_inverse=True)[1]
    X, r = np.zeros((len(t), n + 2)), np.arange(len(t))
    X[r, a], X[r, b] = t[:, 5], -t[:, 6]
    X[:, n], X[:, n + 1] = t[:, 6] ** 2 - t[:, 5] ** 2, t[:, 4]
    X[:, n + 1] = np.where(np.abs(X[:, n + 1]) < 1.5, X[:, n + 1], 0)
    best, k = fit(X, group, np.ones(len(t)), n)
    rng, weeks = np.random.default_rng(0), week.max() + 1
    B = np.array([fit(X, group, np.bincount(rng.integers(weeks, size=weeks), minlength=weeks).astype(float)[week], n)[0] for _ in range(times)])
    lo, hi = np.quantile(B - mean, (0.025, 0.975), axis=0)
    count = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    return pd.DataFrame(dict(turbine=m.id, defaut=np.round(best - mean, 1), bas_95=np.round(lo, 1), haut_95=np.round(hi, 1), girouette_moyenne=np.round(mean, 1), comparaisons=count, courbure=round(float(k * (180 / np.pi) ** 2), 2)))


class Remote(io.RawIOBase):
    """Fichier distant lu par morceaux, pour ouvrir le sommaire d'une archive sans la télécharger."""

    def __init__(self, url):
        self.url, self.at = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": AGENT}), timeout=60) as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = (0, self.at, self.size)[whence] + offset
        return self.at

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.at)
        if n <= 0:
            return 0
        buffer[:n] = part(self.url, self.at, n)
        self.at += n
        return n


def part(url, start, n):
    got = b""
    for _ in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={start + len(got)}-{start + n - 1}", "User-Agent": AGENT}), timeout=120) as r:
                while piece := r.read(1 << 20):
                    got += piece
        except OSError:
            continue
        if len(got) >= n:
            return got[:n]
    raise OSError(f"téléchargement coupé : {url}")


def member(url, info):
    head = part(url, info.header_offset, 30)
    a, b = struct.unpack("<HH", head[26:30])
    raw = part(url, info.header_offset + 30 + a + b, info.compress_size)
    raw = zlib.decompressobj(-15).decompress(raw) if info.compress_type else raw
    if zlib.crc32(raw) != info.CRC:
        raise OSError(f"fichier abîmé : {info.filename}")
    return raw


def _towie(a):
    folder, year, month = a
    out = folder / f"towie_{year}_{month:02d}.parquet"
    if not out.exists():
        url = f"{ZENODO}25017004/files/{year}.zip/content"
        z = zipfile.ZipFile(io.BufferedReader(Remote(url), 1 << 16))
        t, g = (io.BytesIO(member(url, z.getinfo(f"{name}_{year}_{month:02d}.csv"))) for name in ("tblSCTurbine", "tblSCTurGrid"))
        d = pd.read_csv(t, usecols=lambda c: c in TOWIE).merge(pd.read_csv(g, usecols=["TimeStamp", "StationId", "wtc_ActPower_mean"]), on=["TimeStamp", "StationId"])
        d["id"], d["t"] = [f"H{n - 2304509:02d}" for n in d.StationId], pd.to_datetime(d.TimeStamp) - pd.Timedelta("10min")  # heure de fin ramenée au début
        d.rename(columns=TOWIE | {"wtc_ActPower_mean": "p"}).drop(columns=["TimeStamp", "StationId"]).to_parquet(out)
    return out.name


def _senvion(a):
    folder, record, key = a
    url = f"{ZENODO}{record}/files/{urllib.parse.quote(key)}/content"
    names = []
    for info in zipfile.ZipFile(io.BufferedReader(Remote(url), 1 << 16)).infolist():
        f = re.match(r"Turbine_Data_(\w+?)_(\d+)_(\d{4}-\d\d-\d\d)", info.filename)
        if not f:
            continue
        out = folder / f"{f[1][:3].lower()}_{int(f[2]):02d}_{f[3]}.parquet"
        if not out.exists():
            d = pd.read_csv(io.BytesIO(member(url, info)), skiprows=9, usecols=lambda c: c in SENVION).rename(columns=SENVION)
            d = d[d.nac.notna() | d.p.notna()].copy()  # en 2024, le fichier mêle des relevés d'une autre cadence, sans direction ni puissance
            d["t"], d["id"] = pd.to_datetime(d.t), f"KWF{int(f[2])}" if f[1][0] == "K" else f"P{int(f[2]):02d}"
            d.to_parquet(out)
        names.append(out.name)
    return " ".join(names)


def telecharger(folder):
    folder.mkdir(parents=True, exist_ok=True)
    months = [(folder, y, m) for y, a, b in ((2018, 3, 9), (2019, 1, 7), (2020, 2, 8), (2022, 4, 11), (2025, 2, 8)) for m in range(a, b + 1)]
    files = []
    for record, years in ((16807551, "20(1[6-9]|2[0-4])"), (16807304, "20(1[6-9]|2[0-4])")):
        with urllib.request.urlopen(urllib.request.Request(f"{ZENODO}{record}", headers={"User-Agent": AGENT}), timeout=60) as r:
            files += [(folder, record, f["key"]) for f in json.load(r)["files"] if re.search(f"SCADA_({years})", f["key"])]
    with ProcessPoolExecutor(4) as ex:
        for name in [*ex.map(_towie, months), *ex.map(_senvion, files)]:
            print(name, flush=True)


def steady(d, m, day):
    """Pour chaque machine, la période autour de l'image où le nord de sa nacelle ne change pas durablement face au parc : (début, fin). Un arrêt de quelques jours ne compte pas."""
    ids = list(m.id)
    Y = wide(d[(d.ws > 5) & (d.tour < 15)], "nac", ids)
    out, days = {}, Y.index.normalize()
    for i in ids:
        e = pd.DataFrame({j: cd(Y[i], Y[j]) for j in ids if j != i}, index=Y.index)
        w = e.groupby(days).median()
        turn = w.apply(lambda c: pd.Series(cd(c, middle(c.dropna())), c.index) if c.notna().any() else c)
        r = turn.median(axis=1).dropna().rolling("15D", center=True, min_periods=4).median().dropna()
        near = r[np.abs((r.index - day).days) <= 14]
        if near.empty:
            continue
        ref = float(near.iloc[np.abs((near.index - day).days).argmin()])
        bad = r.index[np.abs(cd(r, ref)) > 5]
        out[i] = (max([r.index.min(), *(bad[bad < day] + pd.Timedelta("8D"))]), min([r.index.max(), *(bad[bad > day] - pd.Timedelta("8D"))]))
    return out


def middle(v):
    """Médiane d'angles."""
    v = np.asarray(v, float)
    a = float(np.degrees(np.angle(np.exp(1j * np.radians(v)).mean())))
    return a + float(np.median(cd(v, a)))


def windows():
    """Images à comparer : (parc, jour, heure UTC)."""
    h = pd.read_csv(OUT + "heures.csv")
    return [(r.parc, pd.Timestamp(r.jour), pd.Timestamp(r.utc)) for r in h.itertuples()]


def _north(a, half=HALF):
    folder, park, day = a
    m = machines(park)
    d = load(folder, park, day, half)
    if d.empty or not ((d.t - day).abs() < pd.Timedelta("2D")).any():
        return None
    span = steady(d, m, day)
    if not any(span.values()):
        return None
    e = pd.concat([g[(g.t >= span[i][0]) & (g.t <= span[i][1] + pd.Timedelta("1D"))].assign(ok=True) for i, g in d.groupby("id") if span.get(i)])
    d = d.merge(e[["id", "t", "ok"]], on=["id", "t"], how="left")
    d.loc[d.ok.isna(), "nac"] = np.nan  # la nacelle ne compte que dans sa période stable ; la puissance compte toujours
    q = north(d, m)
    q.insert(0, "jour", day.date().isoformat())
    q.insert(0, "parc", park)
    q["debut"], q["fin"] = [str(span[i][0].date()) if span.get(i) else "" for i in q.turbine], [str(span[i][1].date()) if span.get(i) else "" for i in q.turbine]
    return q


def nord(folder):
    with ProcessPoolExecutor(2) as ex:
        t = pd.concat([q for q in ex.map(_north, [(folder, p, j) for p, j, _ in windows()]) if q is not None])
    t = t[t.enregistrements > 0]
    t["sur"] = (t.p95 - t.p5 <= 6) & (t.explique >= 0.2) & (t.enregistrements >= 1500)
    t.to_csv(OUT + "nord.csv", index=False)
    print(t.groupby(["parc", "jour"]).agg(machines=("sur", "size"), sures=("sur", "sum"), incertitude=("incertitude", "median"), explique=("explique", "median")))


def follow(d, m):
    """De combien la nacelle tourne ensuite pour 1° lu à la girouette. Proche de 1 : la girouette dit vrai. Bien plus : son signal est affaibli, et le défaut trouvé par la puissance est sous-estimé d'autant."""
    ids, out = list(m.id), []
    Y, V = wide(d, "nac", ids), wide(d, "vane", ids)
    for i in ids:
        a, v = pd.Series(cd(Y[i].shift(-1), Y[i]), Y.index), V[i]
        g = a.abs().between(3, 40) & (v.abs() < 40)
        if g.sum() > 200:
            out.append(np.polyfit(v[g], a[g], 1)[0])
    return round(float(np.median(out)), 2)


def _power(a):
    folder, park, still = a
    m, N = machines(park), pd.read_csv(OUT + "nord.csv")
    keep, camp = [], 0
    for p, day, _ in windows():
        n = N[(N.parc == p) & (N.jour == str(day.date()))].set_index("turbine")
        if p != park or n.empty:
            continue
        g = load(folder, park, day)
        g = g[g.vane.notna()]
        if g.empty:  # pas de girouette à cette date
            continue
        g = g.assign(nac=(g.nac - g.id.map(n.decalage)) % 360, camp=camp)
        keep.append(g)
        camp += 1
    d = pd.concat(keep).drop_duplicates(["id", "t"])
    if len(d) < 1000:
        return None
    q = misaligned(d, m, np.zeros(len(m)), RULE | dict(still=still))
    q.insert(0, "parc", park)
    q.insert(1, "rotation_max", still)
    k = d[d.p.between(RULE["low"], RULE["high"]) & (d.tour <= SOFT)]
    q["girouette_ecart_type"] = round(float(k.vane.clip(-40, 40).std()), 1)
    q["girouette_pente"] = follow(k, m)
    return q


def _year(a):
    """Défaut de chaque machine sur une année entière, au nord calé cette année-là."""
    folder, park, year = a
    m, day = machines(park), pd.Timestamp(year, 7, 2)
    d = load(folder, park, day, 182)
    n = _north((folder, park, day), 182)
    d = d[d.vane.notna()]
    if n is None or d.id.nunique() < 5 or (d.t.max() - d.t.min()).days < 90:
        return None
    d = d.assign(nac=(d.nac - d.id.map(n.set_index("turbine").decalage)) % 360)
    q = misaligned(d, m, np.zeros(len(m)), times=100)
    q.insert(0, "parc", park)
    q.insert(1, "annee", year)
    q["jours"] = q.turbine.map(d.groupby("id").t.agg(lambda t: t.dt.normalize().nunique()))
    return q


def annees(folder):
    """Essai 30 : Penmanshiel et Kelmarsh, année par année."""
    with ProcessPoolExecutor(2) as ex:
        t = pd.concat([q for q in ex.map(_year, [(folder, p, y) for y in range(2016, 2025) for p in ("Penmanshiel", "Kelmarsh")]) if q is not None])
    t = t.dropna(subset=["defaut", "jours"])
    t.to_csv(OUT + "annees.csv", index=False)
    print(t.pivot(index="turbine", columns="annee", values="defaut").to_string())
    Path(OUT + "annees_bilan.json").write_text(json.dumps(closed(t), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def closed(t):
    """Critères 58 à 60 : les années jamais ouvertes avant la règle, puis l'image du 15 mai 2024 (écarts de l'étape « juger »)."""
    e = pd.read_csv(OUT + "ecarts.csv")
    e = e[(e.parc == "Penmanshiel") & (e.jour == "2024-05-15") & e.nord_sur & (e.rotation <= 20)].set_index("turbine").ecart
    new = {"Penmanshiel": (2016, 2017, 2018, 2020, 2023, 2024), "Kelmarsh": (2019, 2021, 2023)}
    g = {p: t[(t.parc == p) & t.annee.isin(y)] for p, y in new.items()}
    mid = {p: {int(y): round(float(q.defaut.median()), 1) for y, q in d.groupby("annee") if len(q) >= 6} for p, d in g.items()}
    pen = g["Penmanshiel"][g["Penmanshiel"].annee.isin(mid["Penmanshiel"])]
    left = round(float((pen.defaut < 0).mean()), 2) if len(pen) else 0.0
    return dict(critere_58=dict(medianes=mid["Penmanshiel"], valeurs=len(pen), a_gauche=left, tenu=bool(len(pen) and max(mid["Penmanshiel"].values()) <= -2 and left >= 0.8)), critere_59=dict(medianes=mid["Kelmarsh"], tenu=bool(mid["Kelmarsh"] and max(abs(v) for v in mid["Kelmarsh"].values()) <= 1.5)), critere_60=dict(ecarts=e.to_dict(), mediane=round(float(e.median()), 1), tenu=bool(len(e) >= 3 and e.median() <= -3)))


def puissance(folder):
    with ProcessPoolExecutor(2) as ex:
        t = pd.concat([q for q in ex.map(_power, [(folder, p, s) for p in PARKS for s in (RULE["still"], SOFT)]) if q is not None])
    t.to_csv(OUT + "puissance.csv", index=False)
    print(t.to_string(index=False))


def juger(folder):
    L, N, F = pd.read_csv(OUT + "lectures.csv"), pd.read_csv(OUT + "nord.csv"), pd.read_csv(OUT + "puissance.csv")
    T, rows = pd.read_csv(OUT + "designees.csv"), []
    N = N.set_index(["turbine", "jour"])
    for park in PARKS:
        table = {j: load(folder, park, pd.Timestamp(j)).astype({"id": str}).set_index(["id", "t"]).sort_index() for j in L[L.parc == park].jour.unique()}
        for r in L[(L.parc == park) & (L.statut == "ok")].itertuples():
            d = table[r.jour]
            t = pd.Timestamp(r.utc)
            if r.turbine not in d.index.levels[0]:  # capteurs absents ce jour-là
                continue
            q = d.loc[r.turbine].loc[(t - pd.Timedelta("20min")).floor("10min") + pd.Timedelta("10min"):t + pd.Timedelta("10min")]
            if (r.turbine, r.jour) not in N.index or len(q) < 2 or q.nac.isna().any():
                continue
            n = N.loc[(r.turbine, r.jour)]
            turn = float(np.ptp(cd(np.r_[q.nac, q.nmin.dropna(), q.nmax.dropna()], q.nac.iloc[0])))
            nac = float(np.degrees(np.angle(np.exp(1j * np.radians(q.nac)).mean())) - n.decalage) % 360
            rows.append(dict(parc=park, jour=r.jour, turbine=r.turbine, lu=r.azimut_lu, demi_intervalle_90=r.demi_intervalle_90, nacelle=round(nac, 1), ecart=round(float(cd(r.azimut_lu, nac)), 1), rotation=round(turn, 1), nord_sur=bool(n.sur), nord_incertitude=n.incertitude,
                             vent_ms=round(float(q.ws.mean()), 1), puissance_kw=round(float(q.p.mean())), comparable=bool(n.sur and turn <= 2)))
    d = pd.DataFrame(rows)
    d.to_csv(OUT + "ecarts.csv", index=False)
    b = resume(d, T, F[F.rotation_max == RULE["still"]].set_index("turbine"))
    b["apres_coup"] = after(d, resume(d, T, F[F.rotation_max == SOFT].set_index("turbine")), T)
    Path(OUT + "bilan.json").write_text(json.dumps(b, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(b, ensure_ascii=False, indent=1))


def resume(d, T, F):
    g = d[d.comparable].ecart.abs()
    a = dict(lectures=len(d), comparables=len(g), mediane=round(float(g.median()), 1), a_moins_de_10=round(float((g < 10).mean()), 2), a_l_envers=round(float((g > 150).mean()), 3))
    a["tenu"] = bool(len(g) >= 60 and g.median() <= 5 and (g < 10).mean() >= 0.8 and (g > 150).mean() <= 0.02)
    named, straight = [], []
    for r in T.itertuples():
        if r.turbine not in F.index or not (r.designee or r.droite):
            continue
        f = F.loc[r.turbine]
        if r.designee:
            named.append(dict(turbine=r.turbine, image=r.ecart_median, puissance=float(f.defaut), intervalle_95=[float(f.bas_95), float(f.haut_95)], prouvee=bool(np.sign(f.defaut) == np.sign(r.ecart_median) and abs(f.defaut) >= 3 and f.bas_95 * f.haut_95 > 0)))
        else:
            straight.append(abs(float(f.defaut)) < 3)
    n = sum(q["prouvee"] for q in named)
    return dict(critere_55=a, critere_56=dict(designees=named, prouvees=n, tenu=bool(n >= 1 and 2 * n >= len(named))), critere_57=dict(droites=len(straight), sous_3_degres=sum(straight), tenu=bool(np.mean(straight) >= 0.8)))


def after(d, soft, T):
    """Hors règle : lectures où la nacelle a tourné de 5, 10 ou 20° au plus, puissance avec le filtre assoupli, et écart durable de chaque machine à sa nacelle calée."""
    wider = {f"rotation_{k}": dict(lectures=len(g), mediane=round(float(g.median()), 1), a_moins_de_10=round(float((g < 10).mean()), 2), a_l_envers=int((g > 150).sum())) for k in (5, 10, 20) for g in [d[d.nord_sur & (d.rotation <= k)].ecart.abs()]}
    q = d[d.nord_sur & (d.rotation <= 20)].groupby("turbine").ecart.agg(["size", "median", "min", "max"])
    named = {r.turbine: dict(image_face_au_parc=r.ecart_median, dates=int(q["size"][r.turbine]), image_face_a_sa_nacelle=round(float(q["median"][r.turbine]), 1)) for r in T.itertuples() if r.designee and r.turbine in q.index}
    views = d[d.nord_sur & (d.rotation <= 20)].groupby(["parc", "jour"]).ecart.agg(["size", "median"]).reset_index()
    pen, v = np.flatnonzero(views.parc == "Penmanshiel"), views["median"].to_numpy()
    pick = [v[list(c)].mean() for c in itertools.combinations(range(len(v)), len(pen))]
    luck = dict(images=[[p, j, int(n), round(float(m), 1)] for p, j, n, m in views.itertuples(index=False)], penmanshiel=round(float(v[pen].mean()), 1), autres=round(float(np.delete(v, pen).mean()), 1), hasard=round(float(np.mean(np.array(pick) <= v[pen].mean() + 1e-9)), 4))
    lasting = q[(q["size"] >= 3) & (q["median"].abs() >= 5) & (np.sign(q["min"]) == np.sign(q["max"]))]
    return dict(image_face_a_la_nacelle=wider, par_image=luck, designees=named, machines_vues_trois_fois=int((q["size"] >= 3).sum()), ecart_durable_a_la_nacelle={i: [int(r["size"]), round(float(r["median"]), 1)] for i, r in lasting.iterrows()}, critere_56=soft["critere_56"], critere_57=soft["critere_57"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etape", choices=["telecharger", "nord", "puissance", "juger", "annees"])
    ap.add_argument("--capteurs", type=Path, required=True)
    a = ap.parse_args()
    dict(telecharger=telecharger, nord=nord, puissance=puissance, juger=juger, annees=annees)[a.etape](a.capteurs)
